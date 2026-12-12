"""The plan René reads in the tool tests (René v2.3): V3's `PlanView` and `PreviewView`, built on the fixture
world of `tests/assistant/tools/test_readers.py` (REQ-11 and REQ-12 ranked, REQ-14 and REQ-16 in the bug lane,
REQ-15 not ranked). Offline, no database: the shapes are V3's contract (`app/prioritization/views.py`), the
figures the fixture's own."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from app.prioritization.judging.explain import WhyLines
from app.prioritization.views import (
    BugItem,
    CapacityView,
    FeatureItem,
    HorizonView,
    MoveView,
    NotRanked,
    PlanView,
    PreviewRequest,
    PreviewView,
    RunRef,
)

LENSES = (None, "croissance_enterprise", "retention_smb")
HORIZON = HorizonView(
    sprints=3,
    default_sprints=3,
    sprint_points=40,
    total_points=120,
    reserve_share=0.2,
    reserve_points=24,
    feature_points=96,
    next_sprint_points=32,
)
WHY = WhyLines(
    placement=("Derrière 1 autre Must au RICE plus haut",),
    carries=("7 comptes la demandent, dont 3 Enterprise",),
    holds_back=("effort de 3,3 points",),
    would_move=("un effort plus petit la ferait monter",),
)


def feature(
    position: int,
    request_id: int,
    title: str,
    rice: float,
    cited: Sequence[str],
    *,
    rice_rank: int | None = None,
    moscow: str = "must",
    next_sprint: bool = True,
    **more: Any,
) -> FeatureItem:
    """One feature of the plan: the fixture's REQ-11 shape, its place and scores given."""
    return FeatureItem.model_validate(
        {
            "position": position,
            "rice_rank": rice_rank or position,
            "request_id": request_id,
            "key": f"REQ-{request_id}",
            "title": title,
            "theme_id": 1 if request_id == 11 else None,
            "matched_ref": None,
            "reach": {
                "value": 7.0,
                "accounts": 7,
                "by_segment": {"enterprise": 3, "mid": 4},
                "weighted": False,
            },
            "impact": {
                "level": "high",
                "value": 2.0,
                "justification": "Bloque <script> le partage du planning chez 7 comptes.",
                "okr": None,
                "cited_need_ids": [],
                "cited_feedback_ids": list(cited),
            },
            "confidence": {
                "value": 0.8,
                "level": "high",
                "accounts": 7,
                "channels": ["email", "inapp"],
                "volume_ok": True,
                "channels_ok": True,
                "agreement_ok": True,
                "grounding_ok": True,
                "pressure_cap": False,
            },
            "effort": {"points": 3.333, "source": "rene", "tshirt": "M", "story_ids": []},
            "value": 14.0,
            "rice": rice,
            "quadrant": "quick_win",
            "moscow": {
                "proposed": moscow,
                "model_proposed": moscow,
                "capped": False,
                "category": moscow,
                "reason": "within_budget",
            },
            "next_sprint": next_sprint,
            "flags": [],
            "relayed_by_staff": [],
            "suspicious_excluded": ["208"],
            "why": WHY.model_dump(),
            "rationale": {
                "text": "En tête : 7 comptes, impact élevé.",
                "cited_need_ids": [],
                "cited_feedback_ids": ["102"],
                "stale": False,
            },
            "judged_on_current_needs": True,
            **more,
        }
    )


def bug(position: int, request_id: int, title: str, severity: str) -> BugItem:
    """One bug of the bug lane, in the horizon's reserve."""
    return BugItem(
        position=position,
        request_id=request_id,
        key=f"REQ-{request_id}",
        title=title,
        severity=severity,  # type: ignore[arg-type]
        code_severity=severity,  # type: ignore[arg-type]
        now=severity == "S1",
        blocking=True,
        large=severity == "S1",
        account_count=6 if severity == "S1" else 3,
        accounts={"smb": 4, "mid": 2} if severity == "S1" else {"mid": 3},
        last=None,
    )


def plan_of(
    features: Sequence[FeatureItem],
    *,
    bugs: Sequence[BugItem] = (),
    unscored: Sequence[NotRanked] = (),
    lens: str | None = None,
    cut_line: int | None = None,
    run: bool = True,
) -> PlanView:
    """A plan: the features in order, the cut line after the ones in the next sprint unless given."""
    line = cut_line if cut_line is not None else sum(1 for f in features if f.next_sprint)
    return PlanView(
        run=RunRef(run_id=9, judged_at=datetime(2026, 12, 4, 9, 0, tzinfo=UTC)) if run else None,
        lens=lens,
        horizon=HORIZON,
        capacity=CapacityView(budgets=[], committed=40, free=56, reserve_points=24),
        cut_line=line,
        features=list(features),
        bugs=list(bugs),
        unscored=list(unscored),
        not_judged=0,
        stale_judgments=0,
    )


# The fixture world's plan: REQ-11 then REQ-12 above the cut line, two bugs in their lane, REQ-15 unranked.
PLAN = plan_of(
    [
        feature(1, 11, "Export Gantt PDF", 4.2049, ["101", "208", "102"]),
        feature(2, 12, "SSO SAML", 3.1666, ["102"], moscow="should", next_sprint=False),
    ],
    bugs=[bug(1, 14, "Push Android", "S1"), bug(2, 16, "Webhooks en double", "S2")],
    unscored=[NotRanked(request_id=15, key="REQ-15", title="Thème clair", reason="no_scorable_evidence")],
)
EMPTY_PLAN = plan_of([], run=False)


def plan_for(lens: str | None) -> PlanView:
    """The fixture's plan under a lens; `ValueError` for a lens the canon does not hold (as `plan_view`)."""
    if lens not in LENSES:
        raise ValueError(f"unknown lens {lens!r}")
    return PLAN.model_copy(update={"lens": lens})


def preview_for(request: PreviewRequest) -> PreviewView:
    """A what-if on the fixture's plan: lowering REQ-12's effort lifts it above REQ-11 and over the cut line;
    any other change moves nothing."""
    plan_for(request.lens)
    lifted = any(c.request_id == 12 and c.effort_points is not None for c in request.changes)
    moves = (
        [
            MoveView(
                request_id=12,
                key="REQ-12",
                title="SSO SAML",
                before_position=2,
                after_position=1,
                before_category="should",
                after_category="must",
                crossed="into_next_sprint",
            ),
            MoveView(
                request_id=11,
                key="REQ-11",
                title="Export Gantt PDF",
                before_position=1,
                after_position=2,
                before_category="must",
                after_category="must",
                crossed=None,
            ),
        ]
        if lifted
        else []
    )
    return PreviewView(
        request=request,
        lens=request.lens,
        horizon=HORIZON,
        cut_line_before=1,
        cut_line_after=2 if lifted else 1,
        moves=moves,
    )
