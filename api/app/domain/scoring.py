"""Prioritisation scoring (T5.1): RICE, value/effort, MoSCoW capacity rule.

Pure code: no I/O, no LLM, no clock.

Hard rule 1 (ADR-003, PLAN D9): the LLM reads and writes, code computes. The model only picks an Impact
*level* against the rubric of `seed/world/strategy.yaml` (and a MoSCoW *proposal*); every number below is
computed here, from the evidence, with the parameters of `strategy.yaml` (`ScoringRules`).

Formulas (each factor keeps its inputs, so the "Pourquoi ?" drawer can take any number apart; rule 5)
- Evidence: only `feature_request` and `ux` feedback scores. A `bug` goes to severity triage (signal #9),
  `question`/`praise`/`churn_risk` are not requests, and a `suspicious_instruction` item (signal #7) is
  excluded from every factor, whatever its kind. Excluded items are listed with their reason.
- Reach      R = number of distinct accounts in the evidence; with a lens, R = Σ over those accounts of
               `segment_weights[segment]` (one weight per account, never per message).
- Impact     I = `impact_scale[level]` (minimal 0.25, low 0.5, medium 1, high 2, massive 3); the level
               comes from the LLM, citations outside the scored evidence are ignored and listed.
- Confidence C from three criteria: volume (items ≥ `min_items`), channel diversity (distinct
               channels ≥ `min_channels`), agreement (≥ `min_agreement`), where
               agreement = max(#{s ≤ +band}, #{s ≥ -band}) / n over the sentiments s (neutral items,
               |s| ≤ band, agree with either side).
               3 criteria met → high (1.0), 2 → medium (0.8), 0-1 → low (0.5).
               Single-account pressure caps C at low.
- Pressure   `single_account_pressure` when the evidence comes from one account, or only from internal
               authors (sales). Reach stays the true count (1 for the planted signal #8).
- Effort     E = story points when known, else the LLM's T-shirt size mapped to points
               (`effort_tshirt_points`). Points, not person-weeks, so Effort and capacity share one unit.
               E > 0.
- Value      V = R x I x C;  RICE = V / E.
- Quadrant   value/effort on the medians of the scored set: V ≥ median → high value, E ≥ median → high
               effort (both inclusive). quick_win (high V, low E), big_bet (high, high), fill_in (low, low),
               time_sink (low V, high E).
- Rank       RICE descending; tie → lower Effort first (cheaper first), then candidate id ascending.
               RICE is compared rounded to 9 decimals so float noise never decides a tie.
- MoSCoW     (D9, ADR-035) Musts first, as in DSDM. The LLM's proposal is a ceiling (no proposal = Must).
               Items are placed by ceiling, proposed Musts then Shoulds then Coulds, in rank order within a
               ceiling; each gets the highest category, from its ceiling down to Could, that keeps every
               cumulative budget it touches: Must ≤ must x capacity, Must + Should ≤ should x capacity,
               Must + Should + Could ≤ could x capacity (60 / 80 / 100 % by default). Nothing fits → Won't.
               So a Could ranked higher never takes the capacity a proposed Must needs. First fit: a smaller
               item further down may still take budget a bigger one above could not use.
- Flags      single_account_pressure, suspicious_evidence_excluded, weak_signal (C is low),
               no_evidence (nothing left to score), in this order.

Periods ("the last 8 weeks") are applied upstream when the evidence is collected: nothing here reads time.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from itertools import pairwise
from statistics import median
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.vocabulary import Channel, FeedbackKind, Segment

ImpactLevel = Literal["minimal", "low", "medium", "high", "massive"]
TShirt = Literal["XS", "S", "M", "L", "XL"]
ConfidenceLevel = Literal["low", "medium", "high"]
MoSCoW = Literal["must", "should", "could", "wont"]
Quadrant = Literal["quick_win", "big_bet", "fill_in", "time_sink"]
Flag = Literal["single_account_pressure", "suspicious_evidence_excluded", "weak_signal", "no_evidence"]
EvidenceExclusion = Literal["suspicious_instruction", "bug", "not_a_request"]
MoscowReason = Literal["within_budget", "demoted_over_budget", "over_capacity", "proposed_wont"]
SentimentClass = Literal["negative", "neutral", "positive"]

IMPACT_LEVELS: tuple[ImpactLevel, ...] = get_args(ImpactLevel)  # ascending
TSHIRTS: tuple[TShirt, ...] = get_args(TShirt)  # ascending
FLAG_ORDER: tuple[Flag, ...] = get_args(Flag)
SCORABLE_KINDS: frozenset[FeedbackKind] = frozenset({"feature_request", "ux"})
COMMITTED: tuple[MoSCoW, ...] = ("must", "should", "could")  # categories that consume capacity, highest first
RANK_DIGITS = 9
EPS = 1e-9  # budget and threshold comparisons: 0.6 x 40 must admit exactly 24 points

_QUADRANTS: dict[tuple[bool, bool], Quadrant] = {
    (True, False): "quick_win",
    (True, True): "big_bet",
    (False, False): "fill_in",
    (False, True): "time_sink",
}


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ── Rules (strategy.yaml → `scoring:`) ──────────────────────────────────────────────────────────────


class ImpactStep(_Frozen):
    level: ImpactLevel
    value: float = Field(gt=0)
    label: str
    rubric: str  # French, rendered into the Impact prompt (T5.2)


class ConfidenceRules(_Frozen):
    min_items: int = Field(ge=1)
    min_channels: int = Field(ge=1)
    min_agreement: float = Field(gt=0, le=1)
    neutral_band: float = Field(ge=0, lt=1)
    values: dict[ConfidenceLevel, float]

    @model_validator(mode="after")
    def _ordered(self) -> ConfidenceRules:
        v = self.values
        if set(v) != set(get_args(ConfidenceLevel)) or not 0 < v["low"] <= v["medium"] <= v["high"] <= 1:
            raise ValueError(
                "confidence values must cover low, medium, high with 0 < low <= medium <= high <= 1"
            )
        return self


class MoscowRules(_Frozen):
    """Cumulative shares of the capacity: Must ≤ must, Must+Should ≤ should, Must+Should+Could ≤ could."""

    must: float = Field(gt=0)
    should: float = Field(gt=0)
    could: float = Field(gt=0)

    @model_validator(mode="after")
    def _ordered(self) -> MoscowRules:
        if not self.must <= self.should <= self.could:
            raise ValueError("MoSCoW shares are cumulative: must <= should <= could")
        return self


class ScoringRules(_Frozen):
    impact_scale: tuple[ImpactStep, ...]
    confidence: ConfidenceRules
    effort_tshirt_points: dict[TShirt, float]
    moscow: MoscowRules

    @model_validator(mode="after")
    def _scales(self) -> ScoringRules:
        if tuple(s.level for s in self.impact_scale) != IMPACT_LEVELS:
            raise ValueError(f"impact_scale must list every impact level once, in the order {IMPACT_LEVELS}")
        values = [s.value for s in self.impact_scale]
        if any(a >= b for a, b in pairwise(values)):
            raise ValueError("impact values must increase from minimal to massive")
        sizes = self.effort_tshirt_points
        points = [sizes.get(t, 0) for t in TSHIRTS]
        if set(sizes) != set(TSHIRTS) or any(a >= b for a, b in pairwise(points)):
            raise ValueError(f"T-shirt sizes must cover {TSHIRTS} with increasing points")
        return self

    def impact_value(self, level: ImpactLevel) -> float:
        return {s.level: s.value for s in self.impact_scale}[level]


# ── Inputs ──────────────────────────────────────────────────────────────────────────────────────────


class Evidence(_Frozen):
    """One feedback item behind a candidate, as extraction (T4.1) and the canon describe it."""

    feedback_id: str
    account_id: str
    segment: Segment
    channel: Channel
    kind: FeedbackKind
    sentiment: float = Field(ge=-1, le=1)
    internal_author: bool = False  # written by Cadenza staff (e.g. the sales rep of signal #8)
    suspicious_instruction: bool = False  # signal #7: never scores


class ImpactAssessment(_Frozen):
    """What the LLM returns for Impact (T5.2): a rubric level and the feedback it cites."""

    level: ImpactLevel
    cited_feedback_ids: tuple[str, ...] = ()


class EffortEstimate(_Frozen):
    points: float | None = Field(default=None, gt=0)  # story points of an estimated story
    tshirt: TShirt | None = None  # the LLM's fallback estimate

    @model_validator(mode="after")
    def _present(self) -> EffortEstimate:
        if self.points is None and self.tshirt is None:
            raise ValueError("an effort needs story points or a T-shirt size")
        return self


class Candidate(_Frozen):
    """A request of kind feature (or a bug, which is never scored) with its evidence."""

    id: str
    kind: Literal["feature", "bug"] = "feature"
    evidence: tuple[Evidence, ...] = ()
    impact: ImpactAssessment | None = None
    effort: EffortEstimate | None = None

    @model_validator(mode="after")
    def _unique_evidence(self) -> Candidate:
        ids = [e.feedback_id for e in self.evidence]
        if len(set(ids)) != len(ids):
            raise ValueError(
                f"{self.id}: duplicate feedback ids {sorted({i for i in ids if ids.count(i) > 1})}"
            )
        return self


# ── Outputs: every factor with its inputs ───────────────────────────────────────────────────────────


class ExcludedEvidence(_Frozen):
    feedback_id: str
    reason: EvidenceExclusion


class ReachFactor(_Frozen):
    value: float
    accounts: tuple[str, ...]
    by_segment: dict[Segment, int]  # accounts per segment
    weights: dict[Segment, float] | None  # the lens weights used, None = plain count
    feedback_ids: tuple[str, ...]


class ImpactFactor(_Frozen):
    level: ImpactLevel
    value: float
    cited_feedback_ids: tuple[str, ...]
    ignored_citations: tuple[str, ...]  # cited by the LLM but not in the scored evidence


class ConfidenceFactor(_Frozen):
    value: float
    level: ConfidenceLevel
    items: int
    channels: tuple[Channel, ...]
    agreement: float
    volume_ok: bool
    channels_ok: bool
    agreement_ok: bool
    pressure_cap: bool


class EffortFactor(_Frozen):
    points: float
    source: Literal["points", "tshirt"]
    tshirt: TShirt | None


class FeatureScore(_Frozen):
    candidate_id: str
    reach: ReachFactor
    impact: ImpactFactor
    confidence: ConfidenceFactor
    effort: EffortFactor
    value: float  # R x I x C
    rice: float  # V / E
    flags: tuple[Flag, ...]
    feedback_ids: tuple[str, ...]  # the evidence actually scored
    excluded: tuple[ExcludedEvidence, ...]


class MoscowDecision(_Frozen):
    candidate_id: str
    proposed: MoSCoW  # the ceiling: the LLM's (or PO's) proposal, Must when none
    category: MoSCoW
    reason: MoscowReason
    effort: float
    committed_after: float  # Must + Should + Could points once this item is placed (fill order); Won't: final


class RankedItem(_Frozen):
    rank: int
    score: FeatureScore
    quadrant: Quadrant
    moscow: MoscowDecision


class ExcludedCandidate(_Frozen):
    candidate_id: str
    reason: Literal["bug_triage"]


class Prioritization(_Frozen):
    capacity: float
    items: tuple[RankedItem, ...]
    excluded: tuple[ExcludedCandidate, ...]


class Medians(_Frozen):
    """The quadrant lines of the value/effort chart."""

    value: float
    effort: float


class MoscowBudget(_Frozen):
    """One committed category against its cumulative ceiling (Must ≤ 60 %, Must + Should ≤ 80 %, …)."""

    category: MoSCoW
    points: float  # the effort placed in this category
    committed_cumulative: float  # this category and the ones above it
    limit: float  # its cumulative ceiling: share x capacity


# ── Factors ─────────────────────────────────────────────────────────────────────────────────────────


def partition_evidence(
    evidence: Iterable[Evidence],
) -> tuple[tuple[Evidence, ...], tuple[ExcludedEvidence, ...]]:
    """Split into scorable evidence and excluded items (input order kept). Suspicion wins over kind."""
    eligible: list[Evidence] = []
    excluded: list[ExcludedEvidence] = []
    for e in evidence:
        if e.suspicious_instruction:
            excluded.append(ExcludedEvidence(feedback_id=e.feedback_id, reason="suspicious_instruction"))
        elif e.kind == "bug":
            excluded.append(ExcludedEvidence(feedback_id=e.feedback_id, reason="bug"))
        elif e.kind not in SCORABLE_KINDS:
            excluded.append(ExcludedEvidence(feedback_id=e.feedback_id, reason="not_a_request"))
        else:
            eligible.append(e)
    return tuple(eligible), tuple(excluded)


def reach(evidence: Iterable[Evidence], weights: Mapping[Segment, float] | None = None) -> ReachFactor:
    """Distinct accounts, or the sum of one segment weight per account (summed in account-id order)."""
    items = tuple(evidence)
    segments: dict[str, Segment] = {}
    for e in items:
        known = segments.setdefault(e.account_id, e.segment)
        if known != e.segment:
            raise ValueError(f"{e.account_id}: the evidence gives two segments ({known}, {e.segment})")
    accounts = tuple(sorted(segments))
    by_segment: dict[Segment, int] = {}
    for a in accounts:
        by_segment[segments[a]] = by_segment.get(segments[a], 0) + 1
    if weights is None:
        value = float(len(accounts))
    else:
        missing = sorted(set(by_segment) - set(weights))
        if missing:
            raise ValueError(f"no weight for segment {missing[0]!r} in the lens")
        value = sum(weights[segments[a]] for a in accounts)
    return ReachFactor(
        value=value,
        accounts=accounts,
        by_segment=dict(sorted(by_segment.items())),
        weights=None if weights is None else dict(weights),
        feedback_ids=tuple(sorted(e.feedback_id for e in items)),
    )


def impact(assessment: ImpactAssessment, rules: ScoringRules, evidence_ids: Collection[str]) -> ImpactFactor:
    """The LLM's level mapped to its number; citations must point at scored evidence."""
    cited = sorted(set(assessment.cited_feedback_ids))
    return ImpactFactor(
        level=assessment.level,
        value=rules.impact_value(assessment.level),
        cited_feedback_ids=tuple(i for i in cited if i in evidence_ids),
        ignored_citations=tuple(i for i in cited if i not in evidence_ids),
    )


def sentiment_agreement(sentiments: Sequence[float], neutral_band: float) -> float:
    """Share of items on the majority side: max(#{s ≤ +band}, #{s ≥ -band}) / n; 0 when empty."""
    if not sentiments:
        return 0.0
    not_positive = sum(1 for s in sentiments if s <= neutral_band)
    not_negative = sum(1 for s in sentiments if s >= -neutral_band)
    return max(not_positive, not_negative) / len(sentiments)


def sentiment_class(sentiment: float, neutral_band: float) -> SentimentClass:
    """The side of one sentiment, with the band `sentiment_agreement` uses: |s| <= band is neutral."""
    if sentiment < -neutral_band:
        return "negative"
    if sentiment > neutral_band:
        return "positive"
    return "neutral"


def single_account_pressure(evidence: Iterable[Evidence]) -> bool:
    """One account behind the whole request, or only internal authors (sales) carrying it."""
    items = tuple(evidence)
    if not items:
        return False
    return len({e.account_id for e in items}) == 1 or all(e.internal_author for e in items)


def confidence(evidence: Iterable[Evidence], rules: ScoringRules, *, pressure: bool) -> ConfidenceFactor:
    """Volume x channel diversity x agreement, as criteria met (3 → high, 2 → medium, else low)."""
    items = tuple(evidence)
    r = rules.confidence
    channels = tuple(sorted({e.channel for e in items}))
    agreement = sentiment_agreement([e.sentiment for e in items], r.neutral_band)
    volume_ok = len(items) >= r.min_items
    channels_ok = len(channels) >= r.min_channels
    agreement_ok = agreement >= r.min_agreement - EPS
    met = sum((volume_ok, channels_ok, agreement_ok))
    level: ConfidenceLevel = "high" if met == 3 else "medium" if met == 2 else "low"
    if pressure:
        level = "low"
    return ConfidenceFactor(
        value=r.values[level],
        level=level,
        items=len(items),
        channels=channels,
        agreement=agreement,
        volume_ok=volume_ok,
        channels_ok=channels_ok,
        agreement_ok=agreement_ok,
        pressure_cap=pressure,
    )


def effort(estimate: EffortEstimate, rules: ScoringRules) -> EffortFactor:
    """Story points when the story is estimated, else the T-shirt size mapped to points."""
    if estimate.points is not None:
        return EffortFactor(points=estimate.points, source="points", tshirt=None)
    assert estimate.tshirt is not None  # guaranteed by EffortEstimate
    return EffortFactor(
        points=rules.effort_tshirt_points[estimate.tshirt], source="tshirt", tshirt=estimate.tshirt
    )


def value(reach_value: float, impact_value: float, confidence_value: float) -> float:
    return reach_value * impact_value * confidence_value


def rice(reach_value: float, impact_value: float, confidence_value: float, effort_points: float) -> float:
    if effort_points <= 0:
        raise ValueError(f"effort must be > 0 story points, got {effort_points}")
    return value(reach_value, impact_value, confidence_value) / effort_points


def score_feature(
    candidate: Candidate, rules: ScoringRules, segment_weights: Mapping[Segment, float] | None = None
) -> FeatureScore:
    """Every factor of one feature, with the evidence it was computed from."""
    if candidate.kind == "bug":
        raise ValueError(f"{candidate.id}: a bug goes to severity triage, never into RICE")
    if candidate.impact is None:
        raise ValueError(f"{candidate.id}: no Impact assessment")
    if candidate.effort is None:
        raise ValueError(f"{candidate.id}: no effort estimate")
    eligible, excluded = partition_evidence(candidate.evidence)
    pressure = single_account_pressure(eligible)
    r = reach(eligible, segment_weights)
    i = impact(candidate.impact, rules, set(r.feedback_ids))
    c = confidence(eligible, rules, pressure=pressure)
    e = effort(candidate.effort, rules)
    raised: dict[Flag, bool] = {
        "single_account_pressure": pressure,
        "suspicious_evidence_excluded": any(x.reason == "suspicious_instruction" for x in excluded),
        "weak_signal": c.level == "low",
        "no_evidence": not eligible,
    }
    return FeatureScore(
        candidate_id=candidate.id,
        reach=r,
        impact=i,
        confidence=c,
        effort=e,
        value=value(r.value, i.value, c.value),
        rice=rice(r.value, i.value, c.value, e.points),
        flags=tuple(f for f in FLAG_ORDER if raised[f]),
        feedback_ids=r.feedback_ids,
        excluded=tuple(sorted(excluded, key=lambda x: x.feedback_id)),
    )


# ── Set-level: rank, quadrant, MoSCoW ───────────────────────────────────────────────────────────────


def rank(scores: Iterable[FeatureScore]) -> tuple[FeatureScore, ...]:
    """RICE descending, then lower effort, then id: the same order whatever the input order."""
    return tuple(sorted(scores, key=lambda s: (-round(s.rice, RANK_DIGITS), s.effort.points, s.candidate_id)))


def medians(scores: Iterable[FeatureScore]) -> Medians | None:
    """The quadrant lines: the medians of Value and Effort over the scored set; None when it is empty."""
    items = tuple(scores)
    if not items:
        return None
    return Medians(value=median(s.value for s in items), effort=median(s.effort.points for s in items))


def quadrants(scores: Iterable[FeatureScore]) -> dict[str, Quadrant]:
    """Value/effort quadrant of each item against the medians of the set (≥ median = high)."""
    items = tuple(scores)
    lines = medians(items)
    if lines is None:
        return {}
    return {
        s.candidate_id: _QUADRANTS[(s.value >= lines.value - EPS, s.effort.points >= lines.effort - EPS)]
        for s in items
    }


def _budget(capacity: float, rules: MoscowRules) -> dict[MoSCoW, float]:
    """The cumulative ceilings: Must, Must + Should, Must + Should + Could, as shares of the capacity."""
    return {"must": capacity * rules.must, "should": capacity * rules.should, "could": capacity * rules.could}


def moscow_budget(
    decisions: Iterable[MoscowDecision], capacity: float, rules: MoscowRules
) -> tuple[MoscowBudget, ...]:
    """What each committed category holds against its cumulative ceiling, Must first (the MoSCoW tab's bars).
    The ceiling is cumulative, as the capacity rule applies it: Should's is Must + Should's."""
    limits = _budget(capacity, rules)
    points: dict[MoSCoW, float] = dict.fromkeys(COMMITTED, 0.0)
    for d in decisions:
        if d.category != "wont":
            points[d.category] += d.effort
    out: list[MoscowBudget] = []
    cumulative = 0.0
    for category in COMMITTED:
        cumulative += points[category]
        out.append(
            MoscowBudget(
                category=category,
                points=points[category],
                committed_cumulative=cumulative,
                limit=limits[category],
            )
        )
    return tuple(out)


def _fits(
    spent: Mapping[MoSCoW, float], budget: Mapping[MoSCoW, float], category: MoSCoW, points: float
) -> bool:
    """Adding `points` to `category` raises every cumulative total from that category down to Could."""
    start = COMMITTED.index(category)
    return all(
        sum(spent[c] for c in COMMITTED[: k + 1]) + points <= budget[COMMITTED[k]] + EPS
        for k in range(start, len(COMMITTED))
    )


def _moscow_reason(proposed: MoSCoW, category: MoSCoW) -> MoscowReason:
    if proposed == "wont":
        return "proposed_wont"
    if category == proposed:
        return "within_budget"
    if category == "wont":
        return "over_capacity"
    return "demoted_over_budget"


def moscow(
    ranked: Sequence[FeatureScore],
    capacity: float,
    rules: MoscowRules,
    proposals: Mapping[str, MoSCoW] | None = None,
) -> tuple[MoscowDecision, ...]:
    """D9 capacity rule, Musts first (ADR-035). Items are placed by ceiling (proposed Musts, then Shoulds,
    then Coulds), in rank order (`rank()`) within a ceiling; each gets the highest category from its ceiling
    down that still fits. Proposals are ceilings, never promotions. Decisions come back in rank order."""
    if capacity < 0:
        raise ValueError(f"capacity must be >= 0 story points, got {capacity}")
    budget = _budget(capacity, rules)
    spent: dict[MoSCoW, float] = {"must": 0.0, "should": 0.0, "could": 0.0}
    ceiling = {s.candidate_id: (proposals or {}).get(s.candidate_id, "must") for s in ranked}
    placed: dict[str, tuple[MoSCoW, float]] = {}  # candidate id → (category, committed after placing it)
    candidates = [s for s in ranked if ceiling[s.candidate_id] != "wont"]
    for s in sorted(candidates, key=lambda s: COMMITTED.index(ceiling[s.candidate_id])):  # stable: rank kept
        for category in COMMITTED[COMMITTED.index(ceiling[s.candidate_id]) :]:
            if _fits(spent, budget, category, s.effort.points):
                spent[category] += s.effort.points
                placed[s.candidate_id] = (category, sum(spent.values()))
                break
    total = sum(spent.values())
    decisions: list[MoscowDecision] = []
    for s in ranked:
        category, committed = placed.get(s.candidate_id, ("wont", total))
        decisions.append(
            MoscowDecision(
                candidate_id=s.candidate_id,
                proposed=ceiling[s.candidate_id],
                category=category,
                reason=_moscow_reason(ceiling[s.candidate_id], category),
                effort=s.effort.points,
                committed_after=committed,
            )
        )
    return tuple(decisions)


def prioritize(
    candidates: Iterable[Candidate],
    rules: ScoringRules,
    capacity: float,
    segment_weights: Mapping[Segment, float] | None = None,
    proposals: Mapping[str, MoSCoW] | None = None,
) -> Prioritization:
    """The whole pass: bugs set aside for triage; features scored, ranked, given a quadrant and a MoSCoW."""
    scored: list[FeatureScore] = []
    excluded: list[ExcludedCandidate] = []
    seen: set[str] = set()
    for c in candidates:
        if c.id in seen:
            raise ValueError(f"duplicate candidate id {c.id}")
        seen.add(c.id)
        if c.kind == "bug":
            excluded.append(ExcludedCandidate(candidate_id=c.id, reason="bug_triage"))
        else:
            scored.append(score_feature(c, rules, segment_weights))
    ranked = rank(scored)
    quadrant_of = quadrants(ranked)
    decisions = moscow(ranked, capacity, rules.moscow, proposals)
    return Prioritization(
        capacity=capacity,
        items=tuple(
            RankedItem(rank=n, score=s, quadrant=quadrant_of[s.candidate_id], moscow=d)
            for n, (s, d) in enumerate(zip(ranked, decisions, strict=True), start=1)
        ),
        excluded=tuple(sorted(excluded, key=lambda x: x.candidate_id)),
    )
