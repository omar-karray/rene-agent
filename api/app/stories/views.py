"""What the story endpoints take and answer (the contract of S2's and S3's routes and of the UI pass; review
§8.6).

- `POST /stories/draft {request_id, another?}` → `StoryOutcome` (waiting at the review).
  `POST /stories/{id}/resume` takes a `ReviewDecision` → `StoryOutcome`. `POST /stories/{id}/push` retries a
  failed push → `StoryOutcome` (D6). `DELETE /stories/{id}` and `POST /stories/{id}/restore` → `StoryDeletion`
  (rev 2, ADR-114: a soft delete and its undo).
- `GET /stories` → `StoryListItem` rows; `GET /stories/{id}` → `StoryView`: the story as stored, the needs it
  cites with their words, the problem it solves, the Plane preview while it waits, the push error once it
  failed.
- `POST /stories/batch` (`BatchRequest`) → 202 and a run id; the run's report is a `BatchReport`, each request
  drafted, skipped (with its reason) or failed: `GET /stories/batch/{run_id}`, or `GET /stories/batch` for the
  latest. While the run goes on its report is `running` and holds the requests done so far.

Numbers are code's (counts, points, positions); the story's text and the needs' statements are René's (violet
on screen, with `generated_by`); the quotes are the customers' (neutral, quoted).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.vocabulary import Channel, Segment, WrittenBy
from app.screens.provenance import GeneratedBy
from app.stories.estimation.scale import Estimate
from app.stories.model import NeedRef, UserStory
from app.stories.review.invest import InvestVerdict
from app.stories.store import Status

# ── The PO's decision (the `interrupt()`'s answer) ──────────────────────────────────────────────────


ReviewAction = Literal["approve", "reject", "regenerate", "edit"]
WITH_STORY: frozenset[str] = frozenset({"approve", "edit"})  # the actions that may carry the PO's words


class ReviewDecision(BaseModel):
    """Approve (with the edited story, or as drafted), reject, ask for another draft, or `edit` (rev 2,
    ADR-114): save the PO's words and wait at the review again, nothing sent."""

    model_config = ConfigDict(frozen=True)

    action: ReviewAction
    story: UserStory | None = None  # the PO's edits: with `approve`, or required with `edit`

    @model_validator(mode="after")
    def _edits_with_their_action(self) -> "ReviewDecision":
        if self.story is not None and self.action not in WITH_STORY:
            raise ValueError("an edited story comes with `approve` or `edit` only")
        if self.story is None and self.action == "edit":
            raise ValueError("`edit` comes with the edited story")
        return self


# ── One story ───────────────────────────────────────────────────────────────────────────────────────


class StoryOutcome(BaseModel):
    """Where a story stands after an invocation (a draft, a decision, a retried push). René's draft-story tool
    reads `story_id`; `tests/stories/test_packages_contract.py` pins v1's fields."""

    run_id: int
    story_id: int
    thread_id: str
    status: Status
    waiting: bool  # paused at the PO's review
    story: UserStory
    invest: InvestVerdict | None = None  # None: see invest_failure
    invest_failure: str | None = None
    estimate: Estimate | None = None  # None: see estimate_failure
    estimate_failure: str | None = None
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    export_key: str | None = None
    push_error: str | None = None  # approved, the push failed: retry with `POST /stories/{id}/push`
    generated_by: GeneratedBy | None = None


class StoryListItem(BaseModel):
    """A row of `GET /stories`. The views: « Pour vous » (`waiting`, and `approved` with `push_error`),
    « Envoyées » (`pushed`), « Rejetées », « Toutes »; the counts and filters are the screen's, on these
    rows."""

    story_id: int
    request_id: int
    title: str
    status: Status
    waiting: bool
    points: int | None
    invest_passed: bool | None
    push_error: str | None = None
    batch_run_id: int | None = None  # « lot RUN-412 », a fact of the row and a filter
    drafted_at: datetime | None = None  # when the current text was drafted (its run's start): the row's time
    request_title: str | None = None  # the request's shown title (the PO's when they set one)
    title_by: WrittenBy | None = None  # « po » while the PO's title edit stands (`stories/written_by.py`)
    plane_issue_id: str | None = None  # once sent: Plane's id
    plane_ref: str | None = None  # « CAD-104 » once sent, from the backlog snapshot; None while unknown
    split_suggested: bool = False  # code's rule on the points (`estimation.scale.split_suggested`)


class NeedCited(BaseModel):
    """A need the story rests on, as « Pourquoi » shows it: one evidence card per need."""

    ref: NeedRef
    need_id: int
    feedback_key: str  # « FB-412 », opens the feedback panel
    statement: str  # René's words (violet)
    quotes: list[str]  # the customer's, verbatim (neutral)
    module: str | None = None
    channel: Channel | None = None
    account_id: str | None = None  # None: the sender matched no account
    account_name: str | None = None
    segment: Segment | None = None


class ProblemView(BaseModel):
    """« Problème traité » : « problème 2 du thème »."""

    index: int  # 1-based
    of: int  # the theme's problems
    text: str


class EvidenceCounts(BaseModel):
    """Code's counts beside the story (`basis.cited.tally_evidence`): retours, accounts, accounts per
    segment."""

    feedback: int
    accounts: int
    segments: dict[str, int]


class PlanePreview(BaseModel):
    """Exactly what Plane will receive, shown before « Valider et envoyer dans Plane »."""

    name: str
    description_html: str
    labels: list[str]
    priority: str
    parent_ref: str | None = None  # « CAD-7 » when drafted as a child of a matched work item (D5)
    external_id: str


class StoryView(BaseModel):
    """`deleted_at` set: the PO deleted it (rev 2, ADR-114); it waits for nothing, and its `request_id` is
    None once its request was deleted too (« sans demande »)."""

    story_id: int
    request_id: int | None
    status: Status
    waiting: bool
    story: UserStory
    needs: list[NeedCited] = []  # the cited needs; [] for a story drafted before TV.1
    problem: ProblemView | None = None
    counts: EvidenceCounts | None = None
    new_since_draft: int | None = None  # « N nouveaux retours depuis la rédaction » (S5); None: not computed
    new_feedback_ids: list[int] = []  # those retours, by feedback id
    invest: InvestVerdict | None = None
    invest_failure: str | None = None
    estimate: Estimate | None = None
    estimate_failure: str | None = None
    plane_preview: PlanePreview | None = None  # while it waits for the PO
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    plane_url: str | None = None
    push_error: str | None = None
    batch_run_id: int | None = None
    parent_story_id: int | None = None
    ranking_run_id: int | None = None  # the plan the request's rank was read from (`story.basis`)
    rank: int | None = None
    generated_by: GeneratedBy | None = None
    deleted_at: datetime | None = None
    title_by: WrittenBy | None = None  # « po » while the PO's title edit stands (`stories/written_by.py`)


class StoryDeletion(BaseModel):
    """`DELETE /stories/{id}` and `POST /stories/{id}/restore`: where the story stands after the call."""

    story_id: int
    request_id: int | None  # None: deleted with its request (« sans demande »), it cannot come back
    status: Status
    deleted_at: datetime | None


# ── A batch (`draft_stories`) ───────────────────────────────────────────────────────────────────────

SkipReason = Literal["bug", "has_story", "in_backlog", "rejected", "in_flight"]
BatchItemOutcome = Literal["drafted", "skipped", "failed"]


class BatchRequest(BaseModel):
    n: int = Field(default=5, ge=1, le=20)  # decision 12: N = 5 by default
    lens: str | None = None
    include_rejected: bool = False  # draft again a request whose story the PO rejected
    trigger: Literal["console", "screen"] = "screen"  # who started it, kept in the run's stats


class BatchItem(BaseModel):
    request_id: int
    key: str
    title: str
    position: int | None  # its plan position; None: outside the plan
    outcome: BatchItemOutcome
    skip_reason: SkipReason | None = None
    backlog_ref: str | None = None  # with `in_backlog`: « déjà dans le backlog : CAD-x »
    story_id: int | None = None  # drafted, or the existing one it was skipped for
    error: str | None = None  # with `failed`


class BatchReport(BaseModel):
    """`stopped`: the model became unreachable; the requests not reached yet are not listed (a re-run drafts
    them). `failed`: the run itself crashed, with the lines it had reached."""

    run_id: int
    status: Literal["running", "done", "failed", "stopped"]
    started_at: datetime
    requested: int  # N
    lens: str | None = None
    drafted: int
    skipped: int
    failed: int
    items: list[BatchItem]  # in plan order
