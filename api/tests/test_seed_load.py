"""`make seed` (T2.3) on the real frozen dataset, against in-memory Plane, Mailpit and storage (offline)."""

import itertools
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from app.connectors import mailpit as mailpit_module
from app.connectors.mailpit import MailpitClient, MailSummary
from app.connectors.plane import (
    Comment,
    IntakeItem,
    Label,
    NewWorkItem,
    PlaneClient,
    Project,
    State,
    WorkItem,
)
from app.connectors.relay import parse_relayed
from app.core.settings import Settings
from app.core.storage import LocalBackend, Storage
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from app.seed.world import BacklogItem, load_world

pytestmark = pytest.mark.anyio

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 12, 10, 23, 0, tzinfo=PARIS)  # after the dataset's last item of the day (22:23)
GOLD_FIELDS = (
    "theme",
    "signal",
    "expected_outcome",
    "backlog_match",
    "facts",
    "flags",
    "sentiment",
    "urgency",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def items() -> list[FeedbackItem]:
    return load.load_feedback(default_seed_dir())


@pytest.fixture(scope="module")
def backlog() -> list[BacklogItem]:
    return load_world(default_seed_dir() / "world").backlog


@pytest.fixture(scope="module")
def dates(items: list[FeedbackItem]) -> dict[str, datetime]:
    return load.dated(items, NOW, PARIS)


def _no_gold_label(text: str) -> None:
    for word in ("expected_outcome", "match:BL-", "backlog_match", "theme_label", "suspicious_instruction"):
        assert word not in text


# ── Dates ───────────────────────────────────────────────────────────────────────────────────────────


def test_dates_follow_days_ago_at_local_time(items: list[FeedbackItem], dates: dict[str, datetime]) -> None:
    first = items[0]  # FB-0001: 56 days ago at 11:07
    assert dates[first.id] == datetime(2026, 10, 15, 11, 7, tzinfo=PARIS)
    assert max(dates.values()) <= NOW


def test_an_early_clock_steps_the_whole_dataset_back_one_day(items: list[FeedbackItem]) -> None:
    morning = NOW.replace(hour=9)  # the dataset has items "today" up to 22:23
    early, late = load.dated(items, morning, PARIS), load.dated(items, NOW, PARIS)
    assert max(early.values()) <= morning
    assert all(late[i] - early[i] == timedelta(days=1) for i in late)


def test_anchor_reads_the_clock_in_the_dataset_time_zone(items: list[FeedbackItem]) -> None:
    # 22:30 UTC is 23:30 in Paris: past the last item of the day, so no step back
    assert load.anchor_day(items, datetime(2026, 12, 10, 22, 30, tzinfo=UTC).astimezone(PARIS)).day == 10


def test_channels_are_listed_oldest_first(items: list[FeedbackItem], dates: dict[str, datetime]) -> None:
    emails = load.on_channel(items, "email", dates)
    assert len(emails) == 98
    assert [dates[e.id] for e in emails] == sorted(dates[e.id] for e in emails)


# ── Storage ─────────────────────────────────────────────────────────────────────────────────────────


async def test_storage_drops_each_inapp_comment_once(
    items: list[FeedbackItem], dates: dict[str, datetime], tmp_path: Path
) -> None:
    storage = Storage({"local": LocalBackend(tmp_path)}, active="local")
    first = await load.seed_storage(storage, items, dates)
    again = await load.seed_storage(storage, items, dates)

    assert (first.created, first.kept) == (51, 0)
    assert (again.created, again.kept) == (0, 51)
    drop = (tmp_path / "drops" / "inapp" / "FB-0273.json").read_text(encoding="utf-8")
    assert set(load.inapp_drop(items[-1], dates[items[-1].id])) == {
        "id",
        "submitted_at",
        "account",
        "user",
        "message",
    }
    _no_gold_label(drop)


# ── Mailpit ─────────────────────────────────────────────────────────────────────────────────────────


def test_email_carries_a_past_date_a_stable_id_and_no_label(
    items: list[FeedbackItem], dates: dict[str, datetime]
) -> None:
    item = items[0]
    raw = load.build_email(item, dates[item.id], "support@cadenza.test").as_bytes()
    parsed = message_from_bytes(raw, policy=policy.default)

    assert parsedate_to_datetime(parsed["Date"]) == dates[item.id]
    assert parsed["Message-ID"] == "<fb-0001@alveane-robotique.test>"
    assert parsed["From"].addresses[0].display_name == "Élodie Marchetti"
    assert parsed["Subject"] == item.subject
    _no_gold_label(raw.decode())


class FakeMailpit(MailpitClient):
    def __init__(self) -> None:
        super().__init__("http://mailpit.test")
        self.ids: list[str] = []

    async def search(self, query: str) -> list[MailSummary]:
        return [
            MailSummary.model_validate(
                {
                    "ID": str(n),
                    "MessageID": m,
                    "From": {"Address": "x@y.test"},
                    "To": [],
                    "Subject": "",
                    "Created": "2026-12-10T10:00:00Z",
                    "Tags": [],
                }
            )
            for n, m in enumerate(self.ids)
        ]


async def test_mailpit_sends_only_missing_mail(
    items: list[FeedbackItem], dates: dict[str, datetime], monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[EmailMessage] = []

    def fake_send(host: str, port: int, messages: Sequence[EmailMessage]) -> None:
        sent.extend(messages)
        mailpit.ids.extend(m["Message-ID"].strip("<>") for m in messages)

    monkeypatch.setattr(load, "_send", fake_send)
    mailpit = FakeMailpit()
    settings = Settings(smtp_host="mailpit", smtp_port=1025)

    first = await load.seed_mailpit(mailpit, settings, items, dates)
    again = await load.seed_mailpit(mailpit, settings, items, dates)

    assert (first.created, first.kept, again.created, again.kept) == (98, 0, 0, 98)
    assert {m["To"] for m in sent} == {"support@cadenza.test"}
    assert mailpit_module.support_query("support@cadenza.test").startswith("to:support@cadenza.test")


# ── Plane ───────────────────────────────────────────────────────────────────────────────────────────


class FakePlane(PlaneClient):
    """Plane in memory, keeping the behaviours T3.1 measured: pending intake is not in the work-item list."""

    def __init__(self) -> None:
        super().__init__("http://plane.test", "key", "cadenza")
        self._ids = (f"id-{n}" for n in itertools.count(1))
        self.project: Project | None = None
        self.state_list = [
            State(id=f"st-{name}", name=name, group="backlog")
            for name in ("Backlog", "Todo", "In Progress", "Done", "Cancelled")
        ]
        self.label_list: list[Label] = []
        self.items: list[WorkItem] = []
        self.intake: list[IntakeItem] = []
        self.comment_list: list[Comment] = []
        self.calls = 0

    def _work_item(self, name: str, html: str, **fields: Any) -> WorkItem:
        return WorkItem(
            id=next(self._ids),
            project="p",
            sequence_id=len(self.items) + len(self.intake) + 1,
            name=name,
            description_html=html,
            created_at=datetime(2026, 12, 10, tzinfo=UTC),
            **fields,
        )

    async def projects(self) -> list[Project]:
        return [self.project] if self.project else []

    async def create_project(self, name: str, identifier: str) -> Project:
        self.project = Project(id="p", identifier=identifier, name=name)
        return self.project

    async def enable_intake(self, project_id: str) -> Project:
        assert self.project
        self.project = self.project.model_copy(update={"intake_view": True})
        return self.project

    async def states(self, project_id: str) -> list[State]:
        return self.state_list

    async def labels(self, project_id: str) -> list[Label]:
        return list(self.label_list)

    async def create_label(self, project_id: str, name: str, color: str) -> Label:
        self.label_list.append(Label(id=next(self._ids), name=name))
        return self.label_list[-1]

    async def work_items(self, project_id: str) -> list[WorkItem]:
        return list(self.items)

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        self.calls += 1
        fields = item.model_dump(exclude={"name", "description_html"})
        self.items.append(self._work_item(item.name, item.description_html, **fields))
        return self.items[-1]

    async def intake_items(self, project_id: str) -> list[IntakeItem]:
        return list(self.intake)

    async def create_intake_item(
        self,
        project_id: str,
        name: str,
        description_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> IntakeItem:
        self.calls += 1
        detail = self._work_item(
            name, description_html, external_source=external_source, external_id=external_id
        )
        self.intake.append(
            IntakeItem(
                id=next(self._ids),
                issue=detail.id,
                status=-2,
                issue_detail=detail,
                created_at=detail.created_at,
            )
        )
        return self.intake[-1]

    async def comments(self, project_id: str, item_id: str) -> list[Comment]:
        return [c for c in self.comment_list if c.issue == item_id]

    async def create_comment(
        self,
        project_id: str,
        item_id: str,
        comment_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> Comment:
        self.calls += 1
        self.comment_list.append(
            Comment(
                id=next(self._ids),
                issue=item_id,
                comment_html=comment_html,
                external_source=external_source,
                external_id=external_id,
                created_at=datetime(2026, 12, 10, tzinfo=UTC),
            )
        )
        return self.comment_list[-1]


async def test_plane_seeds_backlog_intake_and_comments_then_nothing(
    items: list[FeedbackItem], backlog: list[BacklogItem], dates: dict[str, datetime]
) -> None:
    plane = FakePlane()
    first = await load.seed_plane(plane, backlog, items, dates)
    calls = plane.calls
    again = await load.seed_plane(plane, backlog, items, dates)

    assert [(o.created, o.kept) for o in first] == [(25, 0), (79, 0), (45, 0)]
    assert [(o.created, o.kept) for o in again] == [(0, 25), (0, 79), (0, 45)]
    assert plane.calls == calls  # the second run wrote nothing
    assert plane.project and plane.project.identifier == "CAD" and plane.project.intake_view


async def test_plane_items_carry_their_sender_and_no_gold_label(
    items: list[FeedbackItem], backlog: list[BacklogItem], dates: dict[str, datetime]
) -> None:
    plane = FakePlane()
    await load.seed_plane(plane, backlog, items, dates)
    by_id = {i.id: i for i in items}

    ticket = plane.intake[0].issue_detail
    source = by_id[ticket.external_id or ""]
    relayed = parse_relayed(ticket.description_html or "")
    assert relayed.sender and relayed.sender.email == source.author.email
    assert relayed.sent_at == dates[source.id]  # Plane cannot keep it; the relay line does
    assert relayed.text.split("\n\n")[0] == source.body.split("\n\n")[0].strip()
    for html in [i.issue_detail.description_html or "" for i in plane.intake] + [
        c.comment_html for c in plane.comment_list
    ]:
        _no_gold_label(html)


async def test_comments_sit_under_the_backlog_item_they_are_about(
    items: list[FeedbackItem], backlog: list[BacklogItem], dates: dict[str, datetime]
) -> None:
    plane = FakePlane()
    await load.seed_plane(plane, backlog, items, dates)
    item_of = {w.id: w.external_id for w in plane.items}
    by_id = {i.id: i for i in items}

    assert all(item_of[c.issue] == by_id[c.external_id or ""].comment_on for c in plane.comment_list)


def test_backlog_story_reads_as_a_po_wrote_it(backlog: list[BacklogItem]) -> None:
    html = load.backlog_html(backlog[0])  # BL-01, a reference story estimated 2 points
    assert html.startswith("<p><strong>En tant que</strong> cheffe de projet")
    assert "<li><strong>Étant donné</strong> une liste contenant des tâches" in html
    assert html.endswith("<p>Estimation : 2 points</p>")
