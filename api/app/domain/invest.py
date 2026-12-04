"""INVEST, as PO Copilot's critic applies it (T6.2, ARCHITECTURE §4.4): what code decides around the model.

The model reads a drafted story and gives each INVEST criterion a level, a reason and, when the level is not
`ok`, a concrete fix (`graphs/stories_critic.py`). Everything that follows from those levels is code:

- `passed`: a story passes when no criterion is `ko`. A `fragile` level is shown to the PO with its fix, never
  revised by the agent: a revision costs two model calls and can make the text worse, so it is spent only on
  what would block a sprint.
- `after_critic`: the graph revises a story that did not pass, at most `MAX_REVISIONS` times, then moves on
  with the last verdict, `passed = false` included. The bound keeps the draft synchronous and its cost known:
  3 model calls when the first critique passes, 7 at worst (draft, then critique + revise twice, a last
  critique, the estimate). A critique that failed gives no verdict to revise against: the graph moves on too.
- `InvestVerdict`: what the story row keeps (`story.invest`) and the API shows. Always the six criteria, in
  INVEST order; labels are the UI's (i18n), the API sends keys and levels.
"""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

InvestKey = Literal["independent", "negotiable", "valuable", "estimable", "small", "testable"]
INVEST_KEYS: tuple[InvestKey, ...] = (
    "independent",
    "negotiable",
    "valuable",
    "estimable",
    "small",
    "testable",
)
Level = Literal["ok", "fragile", "ko"]
MAX_REVISIONS = 2


class InvestCriterion(BaseModel):
    """One criterion of the verdict: the model's level and reason, its fix when the level is not `ok`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: InvestKey
    level: Level
    reason: str
    fix: str | None = None


class InvestVerdict(BaseModel):
    """The critic's last verdict on a story, as stored and served.

    - `revisions`: how many times the agent revised the story before this verdict (0 to `MAX_REVISIONS`).
    - `stale`: the PO edited the story after it was critiqued; the verdict describes the drafted text.
    - `revise_failure`: the agent's last revision failed; the verdict is about the text the PO sees.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    passed: bool
    revisions: int = Field(ge=0, le=MAX_REVISIONS)
    max_revisions: int = MAX_REVISIONS
    stale: bool = False
    prompt: str
    criteria: tuple[InvestCriterion, ...]
    revise_failure: str | None = None

    @model_validator(mode="after")
    def _six_in_order_and_consistent(self) -> "InvestVerdict":
        if tuple(c.key for c in self.criteria) != INVEST_KEYS:
            raise ValueError(f"the six criteria, once each, in INVEST order: {', '.join(INVEST_KEYS)}")
        if self.passed != passed(self.criteria):
            raise ValueError("`passed` must say whether no criterion is ko")
        return self


def passed(criteria: Sequence[InvestCriterion]) -> bool:
    """No criterion is `ko`. `fragile` passes: shown with its fix, left to the PO."""
    return all(c.level != "ko" for c in criteria)


def after_critic(verdict: bool | None, revisions: int) -> Literal["revise", "estimate"]:
    """Revise a story that did not pass, while revisions are left; otherwise estimate it as it is.
    `verdict` is None when the critique failed: there is nothing to revise against."""
    if verdict is False and revisions < MAX_REVISIONS:
        return "revise"
    return "estimate"
