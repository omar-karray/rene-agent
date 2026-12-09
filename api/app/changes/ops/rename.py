"""Rename a request or a theme (ADR-063): the PO's own title, shown instead of the generated one. Pure.

- Checks: the title is trimmed, non-empty, within the column, and not what is shown now (`clean_title`).
- Writes: the PO's text (`SetOwn`), and the keep mark on the target (ADR-065): a reset keeps the row, so her
  title stays on the request she renamed.
- Inverse: her text back to what it was, while the target still shows the title this rename set (P3's shape,
  `set` / `expect` by key, read by `domain.changes.Inverse.of`).
- Proposal (René's): the payload is the title alone, `expected` the target's two texts, the diff the card's
  before → after with the generated title (P3's shapes, which René's tool and the chat card read); stale when
  either text changed. « Modifier » applies the PO's own title instead of René's.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Keep,
    Naming,
    ProposalDraft,
    RequestState,
    SetOwn,
    Target,
    ThemeState,
    World,
    clean_title,
)
from app.domain.vocabulary import ChangeOperation


class RenameArgs(OperationArgs):
    operation: Literal["rename"] = "rename"
    target: str  # REQ-34 or TH-12
    title: str


def naming_of(target: Target, world: World) -> Naming:
    state: RequestState | ThemeState = (
        world.request(target.id) if target.type == "request" else world.theme(target.id)
    )
    return state.naming


def proposal_draft(target: Target, now: Naming, title: str) -> ProposalDraft:
    """René's proposal to rename `target` to `title` (already cleaned)."""
    return ProposalDraft(
        targets=[target.key],
        payload={"title": title},
        expected={target.key: now.as_json()},
        diff={target.key: {"before": now.shown, "after": title, "generated": now.generated}},
    )


def rename_change(target: Target, before: Naming, title: str) -> ChangeDraft:
    after = Naming(generated=before.generated, own=title)
    # P3's shape, kept as it was: `Inverse.of` reads it as an `own` write and an `own` expectation.
    inverse = {
        "operation": "rename",
        "set": {target.key: {"own": before.own}},
        "expect": {target.key: {"own": title}},
    }
    return ChangeDraft(
        targets=[target.key],
        before={target.key: before.as_json()},
        after={target.key: after.as_json()},
        inverse=inverse,
        writes=(SetOwn(target, title), Keep(target)),
    )


class Rename(Defaults):
    name: ClassVar[ChangeOperation] = "rename"
    Args = RenameArgs

    def args_of(self, payload: dict[str, Any], targets: list[str]) -> RenameArgs:
        return RenameArgs(target=targets[0], title=payload["title"])

    def reads(self, args: RenameArgs) -> list[str]:
        return [Target.parse(args.target).key]

    def change(self, args: RenameArgs, world: World) -> ChangeDraft:
        target = Target.parse(args.target)
        now = naming_of(target, world)
        return rename_change(target, now, clean_title(args.title, target, now))

    def proposal(self, args: RenameArgs, world: World) -> ProposalDraft:
        target = Target.parse(args.target)
        now = naming_of(target, world)
        return proposal_draft(target, now, clean_title(args.title, target, now))

    def is_current(self, expected: dict[str, Any], world: World) -> bool:
        """The target is still as the proposal saw it (both texts); False when it is gone."""
        (key, seen), *_ = expected.items()
        found = world.state(key)
        return isinstance(found, RequestState | ThemeState) and Naming.of(seen) == found.naming

    def edited(self, args: RenameArgs, title: str) -> RenameArgs:
        return args.model_copy(update={"title": title})

    def edit_naming(self, args: RenameArgs, expected: dict[str, Any]) -> Naming:
        """The target's two texts when René proposed (P3's `expected`)."""
        return Naming.of(expected[Target.parse(args.target).key])

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        (key, was), *_ = before.items()
        return ChangeDetail(before=Naming.of(was).shown, after=Naming.of(after[key]).shown)

    def undo_log(
        self, before: dict[str, Any], after: dict[str, Any], world: World
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """The target's texts now, and once its own text is back to what it was before the rename."""
        key = next(iter(before))
        now = naming_of(Target.parse(key), world)
        restored = Naming(now.generated, Naming.of(before[key]).own)
        return {key: now.as_json()}, {key: restored.as_json()}


OPERATION = Rename()
