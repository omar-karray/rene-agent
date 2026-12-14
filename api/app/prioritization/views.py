"""What the prioritization endpoints answer (the contract of V3's routes and of the UI pass; review §7.5).

`GET /prioritize` answers a `PlanView`: the horizon, the capacity bar, the two lanes in plan order with the
cut line, what is not ranked and why. `POST /prioritize/preview` answers a `PreviewView` (the moves of a
what-if, computed by code, never saved), and René's `simulate_ranking` reads the same. An override is a
`reprioritize` change-log entry (`POST /changes`); `overrides.service.Overrides` answers it as an
`OverrideEntryView`, and René's `propose_priority` writes a `PriorityProposalView`. The paths stay
`/prioritize` and `/triage` (owner decision 7).

Every number is code's; the model's words are the justifications, the ceiling's justification and the
rationale (violet on screen, with `generated_by`). Keys (« REQ-12 ») are the PO's handles (`domain/keys.py`).
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.changes.service import UndoState
from app.domain.vocabulary import (
    BugLife,
    BugStatus,
    ChangeActor,
    ChangeVia,
    ProposalStatus,
    Segment,
    Severity,
    StoryStatus,
)
from app.prioritization.judging.explain import WhyLines
from app.prioritization.overrides.model import Override
from app.prioritization.rules.factors import EffortSource
from app.prioritization.rules.plan import CutLineCrossing, SprintPin, StaleFact
from app.prioritization.rules.scoring import (
    ConfidenceLevel,
    Flag,
    ImpactLevel,
    MoSCoW,
    MoscowReason,
    Quadrant,
    TShirt,
)
from app.screens.provenance import GeneratedBy

NotRankedReason = Literal["no_scorable_evidence", "not_judged", "judging_failed"]
SprintChange = SprintPin | Literal["none"]  # a what-if's pin: in, out, or `none` to take it away

# ── The plan (`GET /prioritize`) ────────────────────────────────────────────────────────────────────


class RunRef(BaseModel):
    """The latest prioritization run that judged anything (the header's chip)."""

    run_id: int
    judged_at: datetime
    provider: str | None = None
    model: str | None = None


class HorizonView(BaseModel):
    """« Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités »."""

    sprints: int
    default_sprints: int  # `strategy.yaml`'s: `sprints` differs while the PO tries another (never saved)
    sprint_points: float
    total_points: float
    reserve_share: float  # 0.2
    reserve_points: float
    feature_points: float
    next_sprint_points: float  # the cut line's budget


class BudgetView(BaseModel):
    category: MoSCoW  # must, should, could
    points: float  # the effort placed in this category
    committed_cumulative: float  # this category and the ones above it
    limit: float  # its cumulative ceiling on the feature capacity (Must ≤ 60 %, Must + Should ≤ 80 %, …)


class CapacityView(BaseModel):
    """The stacked bar: Must, Should, Could, the bug reserve, what is free; the cut line marked on it."""

    budgets: list[BudgetView]
    committed: float  # Must + Should + Could
    free: float  # the feature capacity left
    reserve_points: float


class ThemeRollupView(BaseModel):
    """« thème : N comptes » beside Reach (decision 8: shown only, never ranked)."""

    theme_id: int
    label: str
    accounts: int
    request_ids: list[int]  # the theme's other requests


class ReachView(BaseModel):
    value: float
    accounts: int
    by_segment: dict[Segment, int]
    weighted: bool  # a lens weighted it
    theme: ThemeRollupView | None = None


class ImpactView(BaseModel):
    level: ImpactLevel
    value: float
    justification: str  # the model's, for its own level (an override shows in `override`)
    okr: str | None = None  # the OKR it serves, checked against the canon (a chip)
    cited_need_ids: list[int]
    cited_feedback_ids: list[str]


class ConfidenceView(BaseModel):
    """The factor and each criterion it was computed from (decision 4: accounts, channels, agreement,
    grounding; pressure caps it)."""

    value: float
    level: ConfidenceLevel
    accounts: int
    channels: list[str]
    volume_ok: bool
    channels_ok: bool
    agreement_ok: bool
    grounding_ok: bool
    pressure_cap: bool


class EffortView(BaseModel):
    points: float
    source: EffortSource  # « PO », « stories », « taille de René »
    tshirt: TShirt | None = None
    story_ids: list[int] = []


class MoscowView(BaseModel):
    proposed: MoSCoW  # the ceiling applied: the PO's when overridden, else the model's after the cap
    model_proposed: MoSCoW | None  # the model's own; None: it failed twice (the ceiling is then Must)
    capped: bool  # the weak-signal cap lowered the model's (decision 3)
    category: MoSCoW  # where the capacity rule placed it; Won't reads « Pas cet horizon »
    reason: MoscowReason


class MovementView(BaseModel):
    """« ↑3 depuis RUN-745 »."""

    previous_run_id: int
    delta: int | None  # positive = up; None: new in the plan


class RationaleView(BaseModel):
    text: str  # René's 2-3 sentences (violet)
    cited_need_ids: list[int]
    cited_feedback_ids: list[str]
    stale: bool
    changed: list[StaleFact] = []  # the facts that moved since it was written
    generated_by: GeneratedBy | None = None


class FeatureItem(BaseModel):
    """One row of the « Fonctionnalités » lane, in plan order."""

    position: int
    rice_rank: int  # the « rang RICE » column
    request_id: int
    key: str
    title: str
    theme_id: int | None = None
    matched_ref: str | None = None  # the backlog work item it matched (« CAD-7 »)
    reach: ReachView
    impact: ImpactView
    confidence: ConfidenceView
    effort: EffortView
    value: float
    rice: float
    quadrant: Quadrant
    moscow: MoscowView
    next_sprint: bool  # above the cut line: « Prochain sprint »; the PO's pin is `override.sprint`
    movement: MovementView | None = None  # None: no previous run
    flags: list[Flag]
    relayed_by_staff: list[str] = []  # feedback ids Cadenza staff wrote for the account (TT.3)
    suspicious_excluded: list[str] = []  # feedback ids set aside as instructions to an AI (signal #7)
    why: WhyLines  # code's three blocks
    rationale: RationaleView | None = None  # None: out of the horizon and not asked, or it failed
    judged_on_current_needs: bool  # False: « évaluation antérieure aux derniers retours » (fingerprint)
    override: Override | None = None
    waiting_proposal_id: int | None = None  # René's proposal on it, waiting (the violet dot)
    generated_by: GeneratedBy | None = None  # the run and prompts behind its judgment


class BugSheetState(BaseModel):
    """Where a bug's sheet stands (rev 2, the plan's bugs view): its latest live sheet, its status on the
    story graph's pattern, and once sent, its work item and its life read from the Plane mirror."""

    id: int
    status: StoryStatus
    plane_ref: str | None = None  # « CAD-214 », once sent and read in the mirror
    life: BugLife | None = None  # once sent, when the mirror has its work item
    new_reports: int = 0  # reports since the fix (`reopened`)


class BugItem(BaseModel):
    """One row of the « Bugs » lane, in severity order, inside the reserve; or, in `PlanView.bugs_out`, a bug
    out of it (fixed in Plane, or « ne sera pas corrigé »)."""

    position: int
    request_id: int
    key: str
    title: str
    theme_id: int | None = None
    severity: Severity  # the effective one: the PO's when they set one, else code's
    code_severity: Severity  # code's triage, before the PO's
    severity_po: Severity | None = None  # the PO's (`request.po_severity`), set through the change log
    status: BugStatus = "to_triage"  # `request.bug_status`; NULL reads « à trier »
    sheet: BugSheetState | None = None  # None: no live sheet
    now: bool  # S1: « à traiter maintenant »
    blocking: bool
    large: bool
    account_count: int
    accounts: dict[Segment, int]
    last: datetime | None = None


class NotRanked(BaseModel):
    request_id: int
    key: str
    title: str
    reason: NotRankedReason
    theme_id: int | None = None


class ValueEffortView(BaseModel):
    value_median: float
    effort_median: float


class PlanView(BaseModel):
    run: RunRef | None  # None: no v2 run yet
    lens: str | None
    horizon: HorizonView
    capacity: CapacityView
    cut_line: int  # features above the line, from the top of `features`
    features: list[FeatureItem]
    bugs: list[BugItem]
    bugs_out: list[BugItem] = []  # out of the lane: fixed in Plane (not reopened), or « ne sera pas corrigé »
    unscored: list[NotRanked]
    not_judged: int  # « nouvelles demandes non évaluées : n »
    stale_judgments: int  # judged on needs that have changed since (fingerprint)
    value_effort: ValueEffortView | None = None  # the value/effort tab's lines; None when nothing is ranked
    pinned_points: float = 0.0  # the effort the PO pinned in the next sprint (ADR-092)
    pinned_over_capacity: bool = False  # it exceeds `horizon.next_sprint_points`: every pin still holds


# ── What-if (`POST /prioritize/preview`, René's `simulate_ranking`) ─────────────────────────────────


class ChangeInput(BaseModel):
    """One hypothetical override; None fields keep the current value (`sprint: none` takes the pin away)."""

    request_id: int
    impact_level: ImpactLevel | None = None
    effort_points: float | None = Field(default=None, gt=0, le=100)
    moscow: MoSCoW | None = None
    sprint: SprintChange | None = None


class PreviewRequest(BaseModel):
    lens: str | None = None
    horizon_sprints: int | None = Field(default=None, ge=1, le=12)
    changes: list[ChangeInput] = Field(default=[], max_length=10)


class MoveView(BaseModel):
    """One feature whose place changes (the ghost arrow)."""

    request_id: int
    key: str
    title: str
    before_position: int | None
    after_position: int | None
    before_category: MoSCoW | None
    after_category: MoSCoW | None
    crossed: CutLineCrossing | None = None


class PreviewView(BaseModel):
    # The what-if it answers, as asked: René's simulation in the chat opens on the screen with it (TU.12)
    request: PreviewRequest
    lens: str | None
    horizon: HorizonView
    cut_line_before: int
    cut_line_after: int
    moves: list[MoveView]  # only the features that move; empty: the change moves nothing
    pinned_points: float = 0.0  # after the what-if: the effort pinned in the next sprint
    pinned_over_capacity: bool = False  # after the what-if: it exceeds one sprint's feature points


# ── Overrides through the change log ────────────────────────────────────────────────────────────────


class OverrideEntryView(BaseModel):
    """A `reprioritize` change-log entry: who changed which request's override, from what to what."""

    id: int
    at: datetime
    actor: ChangeActor
    via: ChangeVia
    request_id: int
    key: str
    before: Override
    after: Override
    proposal_id: int | None = None  # René's proposal it applied, if any
    thread_id: str | None = None
    undoes_id: int | None = None  # this entry undid that one
    undone_by: int | None = None
    undo: UndoState


class PriorityProposalView(BaseModel):
    """René's proposed override, waiting for the PO at the `interrupt()`, with its code-computed diff."""

    id: int
    status: ProposalStatus
    request_id: int
    key: str
    title: str
    before: Override
    after: Override
    note: str  # René's reason (violet)
    moves: list[MoveView]  # what it would move, computed by code when proposed
    cut_line_before: int
    cut_line_after: int
    entry_id: int | None = None  # its change-log entry, once applied
    thread_id: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


# ── A run's line (the console, René's activity digest) ──────────────────────────────────────────────


class RunSummary(BaseModel):
    """What a prioritization run did, computed by code (review §5.4: a better run line)."""

    run_id: int
    trigger: Literal["console", "analysis"]
    judged: int  # requests judged in this run (new or changed fingerprint, or « Tout réévaluer »)
    reused: int  # requests whose stored judgment still matches
    failed: int  # requests whose answer failed twice
    stopped: str | None = None  # the provider was lost: what was judged is saved
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )
    categories: dict[MoSCoW, int]  # the features per category under the horizon
    bugs: dict[Severity, int]  # the bug lane per severity
    top: list[int]  # the first three features of the plan, by request id
    capacity: float | None = None  # the horizon's feature capacity; None: the run reached no plan
    committed: float | None = None  # the points Must + Should + Could commit of it
    unscored: int = 0  # features not ranked: no need to show the model, not judged, or judging failed
