"""Move a request to another theme (ADR-065). Pure.

- Checks: the theme exists and is not the one the request is in.
- Writes: the request's theme, and the keep mark on the request and on the theme: a reset keeps both, so the
  request stays where the PO put it (a run never re-themes a themed request). The themes' members and
  centroids follow (`feedback_theme` is derived from the needs).
- Inverse: the request back to the theme it left (or to none), while it is still in the theme this move set
  and that theme still exists.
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
    SetTheme,
    Target,
    World,
    named,
    request_key,
    theme_key,
)
from app.domain.vocabulary import ChangeOperation


class MoveArgs(OperationArgs):
    operation: Literal["move"] = "move"
    request: int
    theme: int


class Move(Defaults):
    name: ClassVar[ChangeOperation] = "move"
    Args = MoveArgs

    def reads(self, args: MoveArgs) -> list[str]:
        return [request_key(args.request), theme_key(args.theme)]

    def change(self, args: MoveArgs, world: World) -> ChangeDraft:
        request, theme = world.request(args.request), world.theme(args.theme)
        left = request.row.theme_id
        if left == theme.id:
            raise OperationRefused("same_theme", f"{request.key} is already in {theme.key}")
        expect = [Expect(request.key, True, {"theme": theme.id})]
        before: dict[str, Any] = {request.key: {"title": request.naming.shown, "theme": left}}
        targets = [request.key, theme.key]
        if left is not None:
            expect.append(Expect(theme_key(left)))
            before[theme_key(left)] = {"title": world.shown(theme_key(left))}
            targets.append(theme_key(left))
        before[theme.key] = {"title": theme.naming.shown}
        inverse = Inverse("move", tuple(expect), (SetTheme(request.row.id, left),))
        return ChangeDraft(
            targets=targets,
            before=before,
            after={request.key: {"title": request.naming.shown, "theme": theme.id}},
            inverse=inverse.as_json(),
            writes=(
                SetTheme(request.row.id, theme.id),
                Keep(Target("request", request.row.id)),
                Keep(Target("theme", theme.id)),
            ),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(k for k in after if k.startswith("REQ-"))
        left, went = before[key]["theme"], after[key]["theme"]
        source = None if left is None else named(theme_key(left), before.get(theme_key(left)))
        destination = named(theme_key(went), before.get(theme_key(went)))
        return ChangeDetail(
            before=theme_key(left) if left is not None else "",
            after=theme_key(went),
            subject=named(key, before[key]),
            source=source,
            destination=destination,
        )


OPERATION = Move()
