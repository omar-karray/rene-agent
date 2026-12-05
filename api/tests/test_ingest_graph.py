"""The `ingest` graph (T3.2) on the real frozen dataset, put into in-memory sources by `make seed`'s own code.

Offline: Mailpit, Plane and the database are fakes, storage is a temporary directory.
"""

from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.dialects import postgresql

from app.connectors.mailpit import Mail, MailpitClient, MailpitError, MailSummary, support_query
from app.connectors.plane import PlaneError, Project
from app.connectors.relay import Sender, relayed_html
from app.core.settings import Settings
from app.core.storage import LocalBackend, Storage, StorageError
from app.graphs.ingest import FETCHES, GRAPH, IngestContext, IngestReport, run_ingest
from app.graphs.ingest_normalize import NewFeedback
from app.graphs.ingest_store import FeedbackKey, Relayed, Unattributed, insert_feedback
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from app.seed.world import load_world
from tests.fakes import FakePlane

pytestmark = pytest.mark.anyio

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 12, 10, 23, 0, tzinfo=PARIS)  # the demo clock: after the dataset's last item
INBOX = "support@cadenza.test"
# Counts come from the frozen dataset itself (316 items since wave 2), so adding a wave changes no test.
DATASET = load.load_feedback(default_seed_dir())
EXPECTED_NEW = dict(Counter(i.channel for i in DATASET))
TOTAL = len(DATASET)
EMAILS, INTAKE, COMMENTS, INAPP = (EXPECTED_NEW[c] for c in ("email", "intake", "comment", "inapp"))
LAST_INAPP = max(i.id for i in DATASET if i.channel == "inapp")
INTERNAL_AUTHOR_ITEM = "FB-0228"  # a Cadenza sales rep relaying Groupe Hexalis' request


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── Fakes ───────────────────────────────────────────────────────────────────────────────────────────


class FakeMailpit(MailpitClient):
    def __init__(self, mails: Sequence[Mail]) -> None:
        super().__init__("http://mailpit.test")
        self.mails = {m.id: m for m in mails}
        self.down = False
        self.downloads = 0

    async def search(self, query: str) -> list[MailSummary]:
        if self.down:
            raise MailpitError("GET /search: ConnectError")
        assert query == support_query(INBOX)
        return [
            MailSummary.model_validate(m.model_dump(by_alias=True) | {"Created": NOW})
            for m in self.mails.values()
        ]

    async def message(self, mail_id: str) -> Mail:
        self.downloads += 1
        return self.mails[mail_id]


class FlakyPlane(FakePlane):
    down = False

    async def projects(self) -> list[Project]:
        if self.down:
            raise PlaneError("GET /projects/: ConnectTimeout")
        return await super().projects()


class ArchiveDown(LocalBackend):
    """Drops can be read, nothing can be written (a full disk, a read-only bucket)."""

    def put(self, key: str, data: bytes, content_type: str) -> None:
        raise StorageError(f"AccessDenied on {key!r}")


@dataclass
class FakeStore:
    """The `IngestStore` protocol in memory, with the database's unique `(channel, source_ref)`."""

    domains: dict[str, str]
    names: dict[str, str] = field(default_factory=dict)
    rows: dict[FeedbackKey, NewFeedback] = field(default_factory=dict)
    internal: set[FeedbackKey] = field(default_factory=set)  # `feedback.internal_author`
    runs: dict[int, dict[str, Any]] = field(default_factory=dict)

    async def account_domains(self) -> dict[str, str]:
        return dict(self.domains)

    async def account_names(self) -> dict[str, str]:
        return dict(self.names)

    async def unattributed(self) -> list[Unattributed]:
        return [
            Unattributed(key=key, author=row.author, text=row.raw_text)
            for key, row in self.rows.items()
            if row.account_id is None and key not in self.internal
        ]

    async def mark_relayed(self, marks: Sequence[Relayed]) -> None:
        for mark in marks:
            if self.rows[mark.key].account_id is None:  # never overrides an account a source vouched for
                self.internal.add(mark.key)
                self.rows[mark.key] = self.rows[mark.key].model_copy(update={"account_id": mark.account_id})

    async def known_keys(self) -> set[FeedbackKey]:
        return set(self.rows)

    async def known_hashes(self, hashes: Collection[str]) -> set[str]:
        return {r.content_hash for r in self.rows.values()} & set(hashes)

    async def insert(self, rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        new = {(r.channel, r.source_ref): r for r in rows if (r.channel, r.source_ref) not in self.rows}
        self.rows |= new
        return set(new)

    async def start_run(self, graph: str) -> int:
        run_id = len(self.runs) + 1
        self.runs[run_id] = {"graph": graph, "finished": False, "stats": {}}
        return run_id

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id] |= {"finished": True, "stats": stats}

    def row(self, channel: str, source_ref: str) -> NewFeedback:
        return self.rows[(channel, source_ref)]


@dataclass
class Sources:
    mailpit: FakeMailpit
    plane: FakePlane
    storage: Storage
    store: FakeStore
    root: Path

    def context(self) -> IngestContext:
        return IngestContext(
            mailpit=self.mailpit,
            plane=self.plane,
            storage=self.storage,
            store=self.store,
            clock=lambda: NOW,
            support_inbox=INBOX,
            plane_project=load.PROJECT_IDENTIFIER,
        )

    async def ingest(self) -> IngestReport:
        return await run_ingest(self.context())

    def dataset_id(self, row: NewFeedback) -> str:
        """The dataset item a stored row came from (FB-xxxx), through each channel's own id."""
        if row.channel == "email":
            return row.source_ref.split("@")[0].upper()  # load.message_id: fb-xxxx@sender-domain
        if row.channel == "intake":
            return next(i.issue_detail.external_id or "" for i in self.plane.intake if i.id == row.source_ref)
        if row.channel == "comment":
            return next(c.external_id or "" for c in self.plane.comment_list if c.id == row.source_ref)
        return row.source_ref


def _mail(item: FeedbackItem, sent_at: datetime) -> Mail:
    """The mail as Mailpit serves it once `make seed` sent it over SMTP."""
    return Mail.model_validate(
        {
            "ID": f"mp-{item.id}",
            "MessageID": load.message_id(item),
            "From": {"Name": item.author.name, "Address": item.author.email},
            "To": [{"Address": INBOX}],
            "Subject": item.subject,
            "Date": sent_at,
            "Text": item.body,
            "Tags": [],
        }
    )


# ── Fixtures: the dataset seeded into the fakes by `make seed`'s own functions ──────────────────────


@pytest.fixture(scope="module")
def items() -> list[FeedbackItem]:
    return load.load_feedback(default_seed_dir())


@pytest.fixture(scope="module")
def dates(items: list[FeedbackItem]) -> dict[str, datetime]:
    return load.dated(items, NOW, PARIS)


async def _sources(
    items: list[FeedbackItem], dates: dict[str, datetime], root: Path, plane: FakePlane | None = None
) -> Sources:
    world = load_world(default_seed_dir() / "world")
    storage = Storage({"local": LocalBackend(root)}, active="local")
    await load.seed_storage(storage, items, dates)
    plane = plane or FakePlane()
    await load.seed_plane(plane, world.backlog, items, dates)
    mails = [_mail(i, dates[i.id]) for i in load.on_channel(items, "email", dates)]
    accounts = load.account_rows(world)
    domains = {str(r["id"]): str(r["domain"]) for r in accounts}
    names = {str(r["id"]): str(r["name"]) for r in accounts}
    return Sources(FakeMailpit(mails), plane, storage, FakeStore(domains, names), root)


@pytest.fixture
async def sources(items: list[FeedbackItem], dates: dict[str, datetime], tmp_path: Path) -> Sources:
    return await _sources(items, dates, tmp_path)


def _new(report: IngestReport) -> dict[str, int]:
    return {channel: stats.new for channel, stats in report.channels.items()}


def _balanced(report: IngestReport) -> bool:
    return all(s.fetched == s.new + s.skipped + s.failed for s in [*report.channels.values(), report.total])


# ── A first run, then a re-run ──────────────────────────────────────────────────────────────────────


async def test_first_run_stores_every_feedback_of_the_four_channels(sources: Sources) -> None:
    report = await sources.ingest()

    assert _new(report) == EXPECTED_NEW
    assert report.total.new == len(sources.store.rows) == TOTAL
    assert report.total.error is None and _balanced(report)


async def test_a_rerun_inserts_nothing_and_downloads_no_mail_again(sources: Sources) -> None:
    await sources.ingest()
    downloads = sources.mailpit.downloads

    again = await sources.ingest()

    assert again.total.new == 0
    assert {c: (s.fetched, s.skipped) for c, s in again.channels.items()} == {
        c: (n, n) for c, n in EXPECTED_NEW.items()
    }
    assert sources.mailpit.downloads == downloads == EMAILS


async def test_each_run_is_recorded_with_its_stats(sources: Sources) -> None:
    report = await sources.ingest()

    run = sources.store.runs[report.run_id]
    assert (run["graph"], run["finished"]) == ("ingest", True)  # times: the database's now(), app/db/runs.py
    steps = {s["node"]: s for s in run["stats"]["steps"]}  # the recorder (TC.3)
    assert set(steps) == {
        *FETCHES,
        "normalize_messages",
        "drop_duplicates",
        "save_feedback",
        "attribute_relayed",
        "archive_payloads",
    }
    assert all(s["runs"] == 1 and s["llm_calls"] == 0 for s in steps.values())  # no model in ingest
    assert run["stats"]["channels"]["email"] == {
        "fetched": EMAILS,
        "new": EMAILS,
        "skipped": 0,
        "failed": 0,
        "archived": EMAILS,
    }
    assert run["stats"]["total"]["new"] == TOTAL


# ── Normalisation on the real data ──────────────────────────────────────────────────────────────────


async def test_plane_feedback_is_dated_by_its_relay_line_not_by_plane(
    sources: Sources, dates: dict[str, datetime]
) -> None:
    await sources.ingest()
    ticket = sources.plane.intake[0]

    row = sources.store.row("intake", ticket.id)
    assert row.received_at == dates[ticket.issue_detail.external_id or ""]
    assert row.received_at != ticket.created_at  # when the fake Plane stored it


async def test_every_item_gets_the_account_of_the_canon_and_only_the_sales_e_mail_is_staff(
    sources: Sources, items: list[FeedbackItem]
) -> None:
    """Customers by their domain; the sales rep's e-mail (signal #8) by the one account it names (ADR-040)."""
    await sources.ingest()
    account_of = {i.id: i.account_id for i in items}  # the canon's truth
    matched = {sources.dataset_id(r): r.account_id for r in sources.store.rows.values()}
    staff = {sources.dataset_id(sources.store.rows[key]) for key in sources.store.internal}

    assert matched == account_of
    assert matched[INTERNAL_AUTHOR_ITEM] == "ACC-01"  # julien.mercier@cadenza.test, naming Groupe Hexalis
    assert staff == {INTERNAL_AUTHOR_ITEM} == {i.id for i in items if i.author.internal}


async def test_a_relayed_message_is_linked_once_and_a_second_run_has_nothing_to_do(sources: Sources) -> None:
    assert (await sources.ingest()).relayed == 1
    [staff] = sources.store.internal
    assert await sources.store.unattributed() == []  # every row has an account, or is marked staff

    assert (await sources.ingest()).relayed == 0
    assert sources.store.internal == {staff}
    assert sources.store.rows[staff].account_id == "ACC-01"


async def test_a_staff_message_naming_no_single_account_is_marked_but_linked_to_none(
    sources: Sources,
) -> None:
    """The safe failure: unlinked, still listed to the PO, and not read again on the next run."""
    await sources.ingest()
    [staff] = sources.store.internal
    sources.store.internal.clear()
    row = sources.store.rows[staff]
    sources.store.rows[staff] = row.model_copy(
        update={"account_id": None, "raw_text": "Un grand compte demande Teams, c'est urgent."}
    )

    await sources.ingest()
    assert sources.store.internal == {staff}
    assert sources.store.rows[staff].account_id is None


# ── Failures stay local ─────────────────────────────────────────────────────────────────────────────


async def test_plane_down_loses_neither_the_other_channels_nor_the_next_run(
    items: list[FeedbackItem], dates: dict[str, datetime], tmp_path: Path
) -> None:
    plane = FlakyPlane()
    sources = await _sources(items, dates, tmp_path, plane)
    plane.down = True

    down = await sources.ingest()

    assert _new(down) == {"email": EMAILS, "intake": 0, "comment": 0, "inapp": INAPP}
    assert down.channels["intake"].error == "PlaneError: GET /projects/: ConnectTimeout"
    assert down.channels["comment"].error and down.channels["email"].error is None

    plane.down = False  # back up: the next run catches up
    assert _new(await sources.ingest()) == {"email": 0, "intake": INTAKE, "comment": COMMENTS, "inapp": 0}


async def test_mailpit_down_is_reported_on_its_channel(sources: Sources) -> None:
    sources.mailpit.down = True

    report = await sources.ingest()

    assert report.channels["email"].error == "MailpitError: GET /search: ConnectError"
    assert report.total.new == TOTAL - EMAILS


async def test_an_unreadable_drop_fails_alone(sources: Sources) -> None:
    (sources.root / "drops" / "inapp" / "FB-9999.json").write_text("{not json", encoding="utf-8")

    report = await sources.ingest()

    assert (report.channels["inapp"].fetched, report.channels["inapp"].failed) == (INAPP + 1, 1)
    assert report.channels["inapp"].new == INAPP and _balanced(report)


async def test_the_raw_payload_of_each_new_row_is_archived_under_the_ingest_day(sources: Sources) -> None:
    report = await sources.ingest()

    archived = list((sources.root / "raw").rglob("*.json"))
    assert report.total.archived == len(archived) == TOTAL
    assert {p.parent.relative_to(sources.root).as_posix() for p in archived} == {
        f"raw/{channel}/2026-12-10" for channel in EXPECTED_NEW
    }
    drop = sources.root / "raw" / "inapp" / "2026-12-10" / f"{LAST_INAPP}.json"
    assert '"message"' in drop.read_text(encoding="utf-8")


async def test_an_archive_failure_never_blocks_ingestion(sources: Sources) -> None:
    sources.storage = Storage({"local": ArchiveDown(sources.root)}, active="local")

    report = await sources.ingest()

    assert (report.total.new, report.total.archived, report.total.error) == (TOTAL, 0, None)


# ── Skips: team comments and duplicates ─────────────────────────────────────────────────────────────


async def test_a_comment_the_team_wrote_in_plane_is_skipped(sources: Sources) -> None:
    work_item = sources.plane.items[0].id
    await sources.plane.create_comment(
        "p", work_item, "<p>Vu avec l'équipe, on regarde au prochain sprint.</p>"
    )

    report = await sources.ingest()

    assert (report.channels["comment"].fetched, report.channels["comment"].skipped) == (COMMENTS + 1, 1)
    assert report.channels["comment"].new == COMMENTS


async def test_a_mail_relayed_into_plane_is_stored_once_as_the_mail(
    sources: Sources, items: list[FeedbackItem], dates: dict[str, datetime]
) -> None:
    """Support forwards a customer's mail to the intake queue: same sender, same words, a day later."""
    mail = next(i for i in items if i.channel == "email")
    forwarded = relayed_html(
        Sender(name=mail.author.name, email=mail.author.email), dates[mail.id], mail.body
    )
    await sources.plane.create_intake_item("p", f"TR: {mail.subject}", forwarded)

    report = await sources.ingest()

    assert (report.channels["intake"].fetched, report.channels["intake"].skipped) == (INTAKE + 1, 1)
    assert report.channels["email"].new == EMAILS and sources.store.row("email", load.message_id(mail))


# ── Shape ───────────────────────────────────────────────────────────────────────────────────────────


def test_the_four_fetches_start_together_and_join_before_normalize() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}

    assert {target for source, target in edges if source == "__start__"} == set(FETCHES)
    assert {source for source, target in edges if target == "normalize_messages"} == set(FETCHES)
    assert {
        ("normalize_messages", "drop_duplicates"),
        ("drop_duplicates", "save_feedback"),
        ("save_feedback", "attribute_relayed"),
        ("attribute_relayed", "archive_payloads"),
    } <= edges


def test_the_insert_ignores_rows_already_stored_and_returns_the_new_keys() -> None:
    sql = str(
        insert_feedback([{"channel": "email", "source_ref": "x"}]).compile(dialect=postgresql.dialect())
    )
    assert sql.endswith(
        "ON CONFLICT (channel, source_ref) DO NOTHING RETURNING feedback.channel, feedback.source_ref"
    )


def test_ingest_reads_the_project_the_seed_creates() -> None:
    assert Settings().plane_project == load.PROJECT_IDENTIFIER
