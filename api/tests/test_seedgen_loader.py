"""« Load accepted » (TC.7): a reviewed batch into the channels, through the seed's and the simulator's doors.

The writer runs on the in-memory Plane and Mailpit of the seed tests; ingest then reads what it wrote like any
other feedback. Offline.
"""

from collections.abc import Sequence
from datetime import datetime
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.connectors.plane import NewWorkItem, Project
from app.connectors.relay import parse_relayed
from app.core.storage import LocalBackend, Storage
from app.ingest.normalize import AccountDirectory, InappDrop, from_drop
from app.seed import load as seed_load
from app.seedgen.batch import Batch, GenItem
from app.seedgen.loader import (
    EXTERNAL_SOURCE,
    BacklogItemMissing,
    LoadReport,
    ProjectMissing,
    drop_key,
    load_batch,
    message_id,
    written_at,
)
from tests.fakes import FakePlane
from tests.seedgen_fakes import batch, item
from tests.test_seed_load import FakeMailpit

pytestmark = pytest.mark.anyio
PARIS = ZoneInfo("Europe/Paris")
CLOCK = datetime(2026, 12, 4, 9, 0, tzinfo=PARIS)  # the golden state's DEMO_NOW
INBOX = "support@cadenza.test"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class Accounts:
    def __init__(self) -> None:
        self.rows: dict[object, dict[str, object]] = {}

    async def insert(self, rows: Sequence[dict[str, object]]) -> int:
        new = [r for r in rows if r["id"] not in self.rows]
        self.rows.update({r["id"]: r for r in new})
        return len(new)

    async def ids_by_domain(self) -> dict[str, str]:
        return {str(r["domain"]).lower(): str(i) for i, r in self.rows.items()}


class Tools:
    """The four doors and what went through them."""

    def __init__(self, root: Path, *, project: bool = True) -> None:
        self.plane = FakePlane()
        self.mailpit = FakeMailpit()
        self.storage = Storage({"local": LocalBackend(root)}, active="local")
        self.accounts = Accounts()
        self.sent: list[EmailMessage] = []
        self.root = root
        if project:
            self.plane.project = Project(id="p", identifier="CAD", name="Cadenza")
            seeded = NewWorkItem(
                name="Limites WIP", external_source=seed_load.EXTERNAL_SOURCE, external_id="BL-03"
            )
            self.plane.items.append(
                self.plane._work_item(
                    seeded.name, "<p></p>", **seeded.model_dump(exclude={"name", "description_html"})
                )
            )

    def send(self, host: str, port: int, messages: Sequence[EmailMessage]) -> None:
        self.sent.extend(messages)
        self.mailpit.ids.extend(m["Message-ID"].strip("<>") for m in messages)

    async def load(self, b: Batch) -> LoadReport:
        return await load_batch(
            b,
            accounts=self.accounts,
            plane=self.plane,
            mailpit=self.mailpit,
            storage=self.storage,
            project_identifier="CAD",
            inbox=INBOX,
            smtp=("mailpit", 1025),
            clock=CLOCK,
            tz=PARIS,
            send=self.send,
        )


def accepted(gen: GenItem) -> GenItem:
    gen.review.status = "accepted"
    return gen


def four_channels() -> Batch:
    return batch(
        [
            accepted(item(1, "email")),
            accepted(item(2, "intake")),
            accepted(item(3, "comment", subject=None, comment_on="BL-03", comment_on_title="Limites WIP")),
            accepted(item(4, "inapp", subject=None)),
            item(5, "intake"),  # pending: never loaded
            item(6, "inapp", subject=None, review={"status": "rejected"}),
        ]
    )


async def test_accepted_items_go_into_their_channels_once(tmp_path: Path) -> None:
    tools, b = Tools(tmp_path), four_channels()
    first = await tools.load(b)
    calls = tools.plane.calls
    again = await tools.load(b)

    assert (first.accounts.written, first.email.written, first.intake.written) == (1, 1, 1)
    assert (first.comment.written, first.inapp.written) == (1, 1)
    assert first.loaded == ["GEN-AB12-01", "GEN-AB12-02", "GEN-AB12-03", "GEN-AB12-04"]
    assert "Run Ingest" in first.next
    assert (again.accounts.already, again.email.already, again.intake.already) == (1, 1, 1)
    assert (again.comment.already, again.inapp.already) == (1, 1)
    assert sum(c.written for c in (again.email, again.intake, again.comment, again.inapp)) == 0
    assert tools.plane.calls == calls and len(tools.sent) == 1  # a second load writes nothing


async def test_each_channel_reads_back_as_ingest_expects(tmp_path: Path) -> None:
    tools, b = Tools(tmp_path), four_channels()
    await tools.load(b)
    email, ticket, comment, widget = (b.items[i] for i in range(4))

    [mail] = tools.sent
    assert mail["Message-ID"] == f"<{message_id(email)}>" == "<gen-ab12-01@brumelis.test>"
    assert parsedate_to_datetime(mail["Date"]) == written_at(email, CLOCK, PARIS) < CLOCK
    assert mail["To"] == INBOX and mail["Subject"] == email.subject

    [intake] = tools.plane.intake
    detail = intake.issue_detail
    assert (detail.external_source, detail.external_id, detail.name) == (
        EXTERNAL_SOURCE,
        ticket.id,
        ticket.subject,
    )
    relayed = parse_relayed(detail.description_html or "")
    assert relayed.sender and relayed.sender.email == ticket.author.email and relayed.text == ticket.body

    [note] = tools.plane.comment_list
    assert note.issue == tools.plane.items[0].id and note.external_id == comment.id  # under BL-03

    raw = (tmp_path / drop_key(widget)).read_bytes()
    directory = AccountDirectory({row_id: str(row["domain"]) for row_id, row in tools.accounts.rows.items()})
    row = from_drop(InappDrop.model_validate_json(raw), directory)
    assert (row.source_ref, row.account_id, row.raw_text) == (widget.id, "ACC-57", widget.body)
    assert tools.accounts.rows["ACC-57"] == {  # the batch's GACC-AB12-1, its real id at load (ADR-076)
        "id": "ACC-57",
        "name": "Brumelis",
        "domain": "brumelis.test",
        "segment": "smb",
        "plan": "team",
        "mrr": 72,
        "seats": 8,
    }


async def test_the_report_names_each_written_item_by_its_channel_s_own_id(tmp_path: Path) -> None:
    """`refs`: ingest's `source_ref` for each item written now (Flux's sample finds its feedback by it); not
    in the console's report."""
    tools, b = Tools(tmp_path), four_channels()
    first = await tools.load(b)
    [intake], [note] = tools.plane.intake, tools.plane.comment_list
    assert first.refs == {
        "GEN-AB12-01": "gen-ab12-01@brumelis.test",
        "GEN-AB12-02": intake.id,
        "GEN-AB12-03": note.id,
        "GEN-AB12-04": "GEN-AB12-04",
    }
    assert "refs" not in first.model_dump()
    assert (await tools.load(b)).refs == {}  # nothing written the second time


async def test_nothing_is_written_without_the_seeded_plane_project(tmp_path: Path) -> None:
    tools = Tools(tmp_path, project=False)
    with pytest.raises(ProjectMissing):
        await tools.load(four_channels())
    assert tools.accounts.rows == {} and tools.sent == [] and await tools.storage.list_objects("") == []


async def test_a_comment_needs_its_backlog_item_in_plane(tmp_path: Path) -> None:
    tools = Tools(tmp_path)
    b = batch([accepted(item(1, "comment", subject=None, comment_on="BL-99"))])
    with pytest.raises(BacklogItemMissing):
        await tools.load(b)
    assert tools.accounts.rows == {}
