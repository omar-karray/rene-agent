"""Helpers other test files import, first written for `tests/ingest/test_graph.py`."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.connectors.mailpit import Mail, MailpitClient, MailpitError, MailSummary, support_query
from app.core.storage import LocalBackend, Storage
from app.ingest.graph import IngestContext, IngestReport, run_ingest
from app.ingest.normalize import NewFeedback
from app.ingest.store import FeedbackKey, Relayed, Unattributed
from app.runtime.work import WorkSink
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from app.seed.world import load_world
from tests.support.fakes import FakePlane

PARIS = ZoneInfo("Europe/Paris")


NOW = datetime(2026, 12, 10, 23, 0, tzinfo=PARIS)  # the demo clock: after the dataset's last item


INBOX = "support@cadenza.test"


# Counts come from the frozen dataset itself (316 items since wave 2), so adding a wave changes no test.
DATASET = load.load_feedback(default_seed_dir())


TOTAL = len(DATASET)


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

    async def ids_of(self, rows: Sequence[NewFeedback]) -> dict[FeedbackKey, int]:
        ids = self.ids
        by_hash: dict[str, int] = {}
        for key, row in self.rows.items():
            by_hash.setdefault(row.content_hash, ids[key])
        found = {
            (r.channel, r.source_ref): ids.get((r.channel, r.source_ref), by_hash.get(r.content_hash))
            for r in rows
        }
        return {key: i for key, i in found.items() if i is not None}

    @property
    def ids(self) -> dict[FeedbackKey, int]:
        """Each stored row's id: its place in the insertion order, from 1, as a sequence would give."""
        return {key: i for i, key in enumerate(self.rows, start=1)}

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

    def context(self, works: WorkSink | None = None) -> IngestContext:
        return IngestContext(
            mailpit=self.mailpit,
            plane=self.plane,
            storage=self.storage,
            store=self.store,
            clock=lambda: NOW,
            support_inbox=INBOX,
            plane_project=load.PROJECT_IDENTIFIER,
            works=works,
        )

    async def ingest(self, works: WorkSink | None = None) -> IngestReport:
        return await run_ingest(self.context(works))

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
