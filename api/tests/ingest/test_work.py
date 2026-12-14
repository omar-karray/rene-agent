"""What the ingest graph tells the run work log (ADR-126): a feedback's history starts at its arrival, one row
per feedback a run brings in, and one per item it could not load. Keys, channels and codes, never the text."""

from datetime import datetime
from pathlib import Path

import pytest

from app.connectors.relay import Sender, relayed_html
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from tests.ingest.support.graph import NOW, PARIS, TOTAL, Sources, _sources
from tests.support.work import MemoryWorkSink

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def items() -> list[FeedbackItem]:
    return load.load_feedback(default_seed_dir())


@pytest.fixture(scope="module")
def dates(items: list[FeedbackItem]) -> dict[str, datetime]:
    return load.dated(items, NOW, PARIS)


@pytest.fixture
async def sources(items: list[FeedbackItem], dates: dict[str, datetime], tmp_path: Path) -> Sources:
    return await _sources(items, dates, tmp_path)


async def test_each_feedback_stored_is_told_once_with_its_channel_and_its_id(sources: Sources) -> None:
    sink = MemoryWorkSink()

    await sources.ingest(works=sink)

    saved = [r for r in sink.rows if r.step == "save_feedback"]
    assert len(saved) == TOTAL
    assert {(r.graph, r.kind, r.phase, r.draft) for r in saved} == {("ingest", "feedback", "end", None)}
    ids = sources.store.ids
    assert sorted(r.object_id for r in saved if r.object_id is not None) == sorted(ids.values())
    by_id = {feedback_id: key for key, feedback_id in ids.items()}
    assert all(r.outcome == {"channel": by_id[r.object_id][0], "new": True} for r in saved if r.object_id)


async def test_a_rerun_tells_nothing_of_the_feedback_already_stored(sources: Sources) -> None:
    await sources.ingest()
    sink = MemoryWorkSink()

    await sources.ingest(works=sink)

    assert sink.rows == []


async def test_a_message_repeating_a_stored_one_is_told_as_known_under_the_stored_id(
    sources: Sources,
    items: list[FeedbackItem],
    dates: dict[str, datetime],
) -> None:
    """Support forwards a customer's mail to the intake queue: same sender, same words, a day later."""
    await sources.ingest()
    mail = next(i for i in items if i.channel == "email")
    forwarded = relayed_html(
        Sender(name=mail.author.name, email=mail.author.email), dates[mail.id], mail.body
    )
    await sources.plane.create_intake_item("p", f"TR: {mail.subject}", forwarded)
    sink = MemoryWorkSink()

    await sources.ingest(works=sink)

    mail_id = next(
        i for key, i in sources.store.ids.items() if sources.dataset_id(sources.store.rows[key]) == mail.id
    )
    assert sink.told() == [("save_feedback", "feedback", mail_id, "end", {"channel": "intake", "new": False})]


async def test_an_item_that_cannot_be_loaded_fails_under_its_source_key(sources: Sources) -> None:
    (sources.root / "drops" / "inapp" / "FB-9999.json").write_text("{not json", encoding="utf-8")
    sink = MemoryWorkSink()

    await sources.ingest(works=sink)

    failed = [r for r in sink.rows if r.phase == "fail"]
    assert [(r.step, r.kind, r.object_id, r.draft, r.outcome) for r in failed] == [
        (
            "fetch_storage_drops",
            "feedback",
            None,
            "drops/inapp/FB-9999.json",
            {"channel": "inapp", "reason": "unloadable", "error": "ValidationError"},
        )
    ]


async def test_the_log_is_written_in_a_few_inserts_and_holds_no_customer_text(sources: Sources) -> None:
    sink = MemoryWorkSink()

    await sources.ingest(works=sink)

    assert len(sink.batches) <= 3
    assert {key for r in sink.rows for key in r.outcome} == {"channel", "new"}
