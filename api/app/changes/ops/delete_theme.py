"""Delete an empty theme (LT.1, ADR-117). Pure.

Only a theme that holds no request: a theme with requests is refused with the reason (`not_empty`), and René
proposes the merge instead, as « Pas une demande » and the merge are for requests.

- Writes: the row deleted (a hard delete, ADR-065's rule for requests).
- The log keeps the row whole (`before`), so « Annuler » puts it back with its id, its label and the PO's own.
- Inverse: while no theme of that id exists.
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
    OperationRefused,
    World,
    named,
    theme_key,
)
from app.domain.vocabulary import ChangeOperation


class DeleteThemeArgs(OperationArgs):
    """An empty theme deleted (`not_empty` otherwise: René proposes the merge)."""

    operation: Literal["delete_theme"] = "delete_theme"
    theme: int


class DeleteEmptyTheme(Defaults):
    name: ClassVar[ChangeOperation] = "delete_theme"
    Args = DeleteThemeArgs

    def reads(self, args: DeleteThemeArgs) -> list[str]:
        return [theme_key(args.theme)]

    def change(self, args: DeleteThemeArgs, world: World) -> ChangeDraft:
        theme = world.theme(args.theme)
        if theme.request_ids:
            count = len(theme.request_ids)
            raise OperationRefused("not_empty", f"{theme.key} holds {count} request(s): merge it instead")
        inverse = Inverse("delete_theme", (Expect(theme.key, exists=False),), (InsertTheme(theme.whole()),))
        return ChangeDraft(
            targets=[theme.key],
            before={theme.key: {"row": theme.whole().model_dump(mode="json"), "title": theme.naming.shown}},
            after={theme.key: None},
            inverse=inverse.as_json(),
            writes=(DeleteTheme(theme.id),),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(iter(before))
        return ChangeDetail(before=key, after="", subject=named(key, before[key]))


OPERATION = DeleteEmptyTheme()
