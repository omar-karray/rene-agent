"""The `ingest` graph (T3.2) on the real frozen dataset, put into in-memory sources by `make seed`'s own code.

Offline: Mailpit, Plane and the database are fakes, storage is a temporary directory.
"""

from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql

from app.connectors.plane import NewWorkItem, PlaneError, Project
from app.connectors.relay import Sender, relayed_html
from app.core.settings import Settings
from app.core.storage import LocalBackend, Storage, StorageError
from app.ingest.graph import FETCHES, GRAPH, IngestReport
from app.ingest.store import insert_feedback
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from app.stories.delivery.plane import EXTERNAL_SOURCE as RENE_SOURCE
from tests.ingest.support.graph import DATASET, NOW, PARIS, TOTAL, Sources, _sources
from tests.support.fakes import FakePlane

pytestmark = pytest.mark.anyio

EXPECTED_NEW = dict(Counter(i.channel for i in DATASET))
EMAILS, INTAKE, COMMENTS, INAPP = (EXPECTED_NEW[c] for c in ("email", "intake", "comment", "inapp"))
LAST_INAPP = max(i.id for i in DATASET if i.channel == "inapp")
INTERNAL_AUTHOR_ITEM = "FB-0228"  # a Cadenza sales rep relaying Groupe Hexalis' request


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── Fakes ───────────────────────────────────────────────────────────────────────────────────────────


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


# ── Fixtures: the dataset seeded into the fakes by `make seed`'s own functions ──────────────────────


@pytest.fixture(scope="module")
def items() -> list[FeedbackItem]:
    return load.load_feedback(default_seed_dir())


@pytest.fixture(scope="module")
def dates(items: list[FeedbackItem]) -> dict[str, datetime]:
    return load.dated(items, NOW, PARIS)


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


async def test_a_comment_under_an_item_rene_sent_is_never_read_as_feedback(sources: Sources) -> None:
    """LB.7: a bug (or a story) René sent carries his reference; what is said under it is never a feedback,
    even in a customer's words."""
    sent = await sources.plane.create_work_item(
        "p",
        NewWorkItem(name="Le PDF coupe le Gantt", external_source=RENE_SOURCE, external_id="bug-36"),
    )
    await sources.plane.create_comment("p", sent.id, "<p>Toujours coupé chez nous depuis la mise à jour.</p>")

    report = await sources.ingest()

    assert (report.channels["comment"].fetched, report.channels["comment"].new) == (COMMENTS, COMMENTS)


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
