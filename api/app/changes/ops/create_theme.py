"""Create a theme from requests the PO names (LT.1, ADR-117). Pure.

Never an empty theme: at least one request (the body's schema). The model gives the label and at most one
sentence of summary; code fills the rest: the user problems from its requests' titles as shown, the latest run
as its provenance, its centroid and members from its requests' needs (`refresh`). Its id is reserved before it
exists (`reserves`), so the card, the log and « Annuler » name it `TH-t` first.

- Checks: the id is free; the label is a title (`clean_title`: trimmed, not empty, within the column); every
  request exists.
- Writes: the theme, each request into it, and the keep mark on the theme and on each request: the next run
  and a reset keep the PO's theme and its requests (LT.5, ADR-065).
- Inverse: each request back to the theme it left (or none) and the theme deleted, while the theme holds
  exactly these requests.
"""

from typing import Any, ClassVar, Literal

from pydantic import Field

from app.changes.ops.base import Defaults, OperationArgs, reserved
from app.domain.changes import (
    LATEST_RUN,
    MAX_CHARS,
    ChangeDetail,
    ChangeDraft,
    DeleteTheme,
    Expect,
    InsertTheme,
    Inverse,
    Keep,
    Named,
    Naming,
    OperationRefused,
    Reserved,
    SetTheme,
    Target,
    ThemeRow,
    World,
    clean_title,
    request_key,
    sorted_ids,
    theme_key,
)
from app.domain.keys import format_key
from app.domain.vocabulary import ChangeOperation

MAX_PROBLEMS = 4  # a theme's user problems, as the themes stage names them (`theme.user_problems`)
REQUESTS = "requests"  # what an entry keeps: the requests the theme holds


class CreateThemeArgs(OperationArgs):
    """A new theme from the requests the PO names, never empty; its id reserved before it exists. The model
    gives the label and at most a sentence; code fills the rest."""

    operation: Literal["create_theme"] = "create_theme"
    theme: int | None = None  # the id reserved for it (when proposed, or by the service on a page)
    label: str = Field(min_length=1, max_length=MAX_CHARS["theme"])
    summary: str | None = Field(default=None, max_length=400)  # the run's theme summary bound
    requests: tuple[int, ...] = Field(min_length=1)


class CreateTheme(Defaults):
    name: ClassVar[ChangeOperation] = "create_theme"
    Args = CreateThemeArgs
    reserves: ClassVar[dict[str, Reserved]] = {"theme": "theme"}

    def reads(self, args: CreateThemeArgs) -> list[str]:
        theme = theme_key(reserved(args.theme, "create_theme"))
        return [*(request_key(r) for r in sorted_ids(args.requests)), theme, LATEST_RUN]

    def change(self, args: CreateThemeArgs, world: World) -> ChangeDraft:
        target = Target("theme", reserved(args.theme, "create_theme"))
        if world.themes.get(target.id) is not None:  # applied already: `decide` answers before this
            raise OperationRefused("not_open", f"{target.key} exists already")
        label = clean_title(args.label, target, Naming(""))
        requests = [world.request(r) for r in sorted_ids(args.requests)]
        problems = tuple(r.naming.shown for r in requests[:MAX_PROBLEMS])
        run = world.latest_run()
        row = ThemeRow(
            id=target.id,
            label=label,
            summary=args.summary or label,
            user_problem=problems[0],
            user_problems=problems,
            first_run_id=run,
            last_run_id=run,
        )
        ids = [r.row.id for r in requests]
        inverse = Inverse(
            "create_theme",
            (
                Expect(target.key, True, {REQUESTS: ids}),
                *(Expect(r.key, True, {"theme": target.id}) for r in requests),
            ),
            (*(SetTheme(r.row.id, r.row.theme_id) for r in requests), DeleteTheme(target.id)),
        )
        return ChangeDraft(
            targets=[target.key, *(r.key for r in requests)],
            before={target.key: None, REQUESTS: {r.key: r.row.theme_id for r in requests}},
            after={target.key: {"title": label, REQUESTS: ids}},
            inverse=inverse.as_json(),
            writes=(
                InsertTheme(row),
                *(SetTheme(r.row.id, target.id) for r in requests),
                Keep(target),
                *(Keep(Target("request", r.row.id)) for r in requests),
            ),
            refresh=tuple(ids),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(k for k, value in after.items() if value is not None)
        return ChangeDetail(
            before="",
            after=key,
            subject=Named(key=key, title=str(after[key]["title"])),
            requests=len(after[key][REQUESTS]),
            members=tuple(format_key("request", int(i)) for i in after[key][REQUESTS]),
        )


OPERATION = CreateTheme()
