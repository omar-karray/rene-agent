"""The `assistant` graph (T8.1, ARCHITECTURE §4.5, ADR-045): the PO's chat, a small custom tool loop.

  START ─ prepare ─ agent ─┬─ tools ─ agent      (one tool per round, at most MAX_ROUNDS rounds)
                           ├─ agent              (an invalid call: one retry, with the error as its answer)
                           └─ answer ─ END       (no tool call, or the cap reached)

Why custom rather than LangGraph's prebuilt agent: every model call goes through `LLMRouter` (the concurrency
gate, redaction, hard rule 3), the answer is a separate structured call checked by code (rule 2), and the loop
holds code checks the prebuilt one cannot (arguments, caps, the PO's story intent).

- `prepare` (code): repairs a tool call left unanswered by a stopped or crashed turn, adds the PO's message,
  checks the screen's selection against the database, and writes trusted notes: the page, the selection, and
  where each story of the thread stands (« story 7 : envoyée dans Plane »). Per-turn counters start at zero.
  Then the prefetch (TU.4 lane A1, ADR-054): the objects the PO's message names (« demande 34 », « #397 »,
  `assistant_refs.resolve`, at most `MAX_PREFETCH`, and the selection when the message points at it: « ce
  rang ») are fetched by code with `get_object`, each as a call and its result (ids `pre-…`, events marked
  `auto`), the pair the model's own call makes, so the answer, its check and the chips read them alike. A
  prefetch takes no tool round and no model call; a fetch that fails is the model's note (« la demande 999
  n'existe pas »), never a failed turn; its customer words count as read (the `draft_story` guard).
- `agent` (model, `LLMRouter.tool_turn`, native tool calling): one call per round. The six tools are bound,
  never `tool_choice` (LM Studio ignores it, chat probe 2026-12-04). A tool call is validated with the tool's
  Pydantic model; an unknown tool or invalid arguments get one retry per turn through an error tool message.
  Only the first call of a message is kept. An answer with no tool call ends the loop: its text is discarded,
  never shown (rule 2). With nothing found yet (no tool, no prefetch), it is reminded once first.
- `tools` (code): runs the call, wraps its result in `<donnees_outil>` (rule 11), merges the ids it showed
  into `seen` (keyed by type: feedback 12 is not request 12), logs a chip. A `ToolError` becomes the tool's
  answer.
- `answer` (model, `LLMRouter.stream_structured`): `Answer {reponse, refs}`, json_schema, streamed: tokens are
  the growing `reponse`, monotonic prefixes only. `check_answer` (code) refuses a ref or a link target not in
  `seen`, and a figure absent from what the model read (rule 1); one retry with the reason (a `reset` event),
  then a code-written answer that lists what the tools returned.

Two transcripts, both kept whole in the checkpoint (never trimmed): `messages`, what the model was told, and
`entries`, what the PO saw (messages, chips, answers). The model's view is computed per call: the last
`HISTORY_EXCHANGES` exchanges as question and answer, earlier tool results summarised to a line of ids, the
current turn's tool calls and results in full.

Events (`AssistantContext.emit`, sequenced by the API's hub): `user`, `status{phase, tool?, step?}`,
`tool_call`, `tool_result`, `token`, `reset`, `answer`, then `usage` (the turn's last event). Names and ids
only, except the answer's own text.

Token usage (`turn_usage`, code): every model call of the turn (each tool turn, each answer attempt) keeps
the tokens its provider reported, in `spent`; after the model's answer, `usage{input_tokens, output_tokens,
calls, context_tokens, context_window}` sums them, and the answer's entry keeps it for the thread's reload.
Tokens are null when any call reported none (a partial sum would understate); `context_tokens` is the
largest prompt one call sent (how full the context got); `context_window` is null: no provider tells it
cheaply (LM Studio's OpenAI-compatible `/models` lists ids only). A fallback answer is code's: no `usage`.

Each turn is a `run` row (graph `assistant`) with its steps and its model calls (TC.3, TC.4); the thread is
checkpointed under `chat-<uuid>`.
"""

import asyncio
import logging
import operator
import re
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import aclosing
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Protocol, TypedDict, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.runtime import Runtime
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.llm import (
    Final,
    LLMOutputError,
    LLMRouter,
    Partial,
    Retry,
    Structured,
    Tokens,
    total_tokens,
)
from app.core.prompts import load_prompt
from app.graphs.assistant_base import StoryCard, ToolEnv, ToolError, ToolResult, figures, merge_refs
from app.graphs.assistant_objects import FETCHABLE
from app.graphs.assistant_refs import (
    KINDS,
    LINK,
    LINK_TYPE,
    REF_TYPES,
    ObjectRef,
    RecordType,
    Refs,
    RefType,
    resolve,
)
from app.graphs.assistant_tools import TOOL_SPECS, TOOLS, asks_for_story, render_result, summary_line
from app.graphs.calls import CallLog, CallSink
from app.graphs.prioritize_llm import invented_numbers, numbers_in
from app.graphs.recorder import StepRecorder

log = logging.getLogger(__name__)

SYSTEM = load_prompt("assistant_system")
ANSWER = load_prompt("assistant_answer")
NUDGE = load_prompt("assistant_nudge")

MAX_ROUNDS = 4  # tool rounds per message; then the answer is written with what was found
MAX_INVALID = 1  # invalid tool calls retried per message
MAX_TOOL_TURNS = MAX_ROUNDS + MAX_INVALID + 1  # model calls in tool turns per message, whatever happens
HISTORY_EXCHANGES = 6  # earlier exchanges the model sees, as question and answer
ANSWER_CHARS = 1500
MAX_REFS = 8
MAX_QUESTION_CHARS = 2000
NO_TOOL = "(aucun outil appelé pour cette question)"
FALLBACK = "Je n'ai pas pu formuler une réponse vérifiée."

Page = Literal["accueil", "insights", "priorisation", "stories", "flux", "reglages", "etat"]
PAGE_LABEL: dict[str, str] = {
    "accueil": "Accueil",
    "insights": "Insights (thèmes et retours)",
    "priorisation": "Priorisation (classement RICE, MoSCoW)",
    "stories": "User stories",
    "flux": "Flux",
    "reglages": "Réglages",
    "etat": "État du système",
}
TYPE_LABEL: dict[str, str] = {t: KINDS[t].label for t in REF_TYPES}  # « retour », « demande »…
STORY_STATUS: dict[str, str] = {
    "draft": "brouillon",
    "approved": "validée",
    "pushed": "validée et envoyée dans Plane",
    "rejected": "rejetée par la PO",
}
# `[label](fb:12)`, `[CAD-17](backlog:17)`: the only ids an answer may write (`LINK`, from the reference
# grammar), each one checked against `seen`.
PREFIX: dict[str, str] = {t: p for p, t in LINK_TYPE.items()}
ARTICLE: dict[str, str] = {t: KINDS[t].article for t in REF_TYPES}
PREFETCH_PREFIX = (
    "pre-"  # the call ids of what code fetched before the model (the eval: « resolved by code »)
)
PREFETCH_TOOL = "get_object"
TOOLS_USED = "\n\n[outils utilisés]\n"  # an earlier answer's tools, summarised to their ids
LIST_MARKER = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)


# ── The answer, its check, the page context ─────────────────────────────────────────────────────────


class Ref(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    type: RefType
    id: int


class Answer(BaseModel):
    """What the PO reads. `reponse` comes first in the schema, so it streams first."""

    model_config = ConfigDict(extra="forbid")

    reponse: str = Field(min_length=1, max_length=ANSWER_CHARS)
    refs: list[Ref] = Field(max_length=MAX_REFS)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: RecordType
    id: int


class PageContext(BaseModel):
    """Where the PO is: rendered by code as data in `<contexte_ecran>`, never as an instruction."""

    model_config = ConfigDict(extra="forbid")

    page: Page
    selection: Selection | None = None


def links(text: str) -> list[Ref]:
    return [Ref(type=LINK_TYPE[scheme], id=int(i)) for _, scheme, i in LINK.findall(text)]


def _invented(text: str, allowed: set[Decimal]) -> list[str]:
    """The figures no data gave: in the text (list markers aside), then in each link's label, where only the
    link's own id is exempt (« [#101](fb:101) »), never another figure (« [RICE 99,5](request:12) »)."""
    found = invented_numbers(LIST_MARKER.sub("", LINK.sub(" ", text)), allowed)
    for label, _, ident in LINK.findall(text):
        found += [n for n in invented_numbers(label, allowed | {Decimal(ident)}) if n not in found]
    return found


def check_answer(answer: Answer, seen: Mapping[str, Sequence[int]], allowed: set[Decimal]) -> Answer:
    """Code's check of an answer (French reasons, fed back for the one retry):
    - every ref and every link target was shown by a tool, with its type;
    - every figure, once the links and list markers are taken out, is among `allowed`.
    Returns the answer with the link targets added to its refs (deduplicated, model's order first)."""
    errors = []
    cited = [*answer.refs, *links(answer.reponse)]
    unknown = sorted({f"{r.type} {r.id}" for r in cited if r.id not in seen.get(r.type, ())})
    if unknown:
        errors.append(
            f"références jamais rendues par les outils : {', '.join(unknown)} ; cite seulement les ids des "
            "données, avec leur type"
        )
    # An id the tools did return, under another type: say which link to write (live, the bug triage's
    # requests 2 and 20 were linked as feedback twice: « cite avec leur type » alone did not fix it).
    for r in dict.fromkeys(r for r in cited if r.id not in seen.get(r.type, ())):
        if right := next((t for t in seen if t != r.type and r.id in seen[t]), None):
            errors.append(
                f"{r.id} n'est pas {ARTICLE[r.type]} {TYPE_LABEL[r.type]} mais {ARTICLE[right]} "
                f"{TYPE_LABEL[right]} : écris [..]({PREFIX[right]}:{r.id})"
            )
    invented = _invented(answer.reponse, allowed)
    if invented:
        errors.append(
            f"chiffres absents des données : {', '.join(invented)} ; recopie les chiffres des outils, ne "
            "calcule pas, et écris les ids seulement dans des liens"
        )
    if errors:
        raise ValueError(" ; ".join(errors))
    return answer.model_copy(update={"refs": list(dict.fromkeys(cited))})


# ── State and context ───────────────────────────────────────────────────────────────────────────────


def merge_seen(
    left: Mapping[str, list[int]] | None, right: Mapping[str, list[int]] | None
) -> dict[str, list[int]]:
    """`seen` grows only: the ids shown by any tool in this thread, by type."""
    out = {k: list(v) for k, v in (left or {}).items()}
    for kind, ids in (right or {}).items():
        known = out.setdefault(kind, [])
        known.extend(i for i in ids if i not in known)
    return out


class AssistantState(TypedDict, total=False):
    question: str  # a turn's input
    context: dict[str, Any] | None  # a turn's input: PageContext as JSON
    turn: int
    messages: Annotated[list[AnyMessage], add_messages]  # what the model was told, whole
    entries: Annotated[list[dict[str, Any]], operator.add]  # what the PO saw: messages, chips, answers
    seen: Annotated[dict[str, list[int]], merge_seen]
    notes: list[str]  # trusted notes of this turn: page, selection, stories
    rounds: int
    tool_turns: int
    invalid: int
    drafted: bool
    draftable: list[int]  # the requests a story may be drafted for in this turn (`ToolEnv.draftable`)
    customer_read: bool  # a tool of this turn returned customer words: its ids no longer join `draftable`
    nudged: bool  # the turn's first tool turn called no tool: reminded once to (`assistant_nudge`)
    prefetched: bool  # code fetched what the PO's message named: no reminder when no tool is called
    spent: list[Tokens | None]  # each model call of this turn, in order: its tokens (None: not reported)
    pending: dict[str, Any] | None  # the validated tool call `tools` runs
    next: Literal["tools", "agent", "answer"]


Event = dict[str, Any]
Emit = Callable[[Event], Awaitable[None]]


async def _ignore(_: Event) -> None:
    return None


class RunLog(Protocol):
    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        """Opens the turn's run row, already tied to its thread: deleting a conversation finds every run of
        it by `stats.thread_id`, a run that never finished (an API killed mid-turn) included."""
        ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class AssistantContext:
    """Everything a turn talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    tools: ToolEnv
    checkpointer: BaseCheckpointSaver[Any]
    runs: RunLog
    demo_now: datetime  # what « nous sommes le … » says (rule 13)
    calls: CallSink | None = None
    emit: Emit = _ignore
    clock: Callable[[], datetime] = _utc_now  # when a message was written, shown to the PO (real time)
    run_id: int = 0


Context = Runtime[AssistantContext]


# ── What the model sees ─────────────────────────────────────────────────────────────────────────────


def _exchanges(messages: Sequence[BaseMessage]) -> list[list[BaseMessage]]:
    """The transcript cut at each PO message: one list per exchange, the PO's message first."""
    out: list[list[BaseMessage]] = []
    for m in messages:
        if isinstance(m, HumanMessage) or not out:
            out.append([])
        out[-1].append(m)
    return out


def _answer_of(exchange: Sequence[BaseMessage]) -> str | None:
    for m in reversed(exchange):
        if isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content:
            return m.content
    return None


def _results(exchange: Sequence[BaseMessage]) -> list[ToolMessage]:
    return [m for m in exchange if isinstance(m, ToolMessage)]


def _summary(exchange: Sequence[BaseMessage]) -> str:
    lines = []
    for m in _results(exchange):
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        lines.append(summary_line(m.name or "outil", artifact.get("count", 0), artifact.get("refs", {})))
    return "\n".join(lines)


def _earlier(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """The earlier exchanges in the window, as question and answer, each answer followed by a line per tool
    result (its ids). A stopped exchange with no answer says so."""
    out: list[BaseMessage] = []
    for exchange in _exchanges(messages)[:-1][-(HISTORY_EXCHANGES - 1) :]:
        question = exchange[0]
        answer = _answer_of(exchange) or "(réponse interrompue)"
        tools = _summary(exchange)
        out.append(HumanMessage(str(question.content)))
        out.append(AIMessage(f"{answer}{TOOLS_USED}{tools}" if tools else answer))
    return out


def _current(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    return _exchanges(messages)[-1] if messages else []


def notes_text(notes: Sequence[str]) -> str:
    return "\n".join(f"- {n}" for n in notes) if notes else "- (aucun)"


def _day(at: datetime) -> str:
    return at.date().isoformat()


def tool_view(state: AssistantState, demo_now: datetime) -> list[BaseMessage]:
    """The agent's view: instructions and screen notes, earlier exchanges, this turn in full."""
    messages = state.get("messages", [])
    system = SYSTEM.render_system(demo_now=_day(demo_now), contexte=notes_text(state.get("notes", [])))
    reminded = state.get("nudged") and state.get("rounds", 0) == 0  # until a tool has run this turn
    nudge = [HumanMessage(NUDGE.render_user())] if reminded else []
    return [SystemMessage(system), *_earlier(messages), *_current(messages), *nudge]


def _turn_data(messages: Sequence[BaseMessage]) -> list[ToolMessage]:
    return _results(_current(messages))


def answer_view(state: AssistantState, demo_now: datetime) -> list[BaseMessage]:
    """The answer's view: earlier exchanges as question and answer, then this turn's question with every tool
    result it got, delimited. No tool-call messages: this call binds no tool."""
    messages = state.get("messages", [])
    data = "\n\n".join(str(m.content) for m in _turn_data(messages)) or NO_TOOL
    system = ANSWER.render_system(demo_now=_day(demo_now), contexte=notes_text(state.get("notes", [])))
    user = ANSWER.render_user(question=state["question"], donnees=data)
    return [SystemMessage(system), *_earlier(messages), HumanMessage(user)]


def allowed_figures(state: AssistantState, demo_now: datetime) -> set[Decimal]:
    """The numbers an answer may write: this turn's tool data (non-id fields), the earlier answers the model
    sees, the question, the screen notes, the date."""
    messages = state.get("messages", [])
    allowed: set[Decimal] = set()
    for result in _turn_data(messages):
        artifact = result.artifact if isinstance(result.artifact, dict) else {}
        allowed |= figures(artifact.get("data", {}))
    for earlier in _earlier(messages):  # what was said, not the ids of the tools' summary lines
        allowed |= numbers_in(str(earlier.content).split(TOOLS_USED)[0])
    allowed |= numbers_in(state.get("question", ""))
    allowed |= numbers_in(notes_text(state.get("notes", [])))
    allowed |= numbers_in(_day(demo_now))
    return allowed


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


def _dangling(messages: Sequence[BaseMessage]) -> list[ToolMessage]:
    """Answers for the tool calls a stopped or crashed turn left without one (the provider refuses a call
    without its answer)."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    last_ai = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    if last_ai is None:
        return []
    return [
        ToolMessage(
            render_result(call["name"], {"erreur": "appel interrompu, sans résultat"}),
            tool_call_id=call["id"] or "",
            name=call["name"],
            artifact={"data": {}, "refs": {}, "count": 0},
        )
        for call in last_ai.tool_calls
        if call["id"] not in answered
    ]


def _story_note(card: StoryCard) -> str:
    status = STORY_STATUS.get(card.status, card.status)
    if card.waiting:
        status = "brouillon en attente de la validation de la PO"
    return f"story {card.story_id} (demande {card.request_id}) : {status}"


async def prepare(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    question = state["question"]
    turn = state.get("turn", 0) + 1
    notes: list[str] = []
    seen: Refs = {}
    selected: ObjectRef | None = None
    page = PageContext.model_validate(state["context"]) if state.get("context") else None
    if page is not None:
        notes.append(f"page affichée : {PAGE_LABEL[page.page]}")
        if (sel := page.selection) is not None:
            if await ctx.tools.data.exists(sel.type, sel.id):
                notes.append(f"sélection à l'écran : {TYPE_LABEL[sel.type]} {sel.id} (type `{sel.type}`)")
                seen[sel.type] = [sel.id]
                selected = ObjectRef(sel.type, sel.id)
            else:
                notes.append(f"sélection à l'écran introuvable : {TYPE_LABEL[sel.type]} {sel.id}")
    for story_id in list(state.get("seen", {}).get("story", []))[-5:]:
        if (card := await ctx.tools.drafts.card(story_id)) is not None:
            notes.append(_story_note(card))
    entry = {
        "kind": "user",
        "turn": turn,
        "text": question,
        "context": None if page is None else page.model_dump(mode="json"),
        "at": ctx.clock().isoformat(timespec="seconds"),
    }
    await ctx.emit({"type": "user", "index": turn, "text": question, "at": entry["at"]})
    # Named by the PO: a number of their own message, the request selected on screen, and the requests the
    # thread showed before this turn.
    draftable = [
        *state.get("seen", {}).get("request", []),
        *seen.get("request", []),
        *(int(n) for n in numbers_in(question) if n == n.to_integral_value()),
    ]
    named = resolve(question, types=FETCHABLE, selection=selected)
    fetched, chips, found = await prefetch(ctx, named, turn)
    return {
        "turn": turn,
        "messages": [
            *_dangling(state.get("messages", [])),
            HumanMessage(SYSTEM.render_user(question=question)),
            *fetched,
        ],
        "entries": [entry, *chips],
        "seen": cast(dict[str, list[int]], merge_refs(seen, found)),
        "notes": notes,
        "rounds": 0,  # a prefetch is code's: it takes none of the model's rounds
        "tool_turns": 0,
        "invalid": 0,
        "drafted": False,
        "draftable": list(dict.fromkeys(draftable)),  # what a prefetch shows never joins: customer words read
        "customer_read": bool(fetched) and TOOLS[PREFETCH_TOOL].customer_text,
        "nudged": False,
        "prefetched": bool(fetched),
        "spent": [],
        "pending": None,
    }


def _chip(call_id: str, name: str, result: ToolResult, ms: int, error: str | None) -> dict[str, Any]:
    """A tool call as the PO sees it: its name, what it found (count and ids), its time, its refusal."""
    summary = {"count": result.count, "ids": result.refs}
    chip: dict[str, Any] = {"id": call_id, "name": name, "summary": summary, "ms": ms}
    if result.story_id is not None:
        chip["story_id"] = result.story_id
    if error is not None:
        chip["error"] = error
    return chip


def _result_message(call_id: str, name: str, result: ToolResult) -> ToolMessage:
    return ToolMessage(
        render_result(name, result.data),
        tool_call_id=call_id,
        name=name,
        artifact={"data": result.data, "refs": result.refs, "count": result.count},
    )


async def prefetch(
    ctx: AssistantContext, named: Sequence[ObjectRef], turn: int
) -> tuple[list[AnyMessage], list[dict[str, Any]], Refs]:
    """The objects the PO named, fetched by code before the model's first turn: per object a `get_object` call
    (id `pre-…`) and its result, its chip marked `auto` (« trouvé par René »). A refusal (no such object) or a
    reader that fails is the result's `erreur`, which the model reads; the turn goes on."""
    tool = TOOLS[PREFETCH_TOOL]
    messages: list[AnyMessage] = []
    entries: list[dict[str, Any]] = []
    found: Refs = {}
    for ref in named:
        call_id = f"{PREFETCH_PREFIX}{uuid4().hex[:12]}"
        args = {"ref": str(ref)}
        await ctx.emit({"type": "tool_call", "id": call_id, "name": tool.name, "args": args, "auto": True})
        started = time.perf_counter()
        error: str | None = None
        try:
            result = await tool.run(tool.spec.args.model_validate(args), ctx.tools)
        except ToolError as e:
            error = str(e)
        except Exception:  # a reader failed (the database, Plane): a note for the model, never a failed turn
            log.exception("prefetch of %s failed", ref)
            error = f"{ref} : lecture impossible pour le moment"
        if error is not None:
            result = ToolResult(data={"erreur": error})
        ms = round((time.perf_counter() - started) * 1000)
        chip = {**_chip(call_id, tool.name, result, ms, error), "auto": True}
        await ctx.emit({"type": "tool_result", **chip})
        messages.append(AIMessage("", tool_calls=[{"name": tool.name, "args": args, "id": call_id}]))
        messages.append(_result_message(call_id, tool.name, result))
        entries.append({"kind": "tool", "turn": turn, "args": args, **chip})
        found = merge_refs(found, result.refs)
    return messages, entries, found


async def _status(ctx: AssistantContext, phase: str, **more: Any) -> None:
    if ctx.router.busy:  # another call holds the model: say so rather than look frozen
        await ctx.emit({"type": "status", "phase": "queued"})
    await ctx.emit({"type": "status", "phase": phase, **more})


def _call_error(call: Mapping[str, Any]) -> str | None:
    tool = TOOLS.get(call["name"])
    if tool is None:
        return f"outil inconnu : {call['name']!r} ; outils : {', '.join(TOOLS)}"
    try:
        tool.spec.args.model_validate(call["args"])
    except ValidationError as e:
        return f"arguments invalides pour {call['name']} : {e}"[:600]
    return None


async def agent(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    if state.get("rounds", 0) >= MAX_ROUNDS or state.get("tool_turns", 0) >= MAX_TOOL_TURNS:
        return {"next": "answer"}
    await _status(ctx, "thinking")
    turn = await ctx.router.tool_turn(tool_view(state, ctx.demo_now), TOOL_SPECS)
    counted: AssistantState = {
        "tool_turns": state.get("tool_turns", 0) + 1,
        "spent": [*state.get("spent", []), turn.tokens],
    }
    if not turn.message.tool_calls:  # its text is never shown (rule 2)
        if state.get("rounds", 0) == 0 and not state.get("nudged") and not state.get("prefetched"):
            # Nothing found yet this turn: a small model sometimes answers from nowhere (live: « Y a-t-il des
            # bugs bloquants ? »). Remind it once which tool answers what; a second « no tool » is taken as
            # meant. After a prefetch the data is there: no reminder (TOOLS_PLAN §2, point 9).
            return {**counted, "nudged": True, "next": "agent"}
        return {**counted, "next": "answer"}
    first = turn.message.tool_calls[0]  # one tool per round: the others are dropped, never run
    call: dict[str, Any] = {
        "name": first["name"],
        "args": first["args"],
        "id": first.get("id") or f"call-{uuid4().hex[:12]}",
    }
    asked = AIMessage("", tool_calls=[call])  # the transcript keeps the call alone, without any text
    error = _call_error(call)
    if error is None:
        return {**counted, "messages": [asked], "pending": call, "next": "tools"}
    refused = ToolMessage(
        render_result(call["name"], {"erreur": error}),
        tool_call_id=call["id"],
        name=call["name"],
        artifact={"data": {}, "refs": {}, "count": 0},
    )
    invalid = state.get("invalid", 0) + 1
    return {
        **counted,
        "messages": [asked, refused],
        "invalid": invalid,
        "next": "agent" if invalid <= MAX_INVALID else "answer",
    }


async def tools(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    call = state["pending"]
    assert call is not None  # `agent` sends only a validated call here
    tool = TOOLS[call["name"]]
    args = tool.spec.args.model_validate(call["args"])
    shown_args = args.model_dump(mode="json", exclude_none=True)
    await ctx.emit({"type": "tool_call", "id": call["id"], "name": tool.name, "args": shown_args})
    await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name})

    async def on_step(step: str) -> None:
        await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name, "step": step})

    draftable = state.get("draftable", [])
    env = ctx.tools.with_turn(
        story_intent=asks_for_story(state["question"]),
        draftable=draftable,
        drafted=state.get("drafted", False),
        on_step=on_step,
    )
    started = time.perf_counter()
    error: str | None = None
    try:
        result = await tool.run(args, env)
    except ToolError as e:
        error = str(e)
        result = ToolResult(data={"erreur": error})
    ms = round((time.perf_counter() - started) * 1000)
    customer_read = state.get("customer_read", False) or tool.customer_text
    chip = _chip(call["id"], tool.name, result, ms, error)
    await ctx.emit({"type": "tool_result", **chip})
    answer = _result_message(call["id"], tool.name, result)
    return {
        "messages": [answer],
        "entries": [{"kind": "tool", "turn": state["turn"], "args": shown_args, **chip}],
        "seen": cast(dict[str, list[int]], result.refs),
        "rounds": state.get("rounds", 0) + 1,
        "drafted": state.get("drafted", False) or result.story_id is not None,
        "draftable": draftable if customer_read else [*draftable, *result.refs.get("request", [])],
        "customer_read": customer_read or tool.customer_text,
        "pending": None,
    }


def fallback(state: AssistantState) -> Answer:
    """The code-written answer when the model's was refused twice: what the tools returned, by id."""
    results = _turn_data(state.get("messages", []))
    if not results:
        return Answer(reponse=f"{FALLBACK} Pouvez-vous reformuler ou préciser la question ?", refs=[])
    lines = [f"{FALLBACK} Voici ce que les outils ont rendu :", ""]
    refs: list[Ref] = []
    for m in results:
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        found: Mapping[str, Sequence[int]] = artifact.get("refs", {})
        lines.append(f"- {summary_line(m.name or 'outil', artifact.get('count', 0), {})}")
        for kind in REF_TYPES:
            refs.extend(Ref(type=kind, id=i) for i in found.get(kind, ()))
    return Answer(reponse="\n".join(lines), refs=list(dict.fromkeys(refs))[:MAX_REFS])


def turn_usage(spent: Sequence[Tokens | None]) -> dict[str, int | None]:
    """The turn's token usage, from what each of its model calls reported: sums and a maximum, by code."""
    total = total_tokens(spent)
    known = None if total is None else [t["input_tokens"] for t in spent if t is not None]
    return {
        "input_tokens": None if total is None else total["input_tokens"],
        "output_tokens": None if total is None else total["output_tokens"],
        "calls": len(spent),
        "context_tokens": max(known) if known else None,  # the largest prompt: how full the context got
        "context_window": None,  # no provider tells it cheaply (see the module docstring)
    }


async def answer(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    seen = state.get("seen", {})
    allowed = allowed_figures(state, ctx.demo_now)
    await _status(ctx, "answering")
    sent = ""
    spent = list(state.get("spent", []))
    result: Structured[Answer] | None = None
    stream = ctx.router.stream_structured(
        Answer, answer_view(state, ctx.demo_now), check=lambda a: check_answer(a, seen, allowed)
    )
    try:
        async with aclosing(stream) as events:
            async for event in events:
                if isinstance(event, Partial):
                    text = event.data.get("reponse")
                    if isinstance(text, str) and len(text) > len(sent) and text.startswith(sent):
                        await ctx.emit({"type": "token", "text": text[len(sent) :]})
                        sent = text
                elif isinstance(event, Retry):
                    sent = ""
                    spent.append(event.tokens)
                    await ctx.emit({"type": "reset", "reason": "check"})
                    await ctx.emit({"type": "status", "phase": "checking"})
                elif isinstance(event, Final):
                    result = event.result
                    spent.append(result.tokens)
    except LLMOutputError:
        result = None
    final = result.value if result is not None else fallback(state)
    if result is None and sent:
        await ctx.emit({"type": "reset", "reason": "fallback"})
    shown = {
        "text": final.reponse,
        "refs": [r.model_dump() for r in final.refs],
        "provider": None if result is None else result.provider,
        "model": None if result is None else result.model,
        "seconds": None if result is None else round(result.seconds, 2),
        "fallback": result is None,
    }
    at = ctx.clock().isoformat(timespec="seconds")
    await ctx.emit({"type": "answer", "at": at, **shown})
    usage = None if result is None else turn_usage(spent)  # a fallback is code's: no model answer to count
    if usage is not None:
        await ctx.emit({"type": "usage", **usage})
    entry = {"kind": "answer", "turn": state["turn"], "at": at, **shown, "usage": usage}
    return {"messages": [AIMessage(final.reponse)], "entries": [entry]}


def after_agent(state: AssistantState) -> str:
    return state.get("next", "answer")


def build_graph() -> StateGraph[AssistantState, AssistantContext, AssistantState, AssistantState]:
    graph = StateGraph(AssistantState, context_schema=AssistantContext)
    graph.add_node("prepare", prepare)
    graph.add_node("agent", agent)
    graph.add_node("tools", tools)
    graph.add_node("answer", answer)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "agent")
    graph.add_conditional_edges("agent", after_agent, ["tools", "agent", "answer"])
    graph.add_edge("tools", "agent")
    graph.add_edge("answer", END)
    return graph


GRAPH = build_graph().compile(name="assistant")  # drawn by the console; turns compile with the checkpointer


# ── Running a turn, reading a thread ────────────────────────────────────────────────────────────────


class TurnOutcome(BaseModel):
    run_id: int
    thread_id: str
    turn: int
    answer: dict[str, Any]


class ThreadView(BaseModel):
    thread_id: str
    entries: list[dict[str, Any]]  # the PO's messages, the tool chips and the answers, in order


CHAT_PREFIX = "chat-"  # every assistant thread id starts so; other graphs use their own (`story-…`)


def new_thread_id() -> str:
    return f"{CHAT_PREFIX}{uuid4().hex}"


def _config(thread_id: str, callbacks: Sequence[BaseCallbackHandler] = ()) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id}, "callbacks": list(callbacks)}


_closing: set["asyncio.Future[None]"] = set()  # run rows being closed after a stop, kept from the GC


async def run_turn(
    context: AssistantContext,
    thread_id: str,
    question: str,
    page: PageContext | None = None,
    on_started: Callable[[int], None] | None = None,
) -> TurnOutcome:
    """One PO message, from the first tool to the answer, recorded as a `run` (graph `assistant`)."""
    router = context.router
    provider = router.active
    model = router.configs[provider].model if provider != "replay" else "replay"
    run_id = await context.runs.start_run(provider, model, thread_id)
    if on_started is not None:
        on_started(run_id)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    ctx = replace(context, run_id=run_id)
    graph = build_graph().compile(checkpointer=ctx.checkpointer, name="assistant")
    graph_input: AssistantState = {
        "question": question,
        "context": None if page is None else page.model_dump(mode="json"),
    }
    started = time.perf_counter()

    def stats(**more: Any) -> dict[str, Any]:
        return {
            "thread_id": thread_id,
            "seconds": round(time.perf_counter() - started, 2),
            "steps": [s.model_dump() for s in recorder.steps()],
            **more,
        }

    try:
        state = cast(
            AssistantState, await graph.ainvoke(graph_input, _config(thread_id, callbacks), context=ctx)
        )
    except BaseException as e:  # a stop (CancelledError) is recorded like a failure, then goes on
        stopped = not isinstance(e, Exception)
        closing = asyncio.ensure_future(
            context.runs.finish_run(
                run_id, stats(stopped=True) if stopped else stats(error=f"{type(e).__name__}: {e}"[:500])
            )
        )
        _closing.add(closing)
        closing.add_done_callback(_closing.discard)
        await asyncio.shield(closing)  # a second stop while the row is written does not leave it open
        raise
    entries = state.get("entries", [])
    turn = state["turn"]
    chips = [e for e in entries if e["kind"] == "tool" and e["turn"] == turn]
    final = next(e for e in reversed(entries) if e["kind"] == "answer")
    await context.runs.finish_run(
        run_id,
        stats(
            turn=turn,
            tools=[c["name"] for c in chips],
            prefetched=sum(1 for c in chips if c.get("auto")),
            tool_errors=sum(1 for c in chips if "error" in c),
            rounds=state.get("rounds", 0),
            tool_turns=state.get("tool_turns", 0),
            invalid_calls=state.get("invalid", 0),
            fallback=final["fallback"],
        ),
    )
    return TurnOutcome(run_id=run_id, thread_id=thread_id, turn=turn, answer=final)


async def read_entries(checkpointer: BaseCheckpointSaver[Any], thread_id: str) -> list[dict[str, Any]]:
    """What the PO saw of a thread, from its checkpoint: empty when it has none (never used, or unknown)."""
    graph = build_graph().compile(checkpointer=checkpointer, name="assistant")
    snapshot = await graph.aget_state(_config(thread_id))
    values = cast(AssistantState, snapshot.values or {})
    return list(values.get("entries") or [])


async def read_thread(context: AssistantContext, thread_id: str) -> ThreadView | None:
    """The thread as the PO saw it, from its checkpoint; None when it has none (never used, or unknown)."""
    entries = await read_entries(context.checkpointer, thread_id)
    return ThreadView(thread_id=thread_id, entries=entries) if entries else None
