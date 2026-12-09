"""The capacity a plan fills (owner decisions 1 and 3; review D1, D7): the horizon, the bug reserve, the
weak-signal ceiling cap and the next-sprint cut line. Pure.

- **Horizon.** The plan covers `horizon_sprints` sprints of `sprint_capacity_points` (`strategy.yaml`
  `delivery`; 3 x 40 = 120 points). A share, `bug_reserve` (0.2), is kept for the bug lane; MoSCoW's capacity
  rule (unchanged: DSDM shares, Musts first, ADR-035) fills the rest, the **feature capacity** (96 points).
  The PO may try another span, 1 to `MAX_SPRINTS` sprints, on the screen or through René; it is never saved.
- **Ceiling cap** (decision 3). A request whose score raises one of the cap's flags (`strategy.yaml`
  `scoring.ceiling_cap`: one account, `single_account_pressure`, or little evidence, `weak_signal`) cannot be
  proposed above the cap (Could): the threshold is code's, not the prompt's (rule 1). The cap applies to the
  model's proposal only; the PO's own ceiling is never capped (she overrides with her eyes open).
- **Cut line.** In plan order, the features that fit one sprint's feature share
  (`sprint_capacity_points x (1 - bug_reserve)`, 32 points) are « prochain sprint ». The line is a prefix:
  the first feature that does not fit ends it, and code never puts a Won't above it. The PO's sprint pins
  come first (`plan.sprint_line`, ADR-092): this rule fills the room they leave.
"""

from collections.abc import Collection, Sequence
from typing import get_args

from pydantic import BaseModel, ConfigDict, Field

from app.prioritization.rules.scoring import EPS, Flag, MoSCoW

MAX_SPRINTS = 12  # the longest span the PO may try: a semester of two-week sprints
MOSCOW_ORDER: tuple[MoSCoW, ...] = get_args(MoSCoW)  # highest first: must, should, could, wont


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Horizon(_Frozen):
    """The span a plan covers, and how its capacity splits between the lanes."""

    sprints: int = Field(ge=1)
    sprint_points: float = Field(gt=0)
    bug_reserve: float = Field(ge=0, lt=1)

    @property
    def total_points(self) -> float:
        """The whole span: sprints x sprint points (3 x 40 = 120)."""
        return self.sprints * self.sprint_points

    @property
    def reserve_points(self) -> float:
        """The bug lane's share of the total (120 x 0.2 = 24)."""
        return self.total_points * self.bug_reserve

    @property
    def feature_points(self) -> float:
        """The feature capacity MoSCoW fills: the total less the reserve (96)."""
        return self.total_points - self.reserve_points

    @property
    def next_sprint_points(self) -> float:
        """One sprint's feature share, the cut line's budget (40 x 0.8 = 32)."""
        return self.sprint_points * (1 - self.bug_reserve)


class CeilingCap(_Frozen):
    """The weak-signal cap (`strategy.yaml` `scoring.ceiling_cap`): any of `flags` lowers a proposed
    ceiling to `cap`. `seed/world.py` checks that the cap is Should or Could and that the flags are
    distinct."""

    flags: tuple[Flag, ...] = Field(min_length=1)
    cap: MoSCoW


def horizon(
    sprint_points: float, horizon_sprints: int, bug_reserve: float, *, sprints: int | None = None
) -> Horizon:
    """The plan's horizon from `strategy.yaml`'s `delivery` keys; `sprints` is the PO's trial span (screen
    or René's what-if), never saved. `ValueError` on a trial outside 1..12 sprints."""
    if sprints is not None and not 1 <= sprints <= MAX_SPRINTS:
        raise ValueError(f"a trial horizon spans 1 to {MAX_SPRINTS} sprints, got {sprints}")
    return Horizon(
        sprints=horizon_sprints if sprints is None else sprints,
        sprint_points=sprint_points,
        bug_reserve=bug_reserve,
    )


def cap_ceiling(proposed: MoSCoW, flags: Collection[Flag], rule: CeilingCap) -> tuple[MoSCoW, bool]:
    """The model's proposed ceiling after the weak-signal cap (`rule`), and whether the cap lowered it. A
    ceiling already at or below the cap is kept, and so is the ceiling of a request with none of the rule's
    flags."""
    if MOSCOW_ORDER.index(proposed) < MOSCOW_ORDER.index(rule.cap) and any(f in flags for f in rule.flags):
        return rule.cap, True
    return proposed, False


def cut_line(efforts_in_plan_order: Sequence[tuple[float, MoSCoW]], budget: float) -> int:
    """How many features, from the top of the plan, fit the next sprint's `budget`: each `(effort points,
    category)` is taken in order while the running sum fits; the first one that does not fit, or the first
    Won't, ends it. 0: nothing fits."""
    spent = 0.0
    for taken, (points, category) in enumerate(efforts_in_plan_order):
        if category == "wont" or spent + points > budget + EPS:
            return taken
        spent += points
    return len(efforts_in_plan_order)
