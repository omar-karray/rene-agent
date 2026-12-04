"""The ranking the PO reads (T5.3, ADR-039): the model's judgments of the last prioritize run, the PO's
overrides, and code re-ranking them, with no model call.

A prioritize run (`graphs/prioritize.py`) is the only place the model judges: per request an Impact level with
its justification and citations, a T-shirt effort, a MoSCoW ceiling, and an explanation. The run's last step
saves them (`Judgment`, one `score` row per ranked request). From then on everything is code:

- `rerank` rebuilds the domain candidates from the requests as they are now (their evidence, so Reach and
  Confidence are always counted from the feedback, hard rule 1), applies the stored judgments and the PO's
  overrides, and calls `scoring.prioritize`: rank, quadrant, MoSCoW under the capacity rule. A lens or an
  override re-ranks in milliseconds.
- The PO overrides the model's inputs, never code's counts (ADR-039): Impact level, Effort in story points,
  and the MoSCoW ceiling, which the capacity rule still applies to, as it does to the model's proposal. Reach
  and Confidence change only with the evidence.
- The explanation was written for the run's ranking. When the rank, the category, the lens or an override
  makes it describe another ranking, it is marked `rationale_stale` instead of being silently kept.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain import scoring
from app.domain.scoring import ImpactLevel, MoSCoW, MoscowReason, Quadrant, TShirt
from app.domain.vocabulary import Segment
from app.graphs.prioritize_assess import Assessment
from app.graphs.prioritize_explain import Explanation
from app.graphs.prioritize_moscow import MoscowProposal
from app.graphs.prioritize_store import CandidateSource
from app.seed.world import World

# ── What is stored ──────────────────────────────────────────────────────────────────────────────────


class Judgment(BaseModel):
    """The model's judgment of one request in one run, as `score.details` keeps it (agent row)."""

    model_config = ConfigDict(frozen=True)

    impact_level: ImpactLevel
    impact_justification: str
    cited_feedback_ids: tuple[str, ...]
    effort_tshirt: TShirt
    effort_rationale: str
    moscow_proposed: MoSCoW | None  # None: the proposal failed twice; the ceiling is then Must (ADR-031)
    moscow_justification: str | None
    rationale: str | None  # the explanation; None when it failed twice
    rationale_cited_ids: tuple[str, ...] = ()
    rank: int  # at run time: what the explanation describes
    category: MoSCoW


class Override(BaseModel):
    """The PO's current override of one request (`score.details` of its latest PO row); None fields are not
    overridden."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    impact_level: ImpactLevel | None = None
    effort_points: float | None = Field(default=None, gt=0, le=100)
    moscow: MoSCoW | None = None
    note: str | None = Field(default=None, max_length=500)

    @property
    def empty(self) -> bool:
        return self.impact_level is None and self.effort_points is None and self.moscow is None


class RunInfo(BaseModel):
    """The prioritize run the judgments come from."""

    model_config = ConfigDict(frozen=True)

    run_id: int
    scored_at: datetime
    lens: str | None


# ── What the API answers (`GET /prioritize`) ────────────────────────────────────────────────────────


class ReachView(BaseModel):
    value: float
    accounts: int
    by_segment: dict[Segment, int]
    weighted: bool


class ImpactView(BaseModel):
    level: ImpactLevel
    value: float
    justification: str  # the model's, written for its own level (an override shows in `overrides`)
    cited_feedback_ids: list[str]


class ConfidenceView(BaseModel):
    value: float
    level: str
    items: int
    channels: list[str]
    volume_ok: bool
    channels_ok: bool
    agreement_ok: bool
    pressure_cap: bool


class EffortView(BaseModel):
    points: float
    source: Literal["points", "tshirt"]
    tshirt: TShirt | None


class MoscowView(BaseModel):
    proposed: MoSCoW  # the ceiling: the PO's when overridden, else the model's (Must when it failed)
    category: MoSCoW
    reason: MoscowReason


class RankingItem(BaseModel):
    rank: int
    feature_request_id: int
    title: str
    matched_ref: str | None
    reach: ReachView
    impact: ImpactView
    confidence: ConfidenceView
    effort: EffortView
    value: float
    rice: float
    quadrant: Quadrant
    moscow: MoscowView
    flags: list[str]
    relayed_by_staff: list[str]  # feedback ids Cadenza staff wrote for the account (TT.3): « relayé par … »
    suspicious_excluded: list[
        str
    ]  # feedback ids scoring set aside as instructions to an AI (TT.2, signal #7)
    rationale: str | None
    rationale_stale: bool
    overrides: Override | None


class NotRanked(BaseModel):
    feature_request_id: int
    title: str
    reason: str  # bug_triage | no_scorable_evidence | not_assessed


class Ranking(BaseModel):
    run_id: int | None
    scored_at: datetime | None
    lens: str | None
    capacity: float
    items: list[RankingItem]
    excluded: list[NotRanked]  # bugs: severity triage, never ranked (signal #9)
    unscored: list[NotRanked]


# ── Code ────────────────────────────────────────────────────────────────────────────────────────────


def request_id(candidate_id: str) -> int:
    """`fr-12` → 12: prioritize's candidate ids are the feature requests'."""
    prefix, _, number = candidate_id.partition("-")
    if prefix != "fr" or not number.isdigit():
        raise ValueError(f"not a feature request candidate: {candidate_id!r}")
    return int(number)


def lens_weights(world: World, lens: str | None) -> Mapping[Segment, float] | None:
    if lens is None:
        return None
    for known in world.strategy.lenses:
        if known.id == lens:
            return known.segment_weights
    raise ValueError(f"unknown lens {lens!r}: one of {[x.id for x in world.strategy.lenses]}")


def judgments_of(
    plan: scoring.Prioritization,
    assessments: Mapping[str, Assessment],
    proposals: Mapping[str, MoscowProposal],
    explanations: Mapping[str, Explanation],
) -> dict[int, Judgment]:
    """What the run's model steps decided, per ranked request (the save step of the graph)."""
    judgments: dict[int, Judgment] = {}
    for item in plan.items:
        cid = item.score.candidate_id
        assessment = assessments[cid]  # a ranked request was assessed: no assessment, no score
        proposal = proposals.get(cid)
        explanation = explanations.get(cid)
        judgments[request_id(cid)] = Judgment(
            impact_level=assessment.impact,
            impact_justification=assessment.justification,
            cited_feedback_ids=item.score.impact.cited_feedback_ids,
            effort_tshirt=assessment.effort,
            effort_rationale=assessment.effort_rationale,
            moscow_proposed=None if proposal is None else proposal.category,
            moscow_justification=None if proposal is None else proposal.justification,
            rationale=None if explanation is None else explanation.text,
            rationale_cited_ids=() if explanation is None else explanation.cited_feedback_ids,
            rank=item.rank,
            category=item.moscow.category,
        )
    return judgments


def _not_ranked(source: CandidateSource, reason: str) -> NotRanked:
    return NotRanked(feature_request_id=request_id(source.id), title=source.title, reason=reason)


def rerank(
    sources: Sequence[CandidateSource],
    run: RunInfo | None,
    judgments: Mapping[int, Judgment],
    overrides: Mapping[int, Override],
    world: World,
    lens: str | None,
) -> Ranking:
    """The ranking now: current evidence, the run's judgments, the PO's overrides, code's rules. No model."""
    rules = world.strategy.scoring
    weights = lens_weights(world, lens)
    capacity = float(world.strategy.delivery.sprint_capacity_points)
    candidates: list[scoring.Candidate] = []
    proposals: dict[str, MoSCoW] = {}
    unscored: list[NotRanked] = []
    by_id = {s.id: s for s in sources}
    for source in sources:
        rid = request_id(source.id)
        if source.kind == "bug":
            candidates.append(scoring.Candidate(id=source.id, kind="bug", evidence=source.evidence))
            continue
        judgment = judgments.get(rid)
        if judgment is None:
            scorable, _ = scoring.partition_evidence(source.evidence)
            unscored.append(_not_ranked(source, "not_assessed" if scorable else "no_scorable_evidence"))
            continue
        override = overrides.get(rid, Override())
        points = override.effort_points or source.points
        candidates.append(
            scoring.Candidate(
                id=source.id,
                evidence=source.evidence,
                impact=scoring.ImpactAssessment(
                    level=override.impact_level or judgment.impact_level,
                    cited_feedback_ids=judgment.cited_feedback_ids,
                ),
                effort=scoring.EffortEstimate(points=points, tshirt=judgment.effort_tshirt),
            )
        )
        ceiling = override.moscow or judgment.moscow_proposed
        if ceiling is not None:
            proposals[source.id] = ceiling

    plan = scoring.prioritize(candidates, rules, capacity, weights, proposals)
    items: list[RankingItem] = []
    for ranked in plan.items:
        source = by_id[ranked.score.candidate_id]
        rid = request_id(source.id)
        judgment = judgments[rid]
        shown = overrides.get(rid)
        if shown is not None and shown.empty and not shown.note:
            shown = None  # every override cleared: nothing to show
        score = ranked.score
        stale = (
            run is None
            or run.lens != lens
            or (shown is not None and not shown.empty)
            or ranked.rank != judgment.rank
            or ranked.moscow.category != judgment.category
        )
        items.append(
            RankingItem(
                rank=ranked.rank,
                feature_request_id=rid,
                title=source.title,
                matched_ref=source.backlog,
                reach=ReachView(
                    value=score.reach.value,
                    accounts=len(score.reach.accounts),
                    by_segment=dict(score.reach.by_segment),
                    weighted=score.reach.weights is not None,
                ),
                impact=ImpactView(
                    level=score.impact.level,
                    value=score.impact.value,
                    justification=judgment.impact_justification,
                    cited_feedback_ids=list(score.impact.cited_feedback_ids),
                ),
                confidence=ConfidenceView(
                    value=score.confidence.value,
                    level=score.confidence.level,
                    items=score.confidence.items,
                    channels=list(score.confidence.channels),
                    volume_ok=score.confidence.volume_ok,
                    channels_ok=score.confidence.channels_ok,
                    agreement_ok=score.confidence.agreement_ok,
                    pressure_cap=score.confidence.pressure_cap,
                ),
                effort=EffortView(
                    points=score.effort.points, source=score.effort.source, tshirt=score.effort.tshirt
                ),
                value=score.value,
                rice=score.rice,
                quadrant=ranked.quadrant,
                moscow=MoscowView(
                    proposed=ranked.moscow.proposed,
                    category=ranked.moscow.category,
                    reason=ranked.moscow.reason,
                ),
                flags=list(score.flags),
                relayed_by_staff=[e.feedback_id for e in source.evidence if e.internal_author],
                suspicious_excluded=[  # scoring's own list: the badge (`flags`) reads the same one
                    x.feedback_id for x in score.excluded if x.reason == "suspicious_instruction"
                ],
                rationale=judgment.rationale,
                rationale_stale=stale,
                overrides=shown,
            )
        )
    excluded = [_not_ranked(by_id[e.candidate_id], e.reason) for e in plan.excluded]
    return Ranking(
        run_id=None if run is None else run.run_id,
        scored_at=None if run is None else run.scored_at,
        lens=lens,
        capacity=capacity,
        items=items,
        excluded=excluded,
        unscored=unscored,
    )
