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

Account ids (ADR-076): a batch names its new accounts `GACC-<TAG>-n` (unique among batches, written before
anything is loaded); at load each gets its real id in René's table, `ACC-<n>` from ACC-57 on (the canon's
ids come first), or the id its e-mail domain already has (a batch loaded before), so its key never collides
with a canon account's (`GACC-98BA-1` rendered `ACC-01`). The report says which ids were renamed, and the
batch file is written back with them (`with_account_ids`).

Idempotent: accounts by id (and by domain for their ids), e-mails by Message-ID, Plane items by external
id, drops by key; what is in place is counted as `already` and never written twice. Everything is read before
the first write, so a missing Plane project (no `make seed`) writes nothing. The PO then runs Ingest from the
Runs page.

Dates (rule 13): an item is dated `days_ago` days before the demo clock's day, at its time, in the demo time
zone; `days_ago` ≥ 1, so nothing is in the future.
"""

import asyncio
import smtplib
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, time, timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.connectors.mailpit import MailpitClient
from app.connectors.plane import PlaneClient
from app.connectors.relay import Sender, relayed_html
from app.core.storage import Storage
from app.domain.keys import FIRST_GENERATED_ACCOUNT, account_number, format_key
from app.ingest.normalize import INAPP_PREFIX, DropAccount, DropUser, InappDrop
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

    async def ids_by_domain(self) -> dict[str, str]:
        """Every account's e-mail domain (lower case) → its id (ACC-05), as the `account` table holds them."""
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
    renamed: dict[str, str] = {}  # a new account's batch id → its id in René's table (ADR-076)
    # Each item written now → its channel's own id, ingest's `source_ref` (the Message-ID, Plane's intake or
    # comment id, the drop's id): how the caller finds the feedback ingest makes of it (Flux's sample,
    # `sample.py`). For the caller only: not in the console's report.
    refs: dict[str, str] = Field(default_factory=dict, exclude=True)
    next: str = "Run Ingest from the Runs page: the loaded items are waiting in their channels."


def to_load(batch: Batch) -> list[GenItem]:
    """The accepted items, in id order."""
    return [i for i in batch.items if i.review.status == "accepted"]


def account_ids(accounts: Sequence[GenAccount], existing: Mapping[str, str]) -> dict[str, str]:
    """Each account's id in René's table (ADR-076): the id its domain already has, else the next free
    `ACC-<n>`, from `FIRST_GENERATED_ACCOUNT` and past every account key in use, in the batch's order. Pure,
    deterministic: the same table and batch give the same ids."""
    numbers = [n for i in existing.values() if (n := account_number(i)) is not None]
    following = max([FIRST_GENERATED_ACCOUNT - 1, *numbers]) + 1
    ids: dict[str, str] = {}
    for account in accounts:
        if (known := existing.get(account.domain.lower())) is not None:
            ids[account.id] = known
        else:
            ids[account.id] = format_key("account", following)
            following += 1
    return ids


def with_account_ids(batch: Batch, ids: Mapping[str, str]) -> Batch:
    """The batch with these accounts renamed everywhere it names them (its accounts, its items, their
    labels): what the batch file says once they are loaded."""
    if not ids:
        return batch

    def named(account_id: str) -> str:
        return ids.get(account_id, account_id)

    return batch.model_copy(
        update={
            "accounts": [a.model_copy(update={"id": named(a.id)}) for a in batch.accounts],
            "items": [
                i.model_copy(
                    update={
                        "account_id": named(i.account_id),
                        "labels": i.labels.model_copy(update={"account_id": named(i.labels.account_id)}),
                    }
                )
                for i in batch.items
            ],
        }
    )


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
        account=DropAccount(id=item.account_id, name=item.account_name) if item.account_id else None,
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
    """Writes the accepted items not in place yet (see the module doc); returns what it did, per channel, and
    the accounts it gave a real id (`renamed`: the caller writes the batch back with them)."""
    loading = {i.account_id for i in to_load(batch) if i.new_account}
    ids = account_ids([a for a in batch.accounts if a.id in loading], await accounts.ids_by_domain())
    renamed = {old: new for old, new in ids.items() if old != new}
    batch = with_account_ids(batch, renamed)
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
        renamed=renamed,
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
        report.refs.update({i.id: message_id(i) for i in emails})
    report.email = Count(written=len(emails), already=len(by_channel["email"]) - len(emails))

    for item in by_channel["intake"]:
        if item.id in in_intake:
            report.intake.already += 1
            continue
        intake = await plane.create_intake_item(
            project.id,
            item.subject or "",
            _relayed(item, written_at(item, clock, tz)),
            external_source=EXTERNAL_SOURCE,
            external_id=item.id,
        )
        report.refs[item.id] = intake.id
        report.intake.written += 1

    for item in by_channel["comment"]:
        target = item.comment_on or ""
        if item.id in on_plane[target]:
            report.comment.already += 1
            continue
        comment = await plane.create_comment(
            project.id,
            backlog[target],
            _relayed(item, written_at(item, clock, tz)),
            external_source=EXTERNAL_SOURCE,
            external_id=item.id,
        )
        report.refs[item.id] = comment.id
        report.comment.written += 1

    for item in by_channel["inapp"]:
        if drop_key(item) in in_storage:
            report.inapp.already += 1
            continue
        body = drop(item, written_at(item, clock, tz)).model_dump_json(indent=2)
        await storage.put(drop_key(item), body.encode(), content_type="application/json")
        report.refs[item.id] = item.id
        report.inapp.written += 1

    report.loaded = [i.id for i in items]
    return report
