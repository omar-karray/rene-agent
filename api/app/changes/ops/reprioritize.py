"""Reprioritize a request (TV.1 V3, review D9): the PO's override of the model's inputs to the ranking, Impact
level, Effort points and the MoSCoW ceiling, and her pin on the next sprint (ADR-092), with her note (ADR-039:
never code's counts). Pure.

The override is the request's **whole new state** (`Override`: a None field is not overridden; every field
None clears it), so an entry's `before` and `after` are two states and its inverse is the first one written
back. The current state is the request's latest PO `score` row (`RequestState.override`).

- Checks: the request exists (`TargetNotFound` otherwise); it is a feature (`is_bug`: a bug is triaged by
  severity, never ranked); the new state is not the current one (`same_priority`).
- Writes: the new state as a PO row (`SetPriority`), and the keep mark on the request (ADR-065): a reset keeps
  a request the PO prioritised, so her decision stays with it (`changes/keep.clears("scores")` keeps the PO
  rows of kept requests). The mark is sticky, as for every operation: an undo restores the override, not the
  mark.
- Inverse: the previous state written back, while the request still holds the state this entry set (a later
  override, from the screen or an accepted proposal, makes it `changed_since`: undo newest first).
- Proposal (René's, through `overrides.service.Overrides.propose`, which adds the plan's moves as the
  `annex`): `expected` is the request's override when proposed; it is current while that override holds,
  whatever else changed in the request (a need joining it does not make her decision on its priority moot).

The plan's moves are not computed here: they need every request's judgment (`prioritization.ranking`), and an
operation reads only the rows it changes.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    OperationRefused,
    ProposalDraft,
    RequestState,
    SetPriority,
    Target,
    World,
    named,
    named_now,
    request_key,
)
from app.domain.vocabulary import ChangeOperation
from app.prioritization.overrides.model import Override

MOSCOW_SHORT = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}
SPRINT_SHORT = {"in": "Prochain sprint", "out": "Pas ce sprint"}


class ReprioritizeArgs(OperationArgs):
    operation: Literal["reprioritize"] = "reprioritize"
    request: int
    override: Override  # the request's whole new state; every field None clears it


def override_line(override: Override) -> str:
    """The override in one short line for a history line's `before` / `after` (« Impact high · Effort 5 ·
    Must · Prochain sprint »); empty when nothing is overridden. The screens word it from the detail's
    `override_before` and `override_after`."""
    parts = []
    if override.impact_level is not None:
        parts.append(f"Impact {override.impact_level}")
    if override.effort_points is not None:
        parts.append(f"Effort {override.effort_points:g}")
    if override.moscow is not None:
        parts.append(MOSCOW_SHORT[override.moscow])
    if override.sprint is not None:
        parts.append(SPRINT_SHORT[override.sprint])
    return " · ".join(parts)


def feature(world: World, request_id: int) -> RequestState:
    """The request, refused when it is a bug."""
    request = world.request(request_id)
    if request.row.kind == "bug":
        raise OperationRefused("is_bug", f"{request.key} is a bug: it is triaged by severity, never ranked")
    return request


def _state(data: dict[str, Any]) -> Override:
    return Override.model_validate(data["override"])


class Reprioritize(Defaults):
    name: ClassVar[ChangeOperation] = "reprioritize"
    Args = ReprioritizeArgs

    def reads(self, args: ReprioritizeArgs) -> list[str]:
        return [request_key(args.request)]

    def change(self, args: ReprioritizeArgs, world: World) -> ChangeDraft:
        request = feature(world, args.request)
        before, after = request.override, args.override
        if after == before:
            raise OperationRefused("same_priority", f"{request.key} already has this priority")
        inverse = Inverse(
            "reprioritize",
            (Expect(request.key, True, {"priority": after.model_dump(mode="json")}),),
            (SetPriority(request.row.id, before),),
        )
        return ChangeDraft(
            targets=[request.key],
            before={request.key: {**named_now(request), "override": before.model_dump(mode="json")}},
            after={request.key: {**named_now(request), "override": after.model_dump(mode="json")}},
            inverse=inverse.as_json(),
            writes=(SetPriority(request.row.id, after), Keep(Target("request", request.row.id))),
        )

    def proposal(self, args: ReprioritizeArgs, world: World) -> ProposalDraft:
        change = self.change(args, world)
        (key,) = change.targets
        return ProposalDraft(
            targets=change.targets,
            payload=args.model_dump(mode="json"),
            expected={key: {"priority": change.before[key]["override"]}},
            diff={"detail": self.detail(change.before, change.after, undo=False).model_dump(mode="json")},
        )

    def is_current(self, expected: dict[str, Any], world: World) -> bool:
        """The request still holds the override the proposal saw; False when it is gone."""
        (key, seen), *_ = expected.items()
        found = world.state(key)
        return isinstance(found, RequestState) and found.override.model_dump(mode="json") == seen["priority"]

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:  # an undo entry's line tells the change it undid
            before, after = after, before
        (key, was), *_ = before.items()
        old, new = _state(was), _state(after[key])
        return ChangeDetail(
            before=override_line(old),
            after=override_line(new),
            subject=named(key, was),
            override_before=old,
            override_after=new,
        )


OPERATION = Reprioritize()
