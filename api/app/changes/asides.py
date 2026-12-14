"""Who set a need aside, and why (the two-step analysis, ADR-127; the analysis-flow board 6): the panel's
« Gardé pour plus tard par René le 13 déc. : aucune demande proche. » Derived from the change log, never
stored.

A need waits « plus tard » or « sans suite » by its own columns (`later_at`, `excluded_at`); the log says who
put it there: the newest standing `release` entry that names it (neither an undo nor undone). Its actor is
`rene` when the PO validated René's route for it (the routes card), `po` when they chose it themselves (a
card's « Plus tard », a route of theirs, a page); its `why` is René's reason, kept only when the route was
his (`ops/release.ReleaseArgs.why`). A need set aside by another operation (a request deleted with its needs
« plus tard ») has no `release` entry: who and why are unknown, the date stands alone.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, cast, get_args

from sqlalchemy import Select, exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.db.models import ChangeLog
from app.domain.changes import need_key
from app.domain.keys import parse_key
from app.domain.vocabulary import AsideWhy, ChangeActor

NEED = "need"  # where a need operation's entry keeps the need (`ops/_needs.NEED`)
WHYS: tuple[AsideWhy, ...] = get_args(AsideWhy)

# A log row as the statement reads it: targets, actor, after.
ReleaseRow = tuple[list[str], ChangeActor, dict[str, Any]]


@dataclass(frozen=True)
class SetAside:
    """Who set the need aside (`rene`: their route, validated by the PO; `po`), and René's why, if his."""

    by: ChangeActor
    why: AsideWhy | None = None


def standing_releases(need_ids: Collection[int]) -> Select[*ReleaseRow]:
    """The standing `release` entries naming one of these needs first, oldest first."""
    undo = aliased(ChangeLog)
    undone = exists().where(undo.undoes_id == ChangeLog.id)
    keys = [need_key(i) for i in sorted(need_ids)]
    return (
        select(ChangeLog.targets, ChangeLog.actor, ChangeLog.after)
        .where(
            ChangeLog.operation == "release",
            ChangeLog.undoes_id.is_(None),
            ~undone,
            ChangeLog.targets[0].astext.in_(keys),
        )
        .order_by(ChangeLog.id)
    )


def asides_of(rows: Iterable[ReleaseRow]) -> dict[int, SetAside]:
    """The newest entry per need (rows oldest first), as who and why. Pure."""
    found: dict[int, SetAside] = {}
    for targets, actor, after in rows:
        key = parse_key(targets[0]) if targets else None
        if key is None or key.type != "need":
            continue
        kept = after.get(NEED) if isinstance(after, dict) else None
        why = kept.get("why") if isinstance(kept, dict) else None
        found[key.id] = SetAside(by=actor, why=cast(AsideWhy, why) if why in WHYS else None)
    return found


async def read_asides(session: AsyncSession, need_ids: Collection[int]) -> Mapping[int, SetAside]:
    """One query: who set each of these needs aside, and why, by need id; none named: nothing read."""
    if not need_ids:
        return {}
    return asides_of((await session.execute(standing_releases(need_ids))).tuples())
