"""Reads what the PO wants before René answers (TC.36, ADR-106): the router's read and the path it opens.

Five intents, a closed list (`IntentKind`), each with its path (for a question, what it is `about`):

- `what_if`: she supposes a change to the plan; code runs `simulate_ranking` with the arguments read here, and
  the answer is written from its result (rule 1: every figure is the simulation's);
- `docs`: she asks how René himself works (his app, his console, his docs); code runs his docs search with her
  message;
- `change`: she asks to change something for real; the agent loop, with its proposal tools when writes are on.
  The read names which `action` (rev 2 L6.2, `actions.py`, a closed list in product words; `unclear` when it
  is none of them or cannot be told): code loads the skill that does it, and opens the guided analysis
  itself for an analysis;
- `question`: anything else; the agent loop, as before. A question whose answer is the ranking itself or the
  bugs' triage says so (`about`): code reads that list first (`about_call`, a prefetch), then the loop. A
  small model otherwise answered « quelle demande est juste sous la ligne de coupe ? » with no tool, or with
  one object read (golden ranking set, Gemma 4, 2026-12-11);
- `acknowledge` (René logic 1, the owner's pick 4, 2026-12-12): she only acknowledges (« ok », « merci »,
  « parfait », « c'est fait »), asks and orders nothing. Right after a card of this conversation was decided
  (`Asked.decided`), code confirms it from the change log, no tool, no model (`read_intent`, the `noted`
  path); with no card decided, the agent loop answers as for a question. A message that acknowledges and
  asks or orders something is that other intent (« ok mais renomme aussi TH-12 » is a change).

**Code reads first** (`read_by_code`): when one of `hints.py`'s rules reads the message alone, no model is
called (for a what-if, only when code also reads its one change). Three readings of code's own come before
them (René logic 2): a typed « oui » / « non » that decided a card of this conversation is an acknowledgment
(code confirms it, `noted`: no model writes over the card); a skill's command with only keys after it
(« /organiser REQ-290 ») names objects, not a change: a question (René looks and offers, he proposes nothing
yet); and her « oui » right after such a command accepts what René offered: a change. **Else the model**
(`read_by_model`): one structured call on the turn's own router, so its provider and model, the cloud one
masked (rule 12); the prompt `read_intent.md`; the answer `IntentAnswer`, validated with one retry fed its
error (rule 2). A what-if's slots are `simulate_ranking`'s own arguments (`SimulateRankingArgs`): nothing
beyond what that tool accepts can be read.

**What it reads** (`Asked`): only what the PO typed or code wrote (rule 11): her message, her message before
it, her page and selection, the keys code resolved from her words and the conversation's subject, and the
cards of this conversation she decided since her last message (by key and outcome). Never a tool's data,
never a title.

**The path** (`route_of`), by code: a what-if or a docs question goes to code's own call only when its read
holds (confidence not low, a supposition read, each of its requests one she designated, its tool bound);
anything else goes to the agent loop, with the reason (`fallback`), never to an error.

Pure but for the model call: the eval runner (`evals/intent/run.py`) reads through the same functions.
"""

import re
import time
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Any, Literal, get_args

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.assistant.actions import UNCLEAR, IntentAction
from app.assistant.graph.hints import code_intent, supposed_change
from app.assistant.refs import ObjectRef
from app.assistant.skills.commands import COMMAND, command_in
from app.assistant.tools.readers.simulate import SimulateRankingArgs
from app.core.llm import LLMOutputError, LLMRouter, Tokens
from app.core.prompts import load_prompt
from app.domain.changes import typed_decision
from app.domain.keys import find_keys

PROMPT = load_prompt("read_intent")

IntentKind = Literal["what_if", "docs", "change", "question", "acknowledge"]
INTENT_KINDS: tuple[IntentKind, ...] = get_args(IntentKind)
Confidence = Literal["high", "medium", "low"]
Source = Literal["code", "model"]  # who read the intent
# The path: code's call, the agent loop, or the guided analysis code opens on an analysis read (rev 2 L6.2,
# `graph/read_intent.py`; never `route_of`'s, which reads no skill), or code's confirmation of a decided card
# (`noted`, René logic 1: `graph/read_intent.py`, which reads the cards decided)
Route = Literal["simulation", "docs", "agent", "guided", "noted"]
# What a question is about when its answer is a list code ranks (rev 2 layer 3): the ranking itself, or the
# bugs' triage. Code reads that list first, as a prefetch (`about_call`); any other question: None.
About = Literal["ranking", "bug_triage"]

WHAT_IF_TOOL = "simulate_ranking"
DOCS_TOOL = "search"  # v2's search, `scope=docs` (the router serves the v2 set only)
DOCS_QUERY_CHARS = 200  # `search`'s `query` cap
# The list code reads first for a question about it: v2's `list_items`, as the set's gists name the ranking
# (v1's `get_ranking`) and the bugs' triage (v1's `get_bug_triage`).
ABOUT_CALLS: dict[About, tuple[str, dict[str, Any]]] = {
    "ranking": ("list_items", {"type": "request", "sort": "rank"}),
    "bug_triage": ("list_items", {"type": "request", "kind": "bug", "sort": "severity"}),
}

NONE = "(aucun)"


class IntentAnswer(BaseModel):
    """`read_intent.md` v8's answer: what the PO wants, how sure the read is, a what-if's arguments, what a
    question is about, a change's action."""

    model_config = ConfigDict(extra="forbid")

    kind: IntentKind
    confidence: Confidence
    simulation: SimulateRankingArgs | None = Field(
        default=None, description="seulement pour what_if : les arguments de la simulation, sinon null"
    )
    about: About | None = Field(
        default=None,
        description="seulement pour question : ranking (le classement lui-même), bug_triage (le tri des "
        "bugs), sinon null",
    )
    action: IntentAction | None = Field(
        default=None,
        description="seulement pour change : l'action demandée, une de la liste ; unclear si ce n'en est "
        "aucune ou si elle ne se dit pas ; sinon null",
    )


@dataclass(frozen=True)
class Asked:
    """What the router reads, all of it typed by the PO or written by code (rule 11)."""

    message: str
    before: str | None = None  # her message before this one in the thread
    screen: Sequence[str] = ()  # her page and her selection, as code writes them
    designated: Sequence[ObjectRef] = ()  # the objects code resolved from her words, the subject after them
    # the cards of this conversation she decided since her last message, by key and outcome, as code writes
    # them (`proposals.decided_cards`): what an acknowledgment answers
    decided: Sequence[str] = ()

    def requests(self) -> list[int]:
        """The requests she designated, in order: what a what-if may suppose a change of."""
        return [int(r.id) for r in self.designated if r.type == "request"]


@dataclass(frozen=True)
class Reading:
    """One read of the PO's intent: by code (no confidence, no call), or by the model with its cost."""

    kind: IntentKind
    source: Source
    confidence: Confidence | None = None  # the model's; None when code read it
    simulation: SimulateRankingArgs | None = None  # a what-if's arguments
    about: About | None = None  # a question about the ranking or the bugs' triage (the model's read only)
    # a change's action (rev 2 L6.2): `unclear` when the model named none; None for any other kind. As read:
    # code checks it against the objects named (`actions.fit_action`) where it acts on it
    action: IntentAction | None = None
    seconds: float | None = None  # the model's call, its retry included
    attempts: int | None = None
    tokens: Tokens | None = None  # the answering attempt's, as the provider reported them
    refused: str | None = None  # both attempts refused (rule 2): why; the turn goes to the agent loop

    @property
    def holds(self) -> bool:
        """Whether the read holds (`read_holds`): what the tools bound and a skill's load go by."""
        return read_holds(self.source, self.confidence)


def read_holds(source: Source, confidence: Confidence | None) -> bool:
    """Whether a read holds: code's own, or the model's at high or medium confidence. A low one, or a read
    refused twice (no confidence), does not."""
    return source == "code" or confidence in ("high", "medium")


# What may join the keys after a bare command (« /organiser REQ-290 et REQ-291 »): no word that asks anything.
_JOINING = re.compile(r"\b(?:et|ou)\b|[^\w]", re.IGNORECASE)


def bare_command(message: str) -> bool:
    """A skill's command with nothing after it but keys (« /organiser REQ-290 », « /story REQ-12 et
    REQ-13 »): it starts the skill on objects and asks no change (René logic 2)."""
    match = COMMAND.match(message)
    if match is None or command_in(message) is None:
        return False
    rest = message[match.end() :]
    for start, end, _ in reversed(list(find_keys(rest))):
        rest = rest[:start] + " " + rest[end:]
    return not _JOINING.sub("", rest).strip()


def read_by_code(asked: Asked) -> Reading | None:
    """The intent code reads alone; None when the model must read. In order (René logic 2):

    - her typed « oui » / « non » that decided a card of this conversation (`Asked.decided`): an
      acknowledgment, which code confirms from the change log (`noted`), with no model to write over the
      card (14 Dec bench: a model's answer to that « oui » said nothing had changed, and the next rename
      imitated it with no tool);
    - a skill's command with only keys after it (`bare_command`): a question, René looks and offers;
    - her « oui » right after such a command: she accepts what René offered, a change;
    - else `hints.code_intent`'s rules, with a what-if's one change (`hints.supposed_change`); None for no
      rule or two, or a what-if whose change code cannot read alone."""
    typed = typed_decision(asked.message)
    if typed is not None and asked.decided:
        return Reading("acknowledge", "code")
    if bare_command(asked.message):
        return Reading("question", "code")
    if typed == "apply" and asked.before is not None and bare_command(asked.before):
        return Reading("change", "code", action=UNCLEAR)
    kind = code_intent(asked.message)
    if kind is None:
        return None
    if kind != "what_if":
        return Reading(kind, "code")
    args = supposed_change(asked.message, asked.requests())
    if args is None:
        return None
    try:
        simulation = SimulateRankingArgs.model_validate(args)
    except ValidationError:  # a value the tool refuses (« 20 sprints », « 0 point »): the model reads it
        return None
    return Reading("what_if", "code", simulation=simulation)


def _lines(items: Sequence[str]) -> str:
    return "\n".join(f"- {i}" for i in items) if items else NONE


def intent_messages(asked: Asked) -> list[BaseMessage]:
    """The router's call: its instructions, then the PO's words and code's lines, each in its block."""
    user = PROMPT.render_user(
        question=asked.message,
        precedent=asked.before or NONE,
        contexte=_lines(asked.screen),
        designes=_lines([str(r) for r in asked.designated]),
        decidees=_lines(asked.decided),
    )
    return [SystemMessage(PROMPT.render_system()), HumanMessage(user)]


async def read_by_model(router: LLMRouter, asked: Asked) -> Reading:
    """The model's read on the router's provider and model (masked on the cloud), validated with one retry;
    an answer refused twice is a read that holds nothing (the agent loop answers), never a failed turn. A
    provider out of service raises, as any call of the turn would."""
    started = time.monotonic()
    try:
        result = await router.structured(IntentAnswer, intent_messages(asked))
    except LLMOutputError as e:
        seconds = round(time.monotonic() - started, 2)
        return Reading("question", "model", seconds=seconds, attempts=2, refused=str(e)[:300])
    value = result.value
    return Reading(
        value.kind,
        "model",
        confidence=value.confidence,
        simulation=pruned(value.simulation) if value.kind == "what_if" else None,
        about=value.about if value.kind == "question" else None,
        action=action_of(value),
        seconds=round(result.seconds, 2),
        attempts=result.attempts,
        tokens=result.tokens,
    )


def action_of(answer: IntentAnswer) -> IntentAction | None:
    """A change's action as the read keeps it: the model's, `unclear` when it named none; None for any other
    kind, whatever the model wrote (as `about` outside a question)."""
    if answer.kind != "change":
        return None
    return answer.action or UNCLEAR


async def read(router: LLMRouter, asked: Asked) -> Reading:
    """Code's read when it holds, else the model's."""
    return read_by_code(asked) or await read_by_model(router, asked)


def pruned(simulation: SimulateRankingArgs | None) -> SimulateRankingArgs | None:
    """The simulation the model read, without the changes that carry no value (a request named, nothing
    supposed of it: « moitié moins d'effort » has no figure to read, Gemma, intent eval 2026-12-09); None
    when nothing is left to suppose, so the agent loop takes the turn (rule 1: the router computes none)."""
    if simulation is None:
        return None
    kept = [c for c in simulation.changes if c.impact_level or c.effort_points or c.moscow]
    left = simulation.model_copy(update={"changes": kept})
    return left if supposes(left) else None


def supposes(simulation: SimulateRankingArgs | None) -> bool:
    """Whether a simulation's arguments suppose anything: a change, a lens or a horizon."""
    return simulation is not None and bool(
        simulation.changes or simulation.lens or simulation.horizon_sprints
    )


def route_of(reading: Reading, allowed: Collection[int], bound: Collection[str]) -> tuple[Route, str | None]:
    """The path a read opens, and why a what-if or a docs question still goes to the agent loop (None when it
    takes its own path, or when its path is the loop). `allowed`: the requests the PO designated or has on
    screen, the only ones a simulation may change; `bound`: the turn's tools."""
    if reading.refused is not None:
        return "agent", "the read was refused twice"
    if reading.kind in ("change", "question", "acknowledge"):  # an acknowledgment's `noted`: the node's
        return "agent", None
    if reading.confidence == "low":
        return "agent", "low confidence"
    if reading.kind == "docs":
        return ("docs", None) if DOCS_TOOL in bound else ("agent", f"{DOCS_TOOL} not bound")
    if WHAT_IF_TOOL not in bound:
        return "agent", f"{WHAT_IF_TOOL} not bound"
    if not supposes(reading.simulation):
        return "agent", "no supposition read"
    assert reading.simulation is not None  # `supposes` said so
    stray = [c.request for c in reading.simulation.changes if c.request not in allowed]
    if stray:
        return "agent", f"{ObjectRef('request', stray[0])} not designated by the PO"
    return "simulation", None


def simulation_args(simulation: SimulateRankingArgs) -> dict[str, Any]:
    """The arguments as `simulate_ranking` is called with them: each request by its key (« REQ-12 »), absent
    values left out."""
    args = simulation.model_dump(mode="json", exclude_none=True)
    for change, parsed in zip(args.get("changes", []), simulation.changes, strict=True):
        change["request"] = str(ObjectRef("request", parsed.request))
    return args


def code_call_args(route: Route, reading: Reading, message: str) -> tuple[str, dict[str, Any]]:
    """The tool code calls for a path, and its arguments: the simulation read, or the docs search with her
    message."""
    if route == "simulation":
        assert reading.simulation is not None  # `route_of` opens it only with a supposition
        return WHAT_IF_TOOL, simulation_args(reading.simulation)
    return DOCS_TOOL, {"query": message.strip()[:DOCS_QUERY_CHARS], "scope": "docs"}


def about_call(reading: Reading, bound: Collection[str]) -> tuple[str, dict[str, Any]] | None:
    """The list code reads before the agent loop for a question about the ranking or the bugs' triage
    (`about`), when its tool is bound; None for any other read."""
    if reading.about is None:
        return None
    name, args = ABOUT_CALLS[reading.about]
    return (name, dict(args)) if name in bound else None


def intent_record(reading: Reading, route: Route, fallback: str | None) -> dict[str, Any]:
    """The read as the turn keeps it (state, run stats, live event, the bench's trace)."""
    return {
        "kind": reading.kind,
        "source": reading.source,
        "confidence": reading.confidence,
        "route": route,
        "fallback": fallback,
        "simulation": None if reading.simulation is None else simulation_args(reading.simulation),
        "about": reading.about,
        "action": reading.action,
        "seconds": reading.seconds,
        "attempts": reading.attempts,
    }
