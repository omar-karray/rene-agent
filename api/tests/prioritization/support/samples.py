"""Samples for the tests of prioritize v2's pure rules (`app/prioritization/rules/`): the rules as
`strategy.yaml` writes them, written out here so a tuned threshold in the canon never breaks a worked example,
and builders for needs, scores and plans. Offline (hard rule 7)."""

from collections.abc import Mapping, Sequence
from typing import Any

from app.prioritization.rules.capacity import CeilingCap, Horizon
from app.prioritization.rules.factors import (
    AccountConfidenceRules,
    NeedEvidence,
    PriorityRules,
    RequestScore,
    request_effort,
    score_request,
)
from app.prioritization.rules.plan import Plan, SprintPin, build_plan
from app.prioritization.rules.scoring import (
    ImpactAssessment,
    ImpactLevel,
    ImpactStep,
    MoSCoW,
    MoscowRules,
    TShirt,
)
from app.prioritization.rules.triage import Triage

RULES = PriorityRules(
    impact_scale=(
        ImpactStep(level="minimal", value=0.25, label="Minimal", rubric="r"),
        ImpactStep(level="low", value=0.5, label="Faible", rubric="r"),
        ImpactStep(level="medium", value=1, label="Moyen", rubric="r"),
        ImpactStep(level="high", value=2, label="Fort", rubric="r"),
        ImpactStep(level="massive", value=3, label="Massif", rubric="r"),
    ),
    confidence=AccountConfidenceRules(
        min_items=5,
        min_accounts=3,
        min_channels=2,
        min_agreement=0.7,
        neutral_band=0.2,
        high_criteria=3,
        medium_criteria=2,
        values={"low": 0.5, "medium": 0.8, "high": 1.0},
    ),
    effort_tshirt_points={"XS": 1, "S": 2, "M": 5, "L": 8, "XL": 13},
    moscow=MoscowRules(must=0.6, should=0.8, could=1.0),
    ceiling_cap=CeilingCap(flags=("single_account_pressure", "weak_signal"), cap="could"),
)

HORIZON = Horizon(sprints=3, sprint_points=40, bug_reserve=0.2)  # 120 points, 24 reserved, 96 for features


def need(
    need_id: int,
    account: str = "ACC-01",
    *,
    feedback: str | None = None,
    segment: str = "smb",
    channel: str = "email",
    kind: str = "feature_request",
    sentiment: float = -0.3,
    resolution: str | None = "new",
    internal: bool = False,
    suspicious: bool = False,
    cited: bool = False,
) -> NeedEvidence:
    """One need of a request; its feedback is `FB-<need id>` unless given (two needs of one message);
    `cited`: its grounding verdict cites at least one wiki section."""
    data: dict[str, Any] = {
        "need_id": need_id,
        "feedback_id": feedback or f"FB-{need_id}",
        "account_id": account,
        "segment": segment,
        "channel": channel,
        "kind": kind,
        "sentiment": sentiment,
        "resolution": resolution,
        "internal_author": internal,
        "suspicious_instruction": suspicious,
        "documented": cited,
    }
    return NeedEvidence.model_validate(data)


def broad(
    first_need: int, accounts: int, *, channels: Sequence[str] = ("email", "intake")
) -> list[NeedEvidence]:
    """One need per account, `ACC-<n>`, channels in turn: a request many customers carry."""
    return [
        need(first_need + n, f"ACC-{first_need + n:02d}", channel=channels[n % len(channels)])
        for n in range(accounts)
    ]


def scored(
    request_id: int,
    *,
    accounts: int = 3,
    level: ImpactLevel = "medium",
    points: float | None = None,
    tshirt: TShirt = "M",
    evidence: Sequence[NeedEvidence] | None = None,
) -> RequestScore:
    """A feature request scored with `RULES`: `accounts` distinct accounts on two channels unless `evidence`
    is given, an Impact level, and the PO's `points` or René's `tshirt`."""
    items = list(evidence) if evidence is not None else broad(request_id * 100, accounts)
    effort = request_effort(po_points=points, story_points={}, tshirt=tshirt, rules=RULES)
    return score_request(request_id, items, ImpactAssessment(level=level), effort, RULES)


def plan_of(
    scores: Sequence[RequestScore],
    ceilings: Mapping[str, MoSCoW] | None = None,
    *,
    capped: Mapping[str, bool] | None = None,
    bugs: Mapping[int, Triage] | None = None,
    horizon: Horizon = HORIZON,
    pins: Mapping[str, SprintPin] | None = None,
) -> Plan:
    return build_plan(scores, ceilings or {}, capped or {}, bugs or {}, horizon, RULES, pins=pins or {})
