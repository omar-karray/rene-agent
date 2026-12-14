"""Defines the `assistant` graph's state, its injected context, and a turn's input (the PO's page).

Two transcripts live in the state, both whole in the checkpoint: `messages`, what the model was told, and
`entries`, what the PO saw (messages, tool chips, answers, a failed turn's error). Per-turn counters start at
zero in `prepare`. `AssistantContext` holds everything a turn talks to: the real clients in the API, fakes in
the tests.
"""

import operator
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Protocol, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.message import add_messages
from langgraph.runtime import Runtime
from pydantic import BaseModel, ConfigDict

from app.assistant.cleanup.port import CleanupSession
from app.assistant.guided.port import GuidedSession
from app.assistant.memory.budget import ContextBudget
from app.assistant.refs import RecordType
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v2 import V2
from app.core.llm import LLMRouter, Tokens
from app.runtime.calls import CallSink

MAX_QUESTION_CHARS = 2000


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


WRITABLE_TYPES: tuple[RecordType, ...] = (
    "request",
    "theme",
    "feedback",
    "story",  # René's cards on a story: edit, reject, delete (rev 2 layer 4b)
)  # what a write may name: a story's request, a proposal's request or theme, a need's feedback (rev 2)


# The object selected on the PO's screen, as the web sends it.
class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: RecordType
    id: int


class PageContext(BaseModel):
    """Where the PO is: rendered by code as data in `<contexte_ecran>`, never as an instruction."""

    model_config = ConfigDict(extra="forbid")

    page: Page
    selection: Selection | None = None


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
    """One thread's state: the turn's input, both transcripts, the focus, and this turn's counters."""

    question: str  # a turn's input
    context: dict[str, Any] | None  # a turn's input: PageContext as JSON
    # A turn's input: the button of a guided entry the PO pressed (`guided.moves.GuidedButton` as JSON, TC.37)
    guided_button: dict[str, Any] | None
    turn: int
    messages: Annotated[list[AnyMessage], add_messages]  # what the model was told, whole
    entries: Annotated[list[dict[str, Any]], operator.add]  # what the PO saw: messages, chips, answers
    seen: Annotated[dict[str, list[int]], merge_seen]
    notes: list[str]  # trusted notes of this turn: page, selection, stories
    rounds: int
    tool_turns: int
    invalid: int
    recovered: int  # this turn's tool calls the model wrote as text, recovered by code (ADR-121 quirk)
    drafted: bool
    proposed: bool  # a proposal tool wrote a proposal this turn: one change at a time (ADR-091)
    # René's draft offer (ADR-091, owner rule C): the request `draft_story` was refused for, the PO having
    # named it but not asked for a story, or the one code's own line offers a story for (a story written as
    # chat text was refused, rev 2), recorded by code, never read from René's text. It lives one turn: a
    # short « oui » to the next message asks for that request's story, and nothing else.
    offered_draft: int | None
    confirmed_draft: int | None  # this turn: the request the PO's « oui » asked a story for
    # Rev 2 layer 4b (L5.2): the offer was for another story beside the one waiting (code's line under the
    # waiting draft's card), so the « oui » drafts a new one; this turn's « oui » to such an offer.
    offered_another: bool
    confirmed_another: bool
    # The stories still open at the PO's last message (waiting, or approved with a send to retry): read again
    # at the next one, so code sees one sent, rejected or deleted on its card and ends the story skill
    # (`graph/story_turn.watch`, rev 2 layer 4b).
    stories_waiting: list[int]
    sheets_waiting: list[int]  # the same for the bugs' sheets (ADR-123): their send, reject or delete ends it
    writable: dict[str, list[int]]  # what a write may name in this turn, by type (`ToolEnv.writable`)
    customer_read: bool  # a tool of this turn returned customer words: later ids do not join `writable`
    nudged: bool  # the turn's first tool turn called no tool: reminded once to (`views.NUDGE`)
    steered: str | None  # the tool offered alone in a first round (a what-if: `simulate_ranking`), or None
    # The tools this turn's agent calls bound (`binding.bound_tools`, by the router's read): their scope
    # (`reads` or `reads+writes`) and names; None when no agent call ran (a code path, a question code asked)
    bound: dict[str, Any] | None
    # This turn's intent as `read_intent` read it (TC.36, ADR-106, `intent.intent_record`): kind, who read it,
    # confidence, the path taken and why a code path fell back; None when not read (router off, a skill, v1)
    intent: dict[str, Any] | None
    refused_calls: list[dict[str, Any]]  # this turn's tool calls code refused: name, args, why (ADR-100)
    # code read what the PO named (not context only, `CONTEXT_TYPES`), or the list her question is about: no
    # no-tool reminder
    prefetched: bool
    spent: list[Tokens | None]  # each model call of this turn, in order: its tokens (None: not reported)
    # The validated tool call `tools` runs; `by_code`: code chose it (TC.36); `prefetch`: the list a question
    # is about (the ranking, the bugs' triage), read by code before the agent loop
    pending: dict[str, Any] | None
    clarify: dict[str, Any] | None  # a bare number names several objects: the question code asks (ADR-060)
    guided: dict[str, Any] | None  # this turn's step of the guided analysis (`guided.moves.Step`), code's
    # The proposal the thread's last guided step showed (TC.37), kept across turns: a typed « oui » answers it
    guided_shown: int | None
    # A feedback the PO named while that card waited (`/analyser FB-412`): passed with her next answer, which
    # takes it next; then cleared
    guided_next: int | None
    # René's question at the last guided step (`guided.moves.Asked`, rev 2 layer 4a: which scope, read again,
    # « plus tard » or « sans suite »), kept for the PO's next answer; cleared by the next step
    guided_asked: dict[str, Any] | None
    # The card the thread's last step of the guided cleanup showed (LT 5c, rev 2 layer 4b), kept across turns
    # while the cleanup waits on it (a card, or stopped over it): a typed « oui » inside « Organiser les
    # demandes » answers it; cleared once the cleanup ends
    cleanup_shown: int | None
    next: Literal["tools", "agent", "answer", "guide"]  # `guide`: `read_intent`'s analysis read (rev 2 L6.2)
    # What the PO and René are talking about (`memory/focus.py`, ADR-061), kept across turns; read it with
    # `focus_of(state)`.
    focus: dict[str, Any]
    named: list[dict[str, Any]]  # what the PO named or pointed at this turn: their choice wins over a tool's
    focus_block: str  # this turn's `<focus>` text, rendered once by `prepare`, fixed for the prompt cache
    focus_cut: int  # the working set's lines `focus_block` left out (the budget)
    budget_log: list[dict[str, Any]]  # this turn's model calls, tokens per block (`budget.measure`)
    # What happened since the PO's last message (ADR-064, `memory/activity.py`): the newest activity event the
    # conversation has seen, kept across turns; the mark before this turn (`get_activity`'s « last_message »);
    # this turn's `<activite>` text, written once by `prepare`.
    activity_mark: int | None
    activity_from: int | None
    activity_block: str
    # René logic 1 (owner, 2026-12-12): the thread's proposals already decided at the PO's last message, kept
    # across turns (`proposals.Standing.known`); this turn, the cards the PO decided since
    # (`Standing.decided`, ids, oldest first): what an acknowledgment confirms (`noted`, set by
    # `read_intent`, read by `answer`).
    proposals_decided: list[int]
    decided_since: list[int]
    decided_cards: list[str]  # the same cards as the intent reader reads them (`proposals.decided_cards`)
    noted: list[int] | None
    undone_since: list[int]  # the change-log entries undone since the PO's last message (`Awareness.undone`)


Event = dict[str, Any]  # one live event the PO's chat receives (JSON)
Emit = Callable[[Event], Awaitable[None]]


async def _ignore(_: Event) -> None:
    """The default `emit`: a turn with no listener sends its events nowhere."""
    return None


class RunLog(Protocol):
    """Where a turn records its run: one row per turn, with its stats."""

    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        """Opens the turn's run row, already tied to its thread: deleting a conversation finds every run of
        it by `stats.thread_id`, a run that never finished (an API killed mid-turn) included."""
        ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        """Closes the turn's run row with its stats."""
        ...


def _utc_now() -> datetime:
    """The real time, in UTC: when a message was written."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class AssistantContext:
    """Everything a turn talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    tools: ToolEnv
    checkpointer: BaseCheckpointSaver[Any]
    runs: RunLog
    demo_now: datetime  # what « nous sommes le … » says (rule 13)
    writes: bool = False  # `ASSISTANT_WRITES` (D7): the write tool is bound, René may propose changes
    # `ASSISTANT_INTENT` (TC.36, ADR-106): René reads the PO's intent first (`read_intent`). The product
    # passes the setting (on by default); this default is the graph's own, off, so a test of something else
    # scripts no read and every turn goes to the agent loop as before.
    intent: bool = False
    # The guided analysis the Flux panel shows (TC.37): « Analyser les retours » drives it by code. None: no
    # session here (a test of something else): the command says so.
    guided: GuidedSession | None = None
    # The guided cleanup of the backlog (LT 5c, rev 2 layer 4b): « Organiser les demandes » drives it by code.
    # None: no session here (a test of something else): its steps say so.
    cleanup: CleanupSession | None = None
    # René's read tool set (ADR-068, ADR-084): the six general tools, `v2`, the only one since TC.35
    # (ADR-110). The product passes the set the `ASSISTANT_TOOLS` setting resolves to (`dependencies.py`).
    toolset: ToolSet = V2
    calls: CallSink | None = None
    emit: Emit = _ignore
    clock: Callable[[], datetime] = _utc_now  # when a message was written, shown to the PO (real time)
    run_id: int = 0
    # Tokens per call and block (ADR-061); the API sets the settings' window, and each turn fits its calls in
    # the window of the model that answers it (`ContextBudget.for_model`, in `run_turn`).
    budget: ContextBudget = field(default_factory=ContextBudget)
    # The signed-in PO's display name (the gate's `Remote-Name`, owner report R13), said in the instructions;
    # set by `run_turn` only when the turn runs on a self-hosted model: never sent to a cloud provider (rule
    # 12, the owner's word). None: no name said (« la PO »).
    po_name: str | None = None


Context = Runtime[AssistantContext]  # what every node receives beside the state
