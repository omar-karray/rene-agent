"""The plan: two lanes in one order over the horizon (owner decision 2; review D1, D2, D4, D6, D10). Pure.

- **Features**, in plan order: MoSCoW category (Must → Should → Could → Won't, the category the capacity rule
  placed it in, `scoring.moscow` on the horizon's feature capacity), then RICE order inside a category. The
  RICE rank stays a column. The cut line marks the « prochain sprint » prefix (`sprint_line`).
- **The PO's sprint pins** (ADR-092): « Mettre dans le prochain sprint » (`in`) and « Pas ce sprint » (`out`)
  act on the cut line only. The pinned-in features go above the line first, whatever their category or the
  sprint's points; code then fills the room left in plan order (`capacity.cut_line`), skipping the pinned-out
  ones. The order stays a prefix the line cuts: pinned-in (in plan order), code's fill, then everything else
  in plan order. MoSCoW over the horizon is computed as without pins. Pinned-in points over the sprint's
  points are said (`Plan.pinned_over_capacity`), never dropped.
- **Bugs**, by severity (`triage.sort_key`) inside the reserve; never in RICE (signal #9): a request in both
  lanes is refused. S1 is always « maintenant », whatever the reserve holds.
- **Fingerprint** (D4): the hash of what the model judged (the shown title, the description, the sorted ids of
  the request's open needs). A stored judgment whose fingerprint differs from today's is « antérieure aux
  derniers retours », and the next run judges the request again.
- **Facts** (D6): what a judgment was written against (needs, accounts, Reach, Confidence, RICE, rank,
  category, lens, the feature capacity, prompt versions), stored with it (`score.facts`). Staleness = a fact
  differs now; numbers are compared at `scoring.RANK_DIGITS` decimals, so float noise never makes a text
  stale.
- **Moves** (D10): the preview's diff between two plans (before → after position, category, cut line),
  computed by code, never saved.
- **Movement**: each feature's position against the previous run's, « ↑3 depuis RUN-745 ».
- **Theme roll-up** (decision 8): the theme's distinct accounts and sibling requests, shown beside Reach,
  never used to rank.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field

from app.domain.vocabulary import Severity
from app.prioritization.rules import scoring
from app.prioritization.rules.capacity import MOSCOW_ORDER, Horizon, cut_line
from app.prioritization.rules.factors import RequestScore
from app.prioritization.rules.scoring import (
    EPS,
    RANK_DIGITS,
    Medians,
    MoSCoW,
    MoscowBudget,
    MoscowDecision,
    Quadrant,
    ScoringRules,
)
from app.prioritization.rules.triage import Triage, sort_key

FINGERPRINT_CHARS = 64  # `score.fingerprint`: a sha256 hex digest


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


# ── The next sprint: code's line under the PO's pins ────────────────────────────────────────────────

SprintPin = Literal["in", "out"]  # « Mettre dans le prochain sprint », « Pas ce sprint » (ADR-092)


class SprintLine(_Frozen):
    """The next sprint as code draws it under the PO's pins."""

    order: tuple[int, ...]  # the rows' indices in their final order: the line is a prefix of it
    cut: int  # rows above the line
    pinned_points: float  # the effort of the pinned-in rows


def sprint_line(rows: Sequence[tuple[float, MoSCoW, SprintPin | None]], budget: float) -> SprintLine:
    """The next sprint over `rows` (each `(effort points, category, the PO's pin)`, in plan order) and one
    sprint's feature `budget`. The pinned-in rows go above the line first, in plan order, whatever their
    category or points; code fills the room left (`budget` less their points, none when they take it all)
    with the unpinned rows, in plan order, by `cut_line`'s rule (the first that does not fit, or the first
    Won't, ends it), skipping the pinned-out ones. The order is the pinned-in rows, the fill, then every other
    row in plan order (the pinned-out ones among them). With no pin, it is `cut_line` on the plan order."""
    pinned = [i for i, (_, _, pin) in enumerate(rows) if pin == "in"]
    pinned_points = sum(rows[i][0] for i in pinned)
    free = [i for i, (_, _, pin) in enumerate(rows) if pin is None]
    room = max(budget - pinned_points, 0.0)
    filled = free[: cut_line([(rows[i][0], rows[i][1]) for i in free], room)]
    above = pinned + filled
    taken = set(above)
    return SprintLine(
        order=(*above, *(i for i in range(len(rows)) if i not in taken)),
        cut=len(above),
        pinned_points=pinned_points,
    )


# ── The plan ────────────────────────────────────────────────────────────────────────────────────────


class PlannedFeature(_Frozen):
    request_id: int
    position: int  # 1-based, in plan order
    rice_rank: int  # 1-based, in RICE order (the column)
    score: RequestScore
    quadrant: Quadrant
    moscow: MoscowDecision  # `proposed` is the ceiling after the cap and the PO's override
    ceiling_capped: bool  # the weak-signal cap lowered the model's ceiling (decision 3)
    next_sprint: bool  # above the cut line
    sprint_pin: SprintPin | None = None  # the PO's pin on the next sprint (ADR-092)


class PlannedBug(_Frozen):
    request_id: int
    position: int  # 1-based, in severity order
    severity: Severity
    now: bool  # S1: « à traiter maintenant », outside any budget


class Plan(_Frozen):
    horizon: Horizon
    features: tuple[PlannedFeature, ...]
    bugs: tuple[PlannedBug, ...]
    cut_line: int  # features above the line (0: none fits the next sprint)
    budgets: tuple[MoscowBudget, ...]  # Must, Should, Could against the feature capacity
    medians: Medians | None  # the value/effort chart's lines; None when nothing is ranked
    pinned_points: float = 0.0  # the effort of the features the PO pinned in the next sprint

    @property
    def pinned_over_capacity(self) -> bool:
        """The pinned-in features take more than one sprint's feature points: all stay above the line, and
        the plan says so (« 41 points épinglés pour 32 de capacité »)."""
        return self.pinned_points > self.horizon.next_sprint_points + EPS


def build_plan(
    scores: Sequence[RequestScore],
    ceilings: Mapping[str, MoSCoW],
    capped: Mapping[str, bool],
    bugs: Mapping[int, Triage],
    horizon: Horizon,
    rules: ScoringRules,
    *,
    pins: Mapping[str, SprintPin],
) -> Plan:
    """The two lanes as one plan: features ranked (RICE), placed by the capacity rule on the horizon's
    feature capacity under their `ceilings` (candidate id → ceiling, after the cap and the PO's override;
    none: Must), ordered by category then RICE, the cut line drawn under the PO's `pins` (candidate id → her
    pin; a pin on a candidate not ranked is ignored) by `sprint_line`; bugs by severity. Pure,
    order-independent. `ValueError` on a candidate id given twice, or a request in both lanes."""
    by_id: dict[str, RequestScore] = {}
    for s in scores:
        if s.candidate_id in by_id:
            raise ValueError(f"duplicate candidate id {s.candidate_id}")
        by_id[s.candidate_id] = s
    both = sorted(int(c) for c in by_id if int(c) in bugs)
    if both:
        raise ValueError(f"request {both[0]} is a bug: it goes to triage, never into RICE")
    ranked = scoring.rank(by_id.values())
    decisions = scoring.moscow(ranked, horizon.feature_points, rules.moscow, ceilings)
    quadrant_of = scoring.quadrants(ranked)
    rows = sorted(
        enumerate(decisions, start=1), key=lambda row: (MOSCOW_ORDER.index(row[1].category), row[0])
    )  # plan order: category, then RICE rank
    line = sprint_line(
        [(d.effort, d.category, pins.get(d.candidate_id)) for _, d in rows], horizon.next_sprint_points
    )
    features = tuple(
        PlannedFeature(
            request_id=int(d.candidate_id),
            position=position,
            rice_rank=rice_rank,
            score=by_id[d.candidate_id],
            quadrant=quadrant_of[d.candidate_id],
            moscow=d,
            ceiling_capped=capped.get(d.candidate_id, False),
            next_sprint=position <= line.cut,
            sprint_pin=pins.get(d.candidate_id),
        )
        for position, (rice_rank, d) in enumerate((rows[i] for i in line.order), start=1)
    )
    lane = sorted(bugs.items(), key=lambda bug: sort_key(*bug))
    return Plan(
        horizon=horizon,
        features=features,
        bugs=tuple(
            PlannedBug(request_id=request_id, position=n, severity=t.severity, now=t.severity == "S1")
            for n, (request_id, t) in enumerate(lane, start=1)
        ),
        cut_line=line.cut,
        budgets=scoring.moscow_budget(decisions, horizon.feature_points, rules.moscow),
        medians=scoring.medians(ranked),
        pinned_points=line.pinned_points,
    )


# ── Fingerprint, facts, staleness ───────────────────────────────────────────────────────────────────


class Facts(_Frozen):
    """What a judgment was written against, at run time (`score.facts`)."""

    need_ids: tuple[int, ...]  # the request's open needs, sorted
    account_ids: tuple[str, ...]  # the accounts scored, sorted
    reach: float
    confidence: float
    rice: float
    rice_rank: int
    position: int
    category: MoSCoW
    lens: str | None
    horizon_points: float  # the feature capacity MoSCoW filled
    prompt_versions: dict[str, str] = Field(default_factory=dict)  # prompt name → its ref


StaleFact = Literal[
    "need_ids", "account_ids", "reach", "confidence", "rice", "rice_rank", "position", "category", "lens",
    "horizon_points",
]  # fmt: skip
STALE_FACTS: tuple[StaleFact, ...] = get_args(StaleFact)


def fingerprint(title: str, description: str, need_ids: Sequence[int]) -> str:
    """The hash of what the model judged: the shown title, the description and the sorted open need ids.
    The same request with the same needs always gives the same 64 hex characters."""
    judged = {"title": title, "description": description, "need_ids": sorted(set(need_ids))}
    canonical = json.dumps(judged, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def facts_of(
    item: PlannedFeature,
    need_ids: Sequence[int],
    lens: str | None,
    horizon: Horizon,
    prompt_versions: Mapping[str, str],
) -> Facts:
    """The facts of one planned feature, as a run stores them with its judgment."""
    score = item.score
    return Facts(
        need_ids=tuple(sorted(set(need_ids))),
        account_ids=score.reach.accounts,
        reach=score.reach.value,
        confidence=score.confidence.value,
        rice=score.rice,
        rice_rank=item.rice_rank,
        position=item.position,
        category=item.moscow.category,
        lens=lens,
        horizon_points=horizon.feature_points,
        prompt_versions=dict(prompt_versions),
    )


def _differs(written: object, now: object) -> bool:
    if isinstance(written, float) and isinstance(now, float):
        return round(written, RANK_DIGITS) != round(now, RANK_DIGITS)
    return written != now


def stale_facts(written: Facts, now: Facts) -> tuple[StaleFact, ...]:
    """The facts that differ between when the rationale was written and now, in `StaleFact` order; empty:
    the rationale still describes the plan. Prompt versions are not compared (a new prompt does not make a
    text false)."""
    return tuple(name for name in STALE_FACTS if _differs(getattr(written, name), getattr(now, name)))


# ── What-if and movement ────────────────────────────────────────────────────────────────────────────

CutLineCrossing = Literal["into_next_sprint", "out_of_next_sprint"]


class Move(_Frozen):
    """One feature whose place changes between two plans (the preview's diff)."""

    request_id: int
    before_position: int | None  # None: not ranked before
    after_position: int | None  # None: not ranked after
    before_category: MoSCoW | None
    after_category: MoSCoW | None
    crossed: CutLineCrossing | None = None


def _crossing(before: bool, after: bool) -> CutLineCrossing | None:
    """Which way a feature crossed the cut line; a feature absent from a plan is below it."""
    if before == after:
        return None
    return "into_next_sprint" if after else "out_of_next_sprint"


def moves(before: Plan, after: Plan) -> tuple[Move, ...]:
    """The features whose position, category or side of the cut line changes, in the after plan's order
    (then the ones that left it, in the before plan's order). Pure: the preview of an override, a lens or a
    horizon."""
    was = {f.request_id: f for f in before.features}
    now = {f.request_id for f in after.features}
    found: list[Move] = []
    for f in after.features:
        old = was.get(f.request_id)
        crossed = _crossing(old is not None and old.next_sprint, f.next_sprint)
        if old is None or (old.position, old.moscow.category) != (f.position, f.moscow.category) or crossed:
            found.append(
                Move(
                    request_id=f.request_id,
                    before_position=None if old is None else old.position,
                    after_position=f.position,
                    before_category=None if old is None else old.moscow.category,
                    after_category=f.moscow.category,
                    crossed=crossed,
                )
            )
    for f in before.features:
        if f.request_id not in now:
            found.append(
                Move(
                    request_id=f.request_id,
                    before_position=f.position,
                    after_position=None,
                    before_category=f.moscow.category,
                    after_category=None,
                    crossed=_crossing(f.next_sprint, False),
                )
            )
    return tuple(found)


def movement(previous: Mapping[int, int], plan: Plan) -> dict[int, int | None]:
    """Per feature of `plan`, how many positions it moved since the previous run (`previous`: request id →
    its position then); positive = up, None = new in the plan."""
    return {
        f.request_id: previous[f.request_id] - f.position if f.request_id in previous else None
        for f in plan.features
    }


class ThemeRollup(_Frozen):
    theme_id: int
    accounts: int  # distinct accounts across the theme's requests
    request_ids: tuple[int, ...]  # the theme's other requests, by id


def theme_rollups(
    theme_of: Mapping[int, int | None], accounts_of: Mapping[int, Sequence[str]]
) -> dict[int, ThemeRollup]:
    """Per request with a theme, its theme's distinct accounts and sibling requests (decision 8: shown only,
    never used to rank). `theme_of`: request → theme; `accounts_of`: request → its scored accounts (a request
    missing from it adds none)."""
    members: dict[int, list[int]] = {}
    for request_id, theme_id in sorted(theme_of.items()):
        if theme_id is not None:
            members.setdefault(theme_id, []).append(request_id)
    rollups: dict[int, ThemeRollup] = {}
    for theme_id, request_ids in members.items():
        accounts = {a for r in request_ids for a in accounts_of.get(r, ())}
        for request_id in request_ids:
            rollups[request_id] = ThemeRollup(
                theme_id=theme_id,
                accounts=len(accounts),
                request_ids=tuple(r for r in request_ids if r != request_id),
            )
    return dict(sorted(rollups.items()))
