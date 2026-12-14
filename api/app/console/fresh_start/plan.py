"""The fresh start, read then done: what each store holds and what would go (`read_snapshot`, `render_plan`),
the refusals that stop it, and the wipe itself (`wipe`), store by store.

The wipe reads everything again first and refuses on the same grounds as the plan: a run going on, a table
no list names or a migration missing, Plane's selection blocked, a store that does not answer, René's bucket
set to Plane's. Then Plane (the likeliest to fail: if it does, nothing else was touched), Mailpit, storage,
and the database last, in one transaction. Every part is idempotent: after a failure, run it again.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.connectors.mailpit import MailpitClient, MailpitError
from app.connectors.plane import PlaneClient, PlaneError
from app.console.fresh_start import Refused, stores
from app.console.fresh_start import plane as plane_part
from app.console.fresh_start.tables import KEPT, SCHEMA_VERSIONS, SqlTables, TablePlan, classify
from app.core.settings import Settings
from app.core.storage import Storage
from app.db import runs
from app.db.models import Base, Run
from app.seed.load import load_feedback
from app.seed.world import load_world


def seed_refs(repo_dir: Path) -> plane_part.SeedRefs:
    """The external ids the seed writes into Plane, from the dataset in the release."""
    seed_dir = repo_dir / "seed"
    items = load_feedback(seed_dir)
    return plane_part.SeedRefs(
        backlog=frozenset(b.id for b in load_world(seed_dir / "world").backlog),
        intake=frozenset(i.id for i in items if i.channel == "intake"),
        comments=frozenset(i.id for i in items if i.channel == "comment"),
    )


def describe_clock(demo_now: datetime | None, real_now: datetime) -> str:
    """What the seed will date the dataset from, and what the screens will read as now (rule 13): both read
    `DEMO_NOW` when set, else the real clock. Pure."""
    if demo_now is None:
        return (
            f"real clock (DEMO_NOW empty): the seed dates the dataset up to today, {real_now:%Y-%m-%d}; "
            "the screens read the real clock, so the data ages a day each day"
        )
    days = (real_now.date() - demo_now.date()).days
    when = "today" if days == 0 else f"{abs(days)} day(s) {'before' if days > 0 else 'after'} the real clock"
    return (
        f"DEMO_NOW={demo_now.isoformat()} ({when}): the seed dates the dataset up to {demo_now:%Y-%m-%d}, "
        "and every screen reads that instant as now, from today on"
    )


# ── Reading ─────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Snapshot:
    tables: TablePlan
    rows: dict[str, int]  # every kept and wiped table's rows
    open_runs: list[str]
    plane: plane_part.PlaneSelection | None  # None: no project yet
    plane_error: str | None
    mails: int | None
    mail_error: str | None
    storage: list[stores.BackendSelection]
    bucket_error: str | None
    clock: str

    @property
    def refusals(self) -> list[str]:
        reasons = list(self.tables.refusals)
        if self.open_runs:
            reasons.append(f"runs going on: {', '.join(self.open_runs)} (wait for them, or stop them)")
        if self.plane_error:
            reasons.append(f"Plane cannot be read: {self.plane_error}")
        elif self.plane is not None:
            reasons.extend(self.plane.blocked)
        if self.mail_error:
            reasons.append(f"Mailpit cannot be read: {self.mail_error}")
        if self.bucket_error:
            reasons.append(self.bucket_error)
        reasons.extend(
            f"storage {s.backend} cannot be read: {s.status}" for s in self.storage if s.status != "ok"
        )
        return reasons


async def _open_runs(sessions: async_sessionmaker[AsyncSession]) -> list[str]:
    """Runs whose lock is held, read only (`runs.open_runs` would also close the dead ones)."""
    query = select(Run.graph, Run.id).where(Run.finished_at.is_(None), runs.LIVE).order_by(Run.id)
    async with sessions() as session:
        return [f"{graph} #{run_id}" for graph, run_id in (await session.execute(query)).all()]


async def _read_plane(settings: Settings) -> tuple[plane_part.PlaneSelection | None, str | None]:
    refs = seed_refs(settings.repo_dir)
    try:
        async with PlaneClient.from_settings(settings) as client:
            state = await plane_part.read_state(client, settings.plane_project, refs)
    except PlaneError as e:
        return None, f"{type(e).__name__}: {e}"[:300]
    return (plane_part.select(state, refs) if state is not None else None), None


async def _read_mailpit(settings: Settings) -> tuple[int | None, str | None]:
    try:
        async with MailpitClient.from_settings(settings) as mailpit:
            return await mailpit.count(), None
    except MailpitError as e:
        return None, f"{type(e).__name__}: {e}"[:300]


async def read_snapshot(
    settings: Settings, sessions: async_sessionmaker[AsyncSession], storage: Storage, real_now: datetime
) -> Snapshot:
    """Every store, read; nothing is written."""
    tables = SqlTables(sessions)
    plan = classify(await tables.live(), Base.metadata)
    selection, plane_error = await _read_plane(settings)
    mails, mail_error = await _read_mailpit(settings)
    try:
        stores.check_bucket(settings.s3_bucket)
        bucket_error = None
    except Refused as e:
        bucket_error = str(e)
    backends = [await asyncio.to_thread(stores.read_backend, b) for b in storage.backends]
    return Snapshot(
        tables=plan,
        rows=await tables.counts([*plan.kept, *plan.wiped]),
        open_runs=await _open_runs(sessions),
        plane=selection,
        plane_error=plane_error,
        mails=mails,
        mail_error=mail_error,
        storage=backends,
        bucket_error=bucket_error,
        clock=describe_clock(settings.demo_now, real_now),
    )


# ── Rendering ───────────────────────────────────────────────────────────────────────────────────────


def render_plan(snap: Snapshot, project: str) -> str:
    """What a fresh start would delete and keep, per store, with counts. Pure."""
    lines = [
        "Fresh start: the plan (nothing has been changed)",
        f"clock: {snap.clock}",
        "",
        "database (René's):",
    ]
    for t in snap.tables.kept:
        lines.append(f"  keep  {t:<22} {snap.rows[t]:>7}  {KEPT[t]}")
    lines.append(f"  keep  {', '.join(SCHEMA_VERSIONS)}: the schema's versions")
    wiped = sum(snap.rows[t] for t in snap.tables.wiped)
    lines.append(f"  wipe  {len(snap.tables.wiped)} tables, {wiped} rows, sequences restarted:")
    lines.extend(f"        {t:<22} {snap.rows[t]:>7}" for t in snap.tables.wiped if snap.rows[t])
    if empty := [t for t in snap.tables.wiped if not snap.rows[t]]:
        lines.append(f"        empty already: {', '.join(empty)}")
    lines += ["", *_plane_lines(snap, project), "", *_mail_lines(snap), "", *_storage_lines(snap)]
    lines += ["", "then: the seed (accounts, storage, Mailpit, Plane), the knowledge index rebuilt"]
    if refusals := snap.refusals:
        lines += ["", "REFUSED, nothing would be changed:", *(f"  - {r}" for r in refusals)]
    return "\n".join(lines)


def _plane_lines(snap: Snapshot, project: str) -> list[str]:
    if snap.plane_error:
        return [f"Plane: cannot be read ({snap.plane_error})"]
    p = snap.plane
    if p is None:
        return [f"Plane: no project {project} yet (the seed creates it): nothing to delete"]
    by_source = ", ".join(f"{source} {n}" for source, n in p.deleted_by_source().items()) or "none"
    return [
        f"Plane (project {project}):",
        f"  work items     keep {len(p.kept_items):>4} (the seed's backlog and accepted seed tickets)"
        f"   delete {len(p.deleted_items):>4} ({by_source})",
        f"  intake tickets keep {len(p.kept_tickets):>4} (the seed's)   delete {len(p.deleted_tickets):>4}",
        f"  comments       keep {p.kept_comments:>4} (the seed's, under kept items)   delete "
        f"{len(p.deleted_comments):>4} (the comments under a deleted item go with it)",
    ]


def _mail_lines(snap: Snapshot) -> list[str]:
    if snap.mail_error:
        return [f"Mailpit: cannot be read ({snap.mail_error})"]
    return [f"Mailpit: delete every message ({snap.mails}); the seed sends the customer e-mails again"]


def _storage_lines(snap: Snapshot) -> list[str]:
    lines = ["storage (René's prefixes; Plane's bucket is never touched):"]
    for s in snap.storage:
        if s.status != "ok":
            lines.append(f"  {s.backend} {s.location}: {s.status}")
            continue
        prefixes = ", ".join(f"{p} {len(o)}" for p, o in s.by_prefix.items())
        lines.append(f"  {s.backend} {s.location}: delete {s.deleted} ({prefixes}); keep {s.others} other")
    if snap.bucket_error:
        lines.append(f"  {snap.bucket_error}")
    return lines


def render_counts(snap: Snapshot, project: str) -> str:
    """The stores now, in a few lines (after the run). Pure."""
    kept = ", ".join(f"{t} {snap.rows[t]}" for t in snap.tables.kept)
    filled = ", ".join(f"{t} {snap.rows[t]}" for t in snap.tables.wiped if snap.rows[t]) or "none"
    lines = [
        "Fresh start: the stores now",
        f"  database: kept {kept}",
        f"  database: rows now in the other tables: {filled}",
    ]
    if snap.plane is not None:
        p = snap.plane
        lines.append(
            f"  Plane {project}: {len(p.kept_items) + len(p.deleted_items)} work items, "
            f"{len(p.kept_tickets) + len(p.deleted_tickets)} intake tickets, "
            f"{p.kept_comments + len(p.deleted_comments)} comments under the seed's items"
        )
    else:
        lines.append(f"  Plane {project}: {snap.plane_error or 'no project'}")
    lines.append(f"  Mailpit: {snap.mails if snap.mails is not None else snap.mail_error} messages")
    lines.extend(
        f"  storage {s.backend}: " + ", ".join(f"{p} {len(o)}" for p, o in s.by_prefix.items())
        for s in snap.storage
        if s.status == "ok"
    )
    return "\n".join(lines)


# ── The wipe ────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Wiped:
    plane: plane_part.PlaneCleared | None
    mails: int
    objects: dict[str, int]  # by backend
    rows: dict[str, int]  # by table


async def wipe(
    settings: Settings, sessions: async_sessionmaker[AsyncSession], storage: Storage, real_now: datetime
) -> Wiped:
    """Everything the plan says goes, gone. Raises `Refused` with the reasons before writing anything."""
    snap = await read_snapshot(settings, sessions, storage, real_now)
    if refusals := snap.refusals:
        raise Refused("; ".join(refusals))
    if busy := await runs.open_runs(sessions):  # read again, closing dead runs: the last look before writing
        raise Refused(f"runs going on: {', '.join(busy)}")
    cleared = None
    if snap.plane is not None:
        async with PlaneClient.from_settings(settings) as client:
            cleared = await plane_part.clear(client, snap.plane)
    async with MailpitClient.from_settings(settings) as mailpit:
        await mailpit.delete_all()
    objects = {
        s.backend: await asyncio.to_thread(stores.clear_backend, backend, s)
        for backend, s in zip(storage.backends, snap.storage, strict=True)
    }
    rows = await SqlTables(sessions).wipe(snap.tables)
    return Wiped(plane=cleared, mails=snap.mails or 0, objects=objects, rows=rows)


def render_wiped(done: Wiped) -> str:
    p = done.plane
    plane = (
        f"{p.tickets} intake tickets, {p.work_items} work items, {p.comments} comments"
        if p is not None
        else "no project"
    )
    rows = sum(done.rows.values())
    objects = ", ".join(f"{b} {n}" for b, n in done.objects.items())
    return "\n".join(
        [
            f"Plane: deleted {plane}",
            f"Mailpit: deleted {done.mails} messages",
            f"storage: deleted {objects} objects",
            f"database: emptied {len(done.rows)} tables ({rows} rows), sequences restarted; sessions gone: "
            "everyone signs in again",
        ]
    )
