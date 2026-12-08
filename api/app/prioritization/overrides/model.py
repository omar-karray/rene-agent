"""The PO's override of one request: the model's inputs she may change, never code's counts (ADR-039), and
her pin on the next sprint (ADR-092).

The same shape is the `details` of a PO `score` row (the current state) and the `before`, `after` and
`inverse` of a `reprioritize` change-log entry. A None field is not overridden; an override with every field
None clears the request's override (the « Annuler » of the last one, or the PO's own reset).

**The pin** (`sprint`) acts on the plan's « prochain sprint » line only (`rules.plan.sprint_line`): `in` puts
the request above it, `out` keeps it below; MoSCoW over the horizon ignores it. It is left out of the dump
when None, so an override without a pin dumps exactly as one written before the pin existed: the stored
`expect` facts of older change-log entries and proposals (compared as JSON) still match, and older rows load
with no pin.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.prioritization.rules.plan import SprintPin
from app.prioritization.rules.scoring import ImpactLevel, MoSCoW


class Override(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    impact_level: ImpactLevel | None = None
    effort_points: float | None = Field(default=None, gt=0, le=100)
    moscow: MoSCoW | None = None  # a ceiling: the capacity rule still applies to it, never capped (D7)
    sprint: SprintPin | None = Field(default=None, exclude_if=lambda pin: pin is None)  # the next sprint
    note: str | None = Field(default=None, max_length=500)

    @property
    def empty(self) -> bool:
        return (
            self.impact_level is None
            and self.effort_points is None
            and self.moscow is None
            and self.sprint is None
        )
