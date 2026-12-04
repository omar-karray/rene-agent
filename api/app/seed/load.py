"""`make seed` (T2.3): put the frozen Cadenza dataset into the tools the PO works with. Idempotent.

Only what a real tool would hold goes in, never a gold label (theme, signal, expected outcome, facts):
- Our database, table `account` (T3.2): the customer accounts of `seed/world/accounts.yaml` as a CRM lists
  them (segment and MRR derived by `app/seed/world.py`, and the e-mail domain ingest matches senders on).
- Plane, project "Cadenza" (CAD): labels, the backlog of `seed/world/backlog.yaml` (external id BL-xx), then
  the intake tickets and work-item comments of `seed/data/feedback.json` (external id FB-xxxx), each relayed
  with its sender (`app/connectors/relay.py`).
- Mailpit: the customer e-mails, over SMTP to the support inbox, with their past `Date` and a stable
  `Message-ID`.
- Storage: the in-app comments, one JSON object each under `drops/inapp/`, as the in-app widget drops them.

A second run creates nothing: accounts are known by id, Plane items by external id, e-mails by Message-ID,
drops by key.
Plane's rate limit is waited out by `PlaneClient`.

Dates (rule 13): an item is dated `days_ago` days before the anchor day, at its local time (`DEMO_TIMEZONE`).
The anchor is the day of `now()`, or the day before when the clock is earlier than the dataset's last item of
that day: nothing is ever dated in the future and the spacing between items never changes. E-mails and drops
carry their date; Plane cannot store a past `created_at` (docs/PLANE.md), so a Plane ticket or comment carries
it on its relay line (`app/connectors/relay.py`), and ingestion stores it in our database (owner decision).

Usage: `python -m app.seed.load [accounts] [storage] [mailpit] [plane]` (all when none is named), `make seed`.
The developer console runs the same targets through `seed_target` (`POST /console/seed/run`,
`app/console_seed.py`).
"""

import asyncio
import json
import smtplib
import sys
import time as clock_time
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime
from html import escape
from pathlib import Path
from typing import Literal, get_args
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.dml import ReturningInsert

from app.connectors.mailpit import MailpitClient, MailpitError
from app.connectors.plane import NewWorkItem, PlaneClient, PlaneError, Project
from app.connectors.relay import Sender, relayed_html
from app.core.clock import now
from app.core.settings import Settings, get_settings
from app.core.storage import Storage, StorageError
from app.db.models import Account as AccountRow
from app.db.session import DatabaseNotConfigured, dispose_engine, get_sessionmaker
from app.domain.vocabulary import Channel
from app.graphs.ingest_normalize import INAPP_PREFIX
from app.seed.scenario import FeedbackItem
from app.seed.world import BacklogItem, World, load_world, mrr_eur, segment_of

Target = Literal["accounts", "storage", "mailpit", "plane"]
TARGETS: tuple[Target, ...] = get_args(Target)

EXTERNAL_SOURCE = "cadenza-seed"
PROJECT_NAME = "Cadenza"
PROJECT_IDENTIFIER = "CAD"
PLANE_STATES = {"backlog": "Backlog", "todo": "Todo", "in_progress": "In Progress", "done": "Done"}
LABEL_COLORS = ("#3f76ff", "#22a06b", "#e2b203", "#f87168", "#9f8fef", "#6cc3e0", "#fea362", "#8590a2")

_FEEDBACK = TypeAdapter(list[FeedbackItem])


@dataclass(frozen=True)
class Outcome:
    target: str
    created: int
    kept: int

    def __str__(self) -> str:
        return f"{self.target}: {self.created} created, {self.kept} already there"


# ── Dataset and dates ───────────────────────────────────────────────────────────────────────────────


def load_feedback(seed_dir: Path) -> list[FeedbackItem]:
    return _FEEDBACK.validate_json((seed_dir / "data" / "feedback.json").read_bytes())


def anchor_day(items: Sequence[FeedbackItem], now_local: datetime) -> date:
    """The day `days_ago` counts from: today, or yesterday if today's last item is still in the future."""
    latest_today = max((time.fromisoformat(i.time) for i in items if i.days_ago == 0), default=None)
    late = latest_today is not None and latest_today > now_local.time()
    return now_local.date() - timedelta(days=1 if late else 0)


def dated(items: Sequence[FeedbackItem], current: datetime, tz: ZoneInfo) -> dict[str, datetime]:
    """When each item was written, aware, in the dataset's time zone."""
    anchor = anchor_day(items, current.astimezone(tz))
    return {
        i.id: datetime.combine(anchor - timedelta(days=i.days_ago), time.fromisoformat(i.time), tzinfo=tz)
        for i in items
    }


def on_channel(
    items: Sequence[FeedbackItem], channel: Channel, dates: dict[str, datetime]
) -> list[FeedbackItem]:
    """The channel's items, oldest first, so every tool lists them in the order they were written."""
    return sorted((i for i in items if i.channel == channel), key=lambda i: (dates[i.id], i.id))


def _sender(item: FeedbackItem) -> Sender:
    return Sender(name=item.author.name, email=item.author.email)


def _subject(item: FeedbackItem) -> str:
    if not item.subject:
        raise ValueError(f"{item.id}: an {item.channel} item needs a subject")
    return item.subject


# ── Database: customer accounts ─────────────────────────────────────────────────────────────────────


def account_rows(world: World) -> list[dict[str, object]]:
    """One `account` row per canon account: what a CRM holds, segment and MRR computed (hard rule 1)."""
    return [
        {
            "id": a.id,
            "name": a.name,
            "domain": a.domain,
            "segment": segment_of(world, a.seats),
            "plan": a.plan,
            "mrr": mrr_eur(world, a),
            "seats": a.seats,
        }
        for a in world.accounts
    ]


def insert_accounts(rows: Sequence[dict[str, object]]) -> ReturningInsert[str]:
    """`INSERT … ON CONFLICT (id) DO NOTHING RETURNING id`: the ids actually created."""
    return (
        insert(AccountRow)
        .values(list(rows))
        .on_conflict_do_nothing(index_elements=[AccountRow.id])
        .returning(AccountRow.id)
    )


async def seed_accounts(session: AsyncSession, rows: Sequence[dict[str, object]]) -> Outcome:
    async with session.begin():
        created = len((await session.scalars(insert_accounts(rows))).all())
    return Outcome("accounts", created, len(rows) - created)


# ── Storage: in-app drops ───────────────────────────────────────────────────────────────────────────


def inapp_key(item: FeedbackItem) -> str:
    return f"{INAPP_PREFIX}{item.id}.json"


def inapp_drop(item: FeedbackItem, written_at: datetime) -> dict[str, object]:
    """What the in-app widget knows: who is logged in, in which customer account, when, and the text."""
    return {
        "id": item.id,
        "submitted_at": written_at.isoformat(),
        "account": {"id": item.account_id, "name": item.account_name},
        "user": {"name": item.author.name, "email": item.author.email},
        "message": item.body,
    }


async def seed_storage(
    storage: Storage, items: Sequence[FeedbackItem], dates: dict[str, datetime]
) -> Outcome:
    inapp = on_channel(items, "inapp", dates)
    present = {o.key for o in await storage.list_objects(INAPP_PREFIX)}
    missing = [i for i in inapp if inapp_key(i) not in present]
    for item in missing:
        body = json.dumps(inapp_drop(item, dates[item.id]), ensure_ascii=False, indent=2)
        await storage.put(inapp_key(item), body.encode(), content_type="application/json")
    return Outcome("storage", len(missing), len(inapp) - len(missing))


# ── Mailpit: customer e-mails over SMTP ─────────────────────────────────────────────────────────────


def message_id(item: FeedbackItem) -> str:
    """Stable across runs and resets, on the sender's domain; Mailpit reports it without the brackets."""
    return f"{item.id.lower()}@{item.author.email.rsplit('@', 1)[1]}"


def build_email(item: FeedbackItem, sent_at: datetime, inbox: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = Address(item.author.name, addr_spec=item.author.email)
    message["To"] = inbox
    message["Subject"] = _subject(item)
    message["Date"] = format_datetime(sent_at)
    message["Message-ID"] = f"<{message_id(item)}>"
    message.set_content(item.body)
    return message


def _send(host: str, port: int, messages: Sequence[EmailMessage]) -> None:
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        for message in messages:
            smtp.send_message(message)


async def seed_mailpit(
    mailpit: MailpitClient,
    settings: Settings,
    items: Sequence[FeedbackItem],
    dates: dict[str, datetime],
) -> Outcome:
    emails = on_channel(items, "email", dates)
    present = {m.message_id for m in await mailpit.search(f"to:{settings.support_inbox}")}
    missing = [i for i in emails if message_id(i) not in present]
    if missing:
        messages = [build_email(i, dates[i.id], settings.support_inbox) for i in missing]
        await asyncio.to_thread(_send, settings.smtp_host, settings.smtp_port, messages)
    return Outcome("mailpit", len(missing), len(emails) - len(missing))


# ── Plane: backlog, intake, comments ────────────────────────────────────────────────────────────────


def backlog_html(item: BacklogItem) -> str:
    """The backlog item as a PO wrote it in Plane: story, acceptance criteria, notes, estimate."""
    parts: list[str] = []
    if item.story:
        s = item.story
        parts.append(
            f"<p><strong>En tant que</strong> {escape(s.as_a)}, <strong>je veux</strong> {escape(s.i_want)}"
            f" <strong>afin que</strong> {escape(s.so_that)}.</p>"
        )
        criteria = "".join(
            f"<li><strong>Étant donné</strong> {escape(c.given)}, <strong>quand</strong> {escape(c.when)},"
            f" <strong>alors</strong> {escape(c.then)}.</li>"
            for c in s.acceptance_criteria
        )
        parts.append(f"<p><strong>Critères d'acceptation</strong></p><ul>{criteria}</ul>")
    if item.description:
        parts.append(f"<p>{escape(item.description)}</p>")
    if item.points is not None:
        parts.append(f"<p>Estimation : {item.points} points</p>")
    return "".join(parts)


async def _project(plane: PlaneClient) -> Project:
    project = next((p for p in await plane.projects() if p.identifier == PROJECT_IDENTIFIER), None)
    if project is None:
        project = await plane.create_project(PROJECT_NAME, PROJECT_IDENTIFIER)
    if not project.intake_view:
        project = await plane.enable_intake(project.id)
    return project


async def _label_ids(plane: PlaneClient, project_id: str, names: Sequence[str]) -> dict[str, str]:
    """Plane's id of every label, created when missing (colour fixed by the label's rank, for determinism)."""
    ids = {label.name: label.id for label in await plane.labels(project_id)}
    for rank, name in enumerate(sorted(names)):
        if name not in ids:
            created = await plane.create_label(project_id, name, LABEL_COLORS[rank % len(LABEL_COLORS)])
            ids[name] = created.id
    return ids


async def seed_plane(
    plane: PlaneClient,
    backlog: Sequence[BacklogItem],
    items: Sequence[FeedbackItem],
    dates: dict[str, datetime],
) -> list[Outcome]:
    project = await _project(plane)
    states = {s.name: s.id for s in await plane.states(project.id)}
    labels = await _label_ids(plane, project.id, sorted({name for b in backlog for name in b.labels}))

    # backlog: the work items the feedback is matched against and commented on
    present = {
        w.external_id: w.id
        for w in await plane.work_items(project.id)
        if w.external_source == EXTERNAL_SOURCE
    }
    plane_ids: dict[str, str] = {}
    created_backlog = 0
    for b in backlog:
        if b.id not in present:
            new = NewWorkItem(
                name=b.title,
                description_html=backlog_html(b),
                state=states[PLANE_STATES[b.state]],
                priority=b.priority,
                labels=[labels[name] for name in b.labels],
                external_source=EXTERNAL_SOURCE,
                external_id=b.id,
            )
            present[b.id] = (await plane.create_work_item(project.id, new)).id
            created_backlog += 1
        plane_ids[b.id] = present[b.id]

    # intake: pending tickets live only in the intake list, not in the work-item list
    tickets = on_channel(items, "intake", dates)
    in_intake = {
        i.issue_detail.external_id
        for i in await plane.intake_items(project.id)
        if i.issue_detail.external_source == EXTERNAL_SOURCE
    }
    new_tickets = [t for t in tickets if t.id not in in_intake and t.id not in present]
    for t in new_tickets:
        await plane.create_intake_item(
            project.id,
            _subject(t),
            relayed_html(_sender(t), dates[t.id], t.body),
            external_source=EXTERNAL_SOURCE,
            external_id=t.id,
        )

    # comments: under the backlog item they are about
    comments = on_channel(items, "comment", dates)
    by_item: dict[str, list[FeedbackItem]] = defaultdict(list)
    for c in comments:
        if c.comment_on is None or c.comment_on not in plane_ids:
            raise ValueError(f"{c.id}: a comment needs a backlog item, got {c.comment_on!r}")
        by_item[c.comment_on].append(c)
    created_comments = 0
    for backlog_id, group in sorted(by_item.items()):
        on_plane = {
            c.external_id for c in await plane.comments(project.id, plane_ids[backlog_id]) if c.external_id
        }
        for c in group:
            if c.id not in on_plane:
                await plane.create_comment(
                    project.id,
                    plane_ids[backlog_id],
                    relayed_html(_sender(c), dates[c.id], c.body),
                    external_source=EXTERNAL_SOURCE,
                    external_id=c.id,
                )
                created_comments += 1

    return [
        Outcome("plane backlog", created_backlog, len(backlog) - created_backlog),
        Outcome("plane intake", len(new_tickets), len(tickets) - len(new_tickets)),
        Outcome("plane comments", created_comments, len(comments) - created_comments),
    ]


# ── One target, shared by the command line and the console ─────────────────────────────────────────


# What a target that cannot be reached raises: reported for that target, the others still run.
SEED_ERRORS: tuple[type[Exception], ...] = (
    PlaneError,
    MailpitError,
    StorageError,
    SQLAlchemyError,
    DatabaseNotConfigured,
    smtplib.SMTPException,
    OSError,
)


@dataclass(frozen=True)
class Dataset:
    """The frozen dataset, dated for this run (rule 13): read once, then seeded target by target."""

    seed_dir: Path
    items: list[FeedbackItem]
    dates: dict[str, datetime]
    timezone: str

    @classmethod
    def load(cls, settings: Settings) -> "Dataset":
        seed_dir = settings.repo_dir / "seed"
        items = load_feedback(seed_dir)
        tz = ZoneInfo(settings.demo_timezone)
        return cls(seed_dir=seed_dir, items=items, dates=dated(items, now(settings), tz), timezone=tz.key)


async def seed_target(
    target: Target, settings: Settings, dataset: Dataset, storage: Storage
) -> list[Outcome]:
    """Seeds one target; raises one of `SEED_ERRORS` when it cannot be reached. `storage` is the caller's:
    the command line builds one from the settings, the API passes its active backend (the one ingest reads).
    The database engine is left open: the API shares it with every request, the command line closes it."""
    if target == "accounts":
        async with get_sessionmaker()() as session:
            return [await seed_accounts(session, account_rows(load_world(dataset.seed_dir / "world")))]
    if target == "storage":
        return [await seed_storage(storage, dataset.items, dataset.dates)]
    if target == "mailpit":
        async with MailpitClient.from_settings(settings) as mailpit:
            return [await seed_mailpit(mailpit, settings, dataset.items, dataset.dates)]
    backlog = load_world(dataset.seed_dir / "world").backlog
    async with PlaneClient.from_settings(settings) as plane:
        return await seed_plane(plane, backlog, dataset.items, dataset.dates)


# ── Command line ────────────────────────────────────────────────────────────────────────────────────


async def seed(targets: Sequence[Target], settings: Settings) -> int:
    """Seeds each target in turn; a failing target is reported and the others still run. 1 if any failed."""
    dataset = Dataset.load(settings)
    latest = max(dataset.dates.values())
    print(f"dataset: {len(dataset.items)} items, latest dated {latest:%Y-%m-%d %H:%M} ({dataset.timezone})")
    storage = Storage.from_settings(settings)
    failed = False
    try:
        for target in targets:
            started = clock_time.perf_counter()
            try:
                outcomes = await seed_target(target, settings, dataset, storage)
            except SEED_ERRORS as e:
                print(f"{target}: FAILED: {type(e).__name__}: {e}")
                failed = True
                continue
            elapsed = clock_time.perf_counter() - started
            for outcome in outcomes:
                print(f"{outcome} ({elapsed:.1f} s)")
    finally:
        await dispose_engine()  # this process's own engine (accounts), if it was built
    return 1 if failed else 0


def main(argv: Sequence[str]) -> int:
    unknown = [a for a in argv if a not in TARGETS]
    if unknown:
        print(f"unknown target(s) {unknown}; choose from {list(TARGETS)}")
        return 2
    chosen = [t for t in TARGETS if t in argv] or list(TARGETS)
    return asyncio.run(seed(chosen, get_settings()))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
