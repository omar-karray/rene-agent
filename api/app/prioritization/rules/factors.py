"""What v2 changes in a request's factors (owner decisions 4 and 17), and the per-request score. Pure.

- **Confidence** counts **accounts** instead of messages (one account writing six times is one voice, as
  triage counts), and adds the grounding: a need the documentation confirms (`known_limit`: a documented gap;
  `defect`: a documented capability that fails), its verdict citing at least one wiki section, is stronger
  evidence than a `new` one. A `defect` decided by code below the grounding floor cites nothing: the wiki
  never spoke of it, so it confirms nothing (owner, T9.8). Four criteria, each shown as a boolean:
  - volume: distinct accounts ≥ `min_accounts`;
  - diversity: distinct channels ≥ `min_channels`;
  - agreement: the share of messages on the majority side ≥ `min_agreement` (one sentiment per feedback, even
    when it carries two needs of the request; the band as in v1);
  - grounding: at least one scored need the documentation confirms.

  `high_criteria` met or more → high, `medium_criteria` or more → medium, fewer → low; single-account
  pressure still caps it at low. The thresholds are `strategy.yaml`'s (`scoring.confidence`), and they change
  values the owner approved in ADR-031 (decision 4).
- **Effort** has three sources: the PO's override; else the **sum** of the request's approved or pushed
  stories' points (decision 17: a split request is the sum of its stories); else René's T-shirt size. v1's
  order (an override wins, then a story, then the T-shirt) is kept; only « a story » becomes « the sum ».
- `score_request` composes them with `scoring`'s unchanged parts (Reach, Impact, value, RICE, flags). A
  feedback whose two needs sit in one request is one message: Reach and the evidence ids count it once.

`PriorityRules` is `strategy.yaml`'s `scoring:` section as prioritization reads it: v1's `ScoringRules` (the
v1 graph keeps reading them, `min_items` included, until the cutover) plus the account thresholds and the
weak-signal cap (`capacity.CeilingCap`). A request's id is its candidate id (`str(request_id)`): v2 drops
v1's `fr-` prefix.
"""

from collections.abc import Iterable, Mapping, Sequence
from typing import Literal, Self, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.vocabulary import Resolution, Segment
from app.prioritization.rules import scoring
from app.prioritization.rules.capacity import CeilingCap
from app.prioritization.rules.scoring import (
    EPS,
    FLAG_ORDER,
    ConfidenceFactor,
    ConfidenceLevel,
    ConfidenceRules,
    EffortFactor,
    Evidence,
    FeatureScore,
    Flag,
    ImpactAssessment,
    ScoringRules,
    TShirt,
)

EffortSource = Literal["po", "stories", "rene"]

CONFIDENCE_CRITERIA = 4  # volume (accounts), channels, agreement, grounding
# The verdicts that confirm a need, when they cite a section (`confirms`).
CONFIRMING: frozenset[Resolution] = frozenset({"known_limit", "defect"})


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ── Rules (strategy.yaml → `scoring:`) ──────────────────────────────────────────────────────────────


class AccountConfidenceRules(ConfidenceRules):
    """`scoring.confidence` with v2's keys: volume in accounts, and how many of the four criteria make a
    level."""

    min_accounts: int = Field(ge=1)
    high_criteria: int = Field(ge=1, le=CONFIDENCE_CRITERIA)
    medium_criteria: int = Field(ge=1, le=CONFIDENCE_CRITERIA)

    @model_validator(mode="after")
    def _levels(self) -> Self:
        if not self.medium_criteria < self.high_criteria:
            raise ValueError("confidence levels need medium_criteria < high_criteria")
        return self


class PriorityRules(ScoringRules):
    """`strategy.yaml`'s `scoring:` section as prioritization reads it (see the module docstring)."""

    confidence: AccountConfidenceRules
    ceiling_cap: CeilingCap


# ── Inputs and factors ──────────────────────────────────────────────────────────────────────────────


class NeedEvidence(Evidence):
    """One scored evidence item in v2: a need of the request, in its feedback (`feedback_id`), with what
    grounding found of it. `Evidence`'s fields stay the scoring's (account, segment, channel, kind, sentiment,
    flags)."""

    need_id: int
    resolution: Resolution | None = None  # None: not grounded yet
    documented: bool = False  # its grounding verdict cites at least one wiki section


def confirms(e: NeedEvidence) -> bool:
    """The documentation confirms the need: a confirming verdict that cites a section."""
    return e.resolution in CONFIRMING and e.documented


class RequestConfidence(ConfidenceFactor):
    """v1's Confidence factor and its criteria, with the two v2 adds: the accounts counted (`volume_ok`
    reads them) and the grounding. `items` counts messages (distinct feedback), shown only."""

    accounts: int
    grounded_need_ids: tuple[int, ...]  # the scored needs the documentation confirms, sorted
    grounding_ok: bool


class RequestEffort(_Frozen):
    """A request's Effort and where it came from (shown in the « Pourquoi » panel)."""

    points: float = Field(gt=0)
    source: EffortSource
    tshirt: TShirt | None = None  # René's size, when he gave one (shown even when another source wins)
    story_ids: tuple[int, ...] = ()  # the approved or pushed stories summed, when the source is `stories`


class RequestScore(FeatureScore):
    """A feature request's score: v1's `FeatureScore` with the v2 Confidence and the Effort's source."""

    confidence: RequestConfidence
    effort_basis: RequestEffort


def _one_per_feedback(evidence: Iterable[NeedEvidence]) -> tuple[NeedEvidence, ...]:
    """One item per feedback (the first need of each), in input order: a message counts once."""
    seen: dict[str, NeedEvidence] = {}
    for e in evidence:
        seen.setdefault(e.feedback_id, e)
    return tuple(seen.values())


def confidence(
    evidence: Sequence[NeedEvidence], rules: PriorityRules, *, pressure: bool
) -> RequestConfidence:
    """Confidence from distinct accounts (not messages), channels, sentiment agreement and the grounding
    (decision 4); single-account pressure still caps it at low. Pure; the thresholds are `rules`'."""
    r = rules.confidence
    messages = _one_per_feedback(evidence)
    accounts = {e.account_id for e in evidence}
    channels = tuple(sorted({e.channel for e in evidence}))
    agreement = scoring.sentiment_agreement([e.sentiment for e in messages], r.neutral_band)
    grounded = tuple(sorted({e.need_id for e in evidence if confirms(e)}))
    volume_ok = len(accounts) >= r.min_accounts
    channels_ok = len(channels) >= r.min_channels
    agreement_ok = agreement >= r.min_agreement - EPS
    grounding_ok = bool(grounded)
    met = sum((volume_ok, channels_ok, agreement_ok, grounding_ok))
    level: ConfidenceLevel = (
        "high" if met >= r.high_criteria else "medium" if met >= r.medium_criteria else "low"
    )
    if pressure:
        level = "low"
    return RequestConfidence(
        value=r.values[level],
        level=level,
        items=len(messages),
        channels=channels,
        agreement=agreement,
        volume_ok=volume_ok,
        channels_ok=channels_ok,
        agreement_ok=agreement_ok,
        pressure_cap=pressure,
        accounts=len(accounts),
        grounded_need_ids=grounded,
        grounding_ok=grounding_ok,
    )


def request_effort(
    *,
    po_points: float | None,
    story_points: Mapping[int, int],
    tshirt: TShirt | None,
    rules: ScoringRules,
) -> RequestEffort:
    """The Effort of one request: the PO's override; else the sum of `story_points` (story id → points of the
    approved or pushed stories); else René's T-shirt size in points (`rules.effort_tshirt_points`).
    `ValueError` when no source gives one (a request not judged yet has no Effort)."""
    if po_points is not None:
        return RequestEffort(points=po_points, source="po", tshirt=tshirt)
    if story_points:
        return RequestEffort(
            points=sum(story_points.values()),
            source="stories",
            tshirt=tshirt,
            story_ids=tuple(sorted(story_points)),
        )
    if tshirt is not None:
        return RequestEffort(points=rules.effort_tshirt_points[tshirt], source="rene", tshirt=tshirt)
    raise ValueError("no Effort: no override, no approved story and no T-shirt size")


def score_request(
    request_id: int,
    evidence: Sequence[NeedEvidence],
    impact: ImpactAssessment,
    effort: RequestEffort,
    rules: PriorityRules,
    weights: Mapping[Segment, float] | None = None,
) -> RequestScore:
    """One feature request scored: Reach (distinct accounts, lens-weighted), Impact, the v2 Confidence, the
    Effort given, value and RICE, the flags; flagged evidence never counts (hard rule 11). Candidate id
    `str(request_id)`."""
    kept, set_aside = scoring.partition_evidence(evidence)
    eligible = cast(tuple[NeedEvidence, ...], kept)  # the partition returns the items it was given
    excluded = {x.feedback_id: x for x in set_aside}  # a feedback is set aside once, whatever its needs
    pressure = scoring.single_account_pressure(eligible)
    r = scoring.reach(_one_per_feedback(eligible), weights)
    i = scoring.impact(impact, rules, set(r.feedback_ids))
    c = confidence(eligible, rules, pressure=pressure)
    sized = effort.source == "rene"
    e = EffortFactor(
        points=effort.points, source="tshirt" if sized else "points", tshirt=effort.tshirt if sized else None
    )
    raised: dict[Flag, bool] = {
        "single_account_pressure": pressure,
        "suspicious_evidence_excluded": any(x.reason == "suspicious_instruction" for x in excluded.values()),
        "weak_signal": c.level == "low",
        "no_evidence": not eligible,
    }
    return RequestScore(
        candidate_id=str(request_id),
        reach=r,
        impact=i,
        confidence=c,
        effort=e,
        value=scoring.value(r.value, i.value, c.value),
        rice=scoring.rice(r.value, i.value, c.value, e.points),
        flags=tuple(f for f in FLAG_ORDER if raised[f]),
        feedback_ids=r.feedback_ids,
        excluded=tuple(sorted(excluded.values(), key=lambda x: x.feedback_id)),
        effort_basis=effort,
    )
