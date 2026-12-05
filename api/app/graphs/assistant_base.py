"""What every module of René's chat tools shares (T8.1, TU.4): what a tool reads (`ToolEnv` and its ports),
what it returns (`ToolResult`, `ToolError`), and how it shows text written from customer words (rule 11).

Its own module so the tool modules depend on it and not on each other: `assistant_tools` (the model-visible
tools) uses `assistant_objects` (the objects `get_object` fetches), and both, like the lanes to come (backlog,
knowledge, canon), build on this one.

What a tool returns (`ToolResult`):
- `data`: compact JSON, ids everywhere (rule 5), numbers rounded as the screens show them. The model reads it
  inside `<donnees_outil>` (rule 11). Customer words appear only as `texte_client`: the extraction's key
  quote, defused (every `<` becomes U+2039, so no text can close `<donnees_outil>` or open a tag) and capped
  at 280 characters, never a raw slice of the text. A flagged item (`suspicious_instruction`, signal #7) keeps
  `signale: true` and `texte_client: null`: its text never reaches the model (ARCHITECTURE §12); the PO reads
  it in the side sheet. No author name or e-mail: never selected.
- `refs`: the ids the result showed, by type: what the answer may cite (`seen` in the graph).
- `figures()`: the numbers of every non-id field: what the answer may write (hard rule 1, checked by code).
  Id fields are named `id`, `…_id` or `…_ids`, so the check knows them by name.

A refusal the model should read (an unknown lens, a bug sent to `draft_story`, an object that does not exist)
is a `ToolError`, in French, naming the tool that would help: the graph hands it back as the tool's answer.
"""

from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.catalog_routes import ThemeView
from app.domain.vocabulary import Segment
from app.feedback_routes import FeedbackRow, RequestLink, ThemeLink
from app.graphs.assistant_refs import RecordType, Refs, RefType
from app.graphs.prioritize_llm import numbers_in
from app.graphs.prioritize_ranking import Ranking
from app.graphs.stories_store import Status
from app.request_routes import RequestDetail
from app.retrieval.feedback_search import SearchHit
from app.triage_routes import TriageView

QUOTE_CHARS = 280
MODEL_TEXT_CHARS = 600  # a justification or rationale the model wrote during prioritize
FLAGGED_NOTE = "texte retenu : consigne adressée à une IA (signalé) ; la PO le lit dans la fiche du retour"


class ToolError(Exception):
    """A refusal the model reads as the tool's answer (French), e.g. an unknown lens."""


@dataclass(frozen=True)
class ToolResult:
    data: dict[str, Any]
    refs: Refs = field(default_factory=dict)
    count: int = 0  # the chip's number: « 8 retours »
    story_id: int | None = None  # a draft the PO can decide on from the chat (approval card)

    def figures(self) -> set[Decimal]:
        return figures(self.data)


def _is_id_key(key: str) -> bool:
    return key == "id" or key.endswith("_id") or key.endswith("_ids")


def figures(data: Any, key: str = "") -> set[Decimal]:
    """Every number a tool result shows outside its id fields, including those inside its texts (a date, a
    rationale's « 12 comptes »): what an answer may write."""
    if _is_id_key(key):
        return set()
    if isinstance(data, bool) or data is None:
        return set()
    if isinstance(data, int | float):
        return {Decimal(str(data))}
    if isinstance(data, str):
        return numbers_in(data)
    if isinstance(data, Mapping):
        return set().union(*(figures(v, str(k)) for k, v in data.items())) if data else set()
    if isinstance(data, list | tuple):
        return set().union(*(figures(v, key) for v in data)) if data else set()
    return set()


def defuse(text: str) -> str:
    """Every `<` swapped for U+2039: stricter than the extraction's `defuse` (which swaps its own delimiters
    only), because the chat's blocks hold JSON and several delimiters (`donnees_outil`, `contexte_ecran`)."""
    return text.replace("<", "\u2039")


def capped(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else f"{flat[:limit].rstrip()}…"


def model_text(text: str | None, limit: int = MODEL_TEXT_CHARS) -> str | None:
    """A text written from customer words (a justification, a theme summary): defused, capped."""
    return None if text is None else defuse(capped(text, limit))


def customer_text(quote: str | None, suspicious: bool) -> dict[str, Any]:
    """The customer's words as a tool shows them: the key quote, defused and capped; nothing when flagged."""
    if suspicious:
        return {"texte_client": None, "signale": True, "note": FLAGGED_NOTE}
    return {"texte_client": None if quote is None else defuse(capped(quote, QUOTE_CHARS)), "signale": False}


def merge_refs(*parts: Mapping[RefType, Iterable[int]]) -> Refs:
    out: Refs = {}
    for part in parts:
        for kind, ids in part.items():
            known = out.setdefault(kind, [])
            known.extend(i for i in ids if i not in known)
    return {k: v for k, v in out.items() if v}


def int_ids(ids: Iterable[str | int]) -> list[int]:
    """Scoring keeps feedback ids as strings (`"212"`): the chat cites them as numbers."""
    return [int(i) for i in ids]


def day(at: datetime | None) -> str | None:
    return None if at is None else at.date().isoformat()


# ── Ports: what the tools read, faked in the tests ──────────────────────────────────────────────────


class AssistantData(Protocol):
    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]: ...

    async def themes(self) -> list[ThemeView]: ...

    async def ranking(self, lens: str | None) -> Ranking:
        """`ValueError` on an unknown lens."""
        ...

    async def triage(self) -> list[TriageView]: ...

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]: ...

    async def feedback_links(self, feedback_id: int) -> tuple[list[ThemeLink], list[RequestLink]]:
        """The themes and the requests a feedback belongs to, as its sheet lists them."""
        ...

    async def request_detail(self, request_id: int, lens: str | None) -> RequestDetail | None:
        """The request as its page reads it (`GET /requests/{id}`); None: no such request. `ValueError` on an
        unknown lens."""
        ...

    async def work_item_refs(self, item_ids: Collection[str]) -> dict[str, str]:
        """The Plane references (CAD-12) of these work items, by Plane id, from the backlog snapshot; an item
        the snapshot does not hold (Plane down, pushed since) is missing."""
        ...

    async def request_kind(self, request_id: int) -> Literal["feature", "bug"] | None:
        """None: no such request."""
        ...

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        """The PO's selection is checked against the database before the model hears of it."""
        ...


class StoryCard(BaseModel):
    """Where a story stands, for the model and for the chat's approval card."""

    model_config = ConfigDict(frozen=True)

    story_id: int
    request_id: int
    status: Status
    waiting: bool  # paused at the PO's review: the card offers to decide
    title: str
    persona_id: str
    evidence_ids: tuple[int, ...]
    points: int | None
    invest_passed: bool | None
    plane_issue_id: str | None = None


OnStep = Callable[[str], Awaitable[None]]


class StoryDrafts(Protocol):
    async def waiting_for(self, request_id: int) -> StoryCard | None:
        """The newest draft of this request still waiting for the PO, if any (no model call)."""
        ...

    async def draft(self, request_id: int, on_step: OnStep) -> StoryCard:
        """Draft a story (model calls); it waits for the PO's review. `on_step(node)` follows the steps."""
        ...

    async def card(self, story_id: int) -> StoryCard | None: ...


@dataclass(frozen=True)
class ToolEnv:
    """What a tool call may use: the readers, the stories, and this turn's facts."""

    data: AssistantData
    drafts: StoryDrafts
    story_intent: bool = False  # the PO's message of this turn asks for a story
    # The requests a story may be drafted for: named by the PO (the message, the screen's selection) or shown
    # by a tool before this turn read any customer text, so a quote cannot choose which request.
    draftable: frozenset[int] = frozenset()
    drafted: bool = False  # a draft_story already ran in this turn
    on_step: OnStep | None = None

    def with_turn(
        self, *, story_intent: bool, draftable: Iterable[int], drafted: bool, on_step: OnStep
    ) -> "ToolEnv":
        return replace(
            self, story_intent=story_intent, draftable=frozenset(draftable), drafted=drafted, on_step=on_step
        )
