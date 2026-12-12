"""Merge a theme into another (LT.1, ADR-117): the absorbed theme's requests join the kept one, and the
absorbed theme is deleted. Pure.

- Checks: two different themes (`same_theme`).
- Writes: each request of the absorbed theme into the kept one, the absorbed row deleted (its member links go
  with it), the keep mark on the kept theme and on the requests that moved: a reset keeps them where the PO
  put them. The kept theme's members and centroid follow (`refresh`).
- The log keeps the absorbed row whole and its requests (`before`), so « Annuler » puts it back with its id,
  its label and the PO's own, and its requests return to it.
- Inverse: while the kept theme exists, the absorbed one does not, and every request that moved is still in
  the kept theme.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteTheme,
    Expect,
    InsertTheme,
    Inverse,
    Keep,
    OperationRefused,
    SetTheme,
    Target,
    World,
    named,
    request_key,
    theme_key,
)
from app.domain.vocabulary import ChangeOperation

REQUESTS = "requests"


class MergeThemeArgs(OperationArgs):
    """The absorbed theme's requests join the kept one; the absorbed row is deleted."""

    operation: Literal["merge_theme"] = "merge_theme"
    absorbed: int
    into: int


class MergeTheme(Defaults):
    name: ClassVar[ChangeOperation] = "merge_theme"
    Args = MergeThemeArgs

    def reads(self, args: MergeThemeArgs) -> list[str]:
        return [theme_key(args.absorbed), theme_key(args.into)]

    def change(self, args: MergeThemeArgs, world: World) -> ChangeDraft:
        absorbed, into = world.theme(args.absorbed), world.theme(args.into)
        if absorbed.id == into.id:
            raise OperationRefused("same_theme", f"{into.key} cannot be merged into itself")
        moved = absorbed.request_ids
        inverse = Inverse(
            "merge_theme",
            (
                Expect(into.key),
                Expect(absorbed.key, exists=False),
                *(Expect(request_key(r), True, {"theme": into.id}) for r in moved),
            ),
            (InsertTheme(absorbed.whole()), *(SetTheme(r, absorbed.id) for r in moved)),
            refresh=moved,
        )
        return ChangeDraft(
            targets=[into.key, absorbed.key],
            before={
                absorbed.key: {
                    "row": absorbed.whole().model_dump(mode="json"),
                    "title": absorbed.naming.shown,
                    REQUESTS: list(moved),
                },
                into.key: {"title": into.naming.shown, REQUESTS: list(into.request_ids)},
            },
            after={
                absorbed.key: None,
                into.key: {"title": into.naming.shown, REQUESTS: sorted({*into.request_ids, *moved})},
            },
            inverse=inverse.as_json(),
            writes=(
                *(SetTheme(r, into.id) for r in moved),
                DeleteTheme(absorbed.id),
                Keep(Target("theme", into.id)),
                *(Keep(Target("request", r)) for r in moved),
            ),
            refresh=moved,
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        absorbed = next(key for key, value in after.items() if value is None)
        into = next(key for key in after if key != absorbed)
        return ChangeDetail(
            before=absorbed,
            after=into,
            subject=named(absorbed, before[absorbed]),
            destination=named(into, after[into]),
            requests=len(before[absorbed][REQUESTS]),
            total=len(after[into][REQUESTS]),
        )


OPERATION = MergeTheme()
