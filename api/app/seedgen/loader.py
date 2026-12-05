"""« Load accepted »: a batch's accepted items into the channels René ingests, as customers would send them.

Same doors as `make seed` and the simulator (ADR-046), nothing else:
- new accounts first, into our `account` table (as `make seed` writes the canon's: segment and MRR computed by
  code), so ingest matches their senders by domain and the in-app widget's account id is known;
- an e-mail over SMTP to the support inbox (Mailpit), with its past `Date` and a stable `Message-ID`
  (`gen-xxxx-01@<domain>`);
- a Plane Intake ticket, its sender and date on the relay line, tagged `external_source = cadenza-generated`,
  `external_id = GEN-…`;
- a Plane comment under the backlog item it is about (the seed's work item `BL-xx`), relayed and tagged the
  same way;
- an in-app drop, `drops/inapp/GEN-….json`, in the shape ingest reads (`InappDrop`).

Idempotent: accounts by id, e-mails by Message-ID, Plane items by external id, drops by key; what is in
place is counted as `already` and never written twice. Everything is read before the first write, so a
missing Plane project (no `make seed`) writes nothing. The PO then runs Ingest from the Runs page.

Dates (rule 13): an item is dated `days_ago` days before the demo clock's day, at its time, in the demo time
zone; `days_ago` ≥ 1, so nothing is in the future.
"""

import asyncio
import smtplib
from collections.abc import Callable, Sequence
from datetime import datetime, time, timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from app.connectors.mailpit import MailpitClient
from app.connectors.plane import PlaneClient
from app.connectors.relay import Sender, relayed_html
from app.core.storage import Storage
from app.graphs.ingest_normalize import INAPP_PREFIX, DropAccount, DropUser, InappDrop
from app.seed.load import EXTERNAL_SOURCE as SEED_SOURCE
from app.seedgen.batch import Batch, GenAccount, GenItem

EXTERNAL_SOURCE = "cadenza-generated"  # the seed's is `cadenza-seed`, the simulator's `cadenza-simulation`

Send = Callable[[str, int, Sequence[EmailMessage]], None]


class ProjectMissing(Exception):
    """The Plane project ingest reads does not exist: `make seed` has not run."""


class BacklogItemMissing(Exception):
    """A comment's backlog item is not in Plane: `make seed` has not run (or not to the end)."""


class AccountSink(Protocol):
    async def insert(self, rows: Sequence[dict[str, object]]) -> int:
        """Inserts the accounts not there yet; returns how many it created."""
        ...


class Count(BaseModel):
    written: int = 0
    already: int = 0


class LoadReport(BaseModel):
    batch: str
    accounts: Count
    email: Count
    intake: Count
    comment: Count
    inapp: Count
    loaded: list[str]  # the item ids now in their channel (written now or before)
    next: str = "Run Ingest from the Runs page: the loaded items are waiting in their channels."


def to_load(batch: Batch) -> list[GenItem]:
    """The accepted items, in id order."""
    return [i for i in batch.items if i.review.status == "accepted"]


def account_row(account: GenAccount) -> dict[str, object]:
    """What the `account` table holds, as `make seed` writes it for the canon (`app/seed/load.py`)."""
    return {
        "id": account.id,
        "name": account.name,
        "domain": account.domain,
        "segment": account.segment,
        "plan": account.plan,
        "mrr": account.mrr,
        "seats": account.seats,
    }


def written_at(item: GenItem, clock: datetime, tz: ZoneInfo) -> datetime:
    day = clock.astimezone(tz).date() - timedelta(days=item.days_ago)
    return datetime.combine(day, time.fromisoformat(item.time), tzinfo=tz)


def message_id(item: GenItem) -> str:
    """Stable, on the sender's domain; Mailpit reports it without the brackets."""
    return f"{item.id.lower()}@{item.author.email.rsplit('@', 1)[1]}"


def build_email(item: GenItem, sent_at: datetime, inbox: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = Address(item.author.name, addr_spec=item.author.email)
    message["To"] = inbox
    message["Subject"] = item.subject or ""
    message["Date"] = format_datetime(sent_at)
    message["Message-ID"] = f"<{message_id(item)}>"
    message.set_content(item.body)
    return message


def smtp_send(host: str, port: int, messages: Sequence[EmailMessage]) -> None:
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        for message in messages:
            smtp.send_message(message)


def drop_key(item: GenItem) -> str:
    return f"{INAPP_PREFIX}{item.id}.json"


def drop(item: GenItem, when: datetime) -> InappDrop:
    return InappDrop(
        id=item.id,
        submitted_at=when,
        account=DropAccount(id=item.account_id, name=item.account_name),
        user=DropUser(name=item.author.name, email=item.author.email),
        message=item.body,
    )


def _relayed(item: GenItem, when: datetime) -> str:
    return relayed_html(Sender(name=item.author.name, email=item.author.email), when, item.body)


async def load_batch(
    batch: Batch,
    *,
    accounts: AccountSink,
    plane: PlaneClient,
    mailpit: MailpitClient,
    storage: Storage,
    project_identifier: str,
    inbox: str,
    smtp: tuple[str, int],
    clock: datetime,
    tz: ZoneInfo,
    send: Send | None = None,
) -> LoadReport:
    """Writes the accepted items not in place yet (see the module doc); returns what it did, per channel."""
    items = to_load(batch)
    by_channel = {c: [i for i in items if i.channel == c] for c in ("email", "intake", "comment", "inapp")}

    # read everything first
    project = next((p for p in await plane.projects() if p.identifier == project_identifier), None)
    if project is None:
        raise ProjectMissing(f"no Plane project {project_identifier}: run `make seed` first")
    in_intake: set[str] = set()
    if by_channel["intake"]:
        in_intake = {
            i.issue_detail.external_id or ""
            for i in await plane.intake_items(project.id)
            if i.issue_detail.external_source == EXTERNAL_SOURCE
        }
    backlog: dict[str, str] = {}
    on_plane: dict[str, set[str]] = {}
    if by_channel["comment"]:
        backlog = {
            w.external_id: w.id
            for w in await plane.work_items(project.id)
            if w.external_source == SEED_SOURCE and w.external_id
        }
        for target in sorted({i.comment_on or "" for i in by_channel["comment"]}):
            if target not in backlog:
                raise BacklogItemMissing(f"backlog item {target!r} is not in Plane: run `make seed` first")
            on_plane[target] = {
                c.external_id for c in await plane.comments(project.id, backlog[target]) if c.external_id
            }
    sent_ids = {m.message_id for m in await mailpit.search(f"to:{inbox}")} if by_channel["email"] else set()
    in_storage = {o.key for o in await storage.list_objects(INAPP_PREFIX)} if by_channel["inapp"] else set()

    report = LoadReport(
        batch=batch.batch,
        accounts=Count(),
        email=Count(),
        intake=Count(),
        comment=Count(),
        inapp=Count(),
        loaded=[],
    )

    # accounts: before any item, so ingest can match every sender
    new = {i.account_id for i in items if i.new_account}
    rows = [account_row(a) for a in batch.accounts if a.id in new]
    if rows:
        created = await accounts.insert(rows)
        report.accounts = Count(written=created, already=len(rows) - created)

    emails = [i for i in by_channel["email"] if message_id(i) not in sent_ids]
    if emails:
        messages = [build_email(i, written_at(i, clock, tz), inbox) for i in emails]
        await asyncio.to_thread(send or smtp_send, smtp[0], smtp[1], messages)
    report.email = Count(written=len(emails), already=len(by_channel["email"]) - len(emails))

    for item in by_channel["intake"]:
        if item.id in in_intake:
            report.intake.already += 1
            continue
        await plane.create_intake_item(
            project.id,
            item.subject or "",
            _relayed(item, written_at(item, clock, tz)),
            external_source=EXTERNAL_SOURCE,
            external_id=item.id,
        )
        report.intake.written += 1

    for item in by_channel["comment"]:
        target = item.comment_on or ""
        if item.id in on_plane[target]:
            report.comment.already += 1
            continue
        await plane.create_comment(
            project.id,
            backlog[target],
            _relayed(item, written_at(item, clock, tz)),
            external_source=EXTERNAL_SOURCE,
            external_id=item.id,
        )
        report.comment.written += 1

    for item in by_channel["inapp"]:
        if drop_key(item) in in_storage:
            report.inapp.already += 1
            continue
        body = drop(item, written_at(item, clock, tz)).model_dump_json(indent=2)
        await storage.put(drop_key(item), body.encode(), content_type="application/json")
        report.inapp.written += 1

    report.loaded = [i.id for i in items]
    return report
