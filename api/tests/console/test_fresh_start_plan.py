"""The fresh start's plan (`app/console/fresh_start/plan.py`): its text per store, its refusals, the clock it
announces, the seed's ids read from the dataset, and a refused wipe that writes nothing."""

import re
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest

from app.connectors.plane import WorkItem
from app.console.fresh_start import Refused
from app.console.fresh_start import plan as plan_module
from app.console.fresh_start.plan import Snapshot, describe_clock, render_counts, render_plan, seed_refs
from app.console.fresh_start.plane import PlaneSelection
from app.console.fresh_start.stores import BackendSelection
from app.console.fresh_start.tables import KEPT, classify
from app.core.settings import Settings
from app.core.storage import StoredObject
from app.db.models import Base
from tests.support import paths

pytestmark = pytest.mark.anyio

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
LIVE = set(Base.metadata.tables) | {"alembic_version", "checkpoints", "checkpoint_blobs", "checkpoint_writes"}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def story_item() -> WorkItem:
    return WorkItem(
        id="w1",
        project="p1",
        sequence_id=41,
        name="Export Gantt en PDF",
        external_source="po-copilot",
        external_id="story-3",
        created_at=NOW,
    )


def snapshot(**changes: Any) -> Snapshot:
    tables = classify(LIVE, Base.metadata)
    rows = dict.fromkeys([*tables.kept, *tables.wiped], 0) | {"auth_account": 3, "feedback": 486, "story": 9}
    obj = StoredObject("drops/inapp/FB-0001.json", 10, NOW)
    values: dict[str, Any] = {
        "tables": tables,
        "rows": rows,
        "open_runs": [],
        "plane": PlaneSelection(
            project_id="p1",
            kept_items=(),
            deleted_items=(story_item(),),
            kept_tickets=(),
            deleted_tickets=(),
            kept_comments=67,
            deleted_comments=(),
            blocked=(),
        ),
        "plane_error": None,
        "mails": 170,
        "mail_error": None,
        "storage": [
            BackendSelection("s3", "s3://po-copilot at http://silo:9000", {"drops/inapp/": (obj,)}, 2),
            BackendSelection("local", "/data/storage", {}, 0),
        ],
        "bucket_error": None,
        "clock": describe_clock(None, NOW),
    }
    return Snapshot(**(values | changes))


def test_the_plan_lists_every_store_with_counts_and_the_reasons_to_keep() -> None:
    text = render_plan(snapshot(), "CAD")
    assert "nothing has been changed" in text
    for table, reason in KEPT.items():
        assert re.search(rf"keep  {table}\s+\d+  {re.escape(reason)}", text)
    assert "alembic_version, checkpoint_migrations: the schema's versions" in text
    assert re.search(r"wipe  \d+ tables, 495 rows, sequences restarted", text)
    assert re.search(r"feedback\s+486", text)
    assert "delete    1 (po-copilot 1)" in text
    assert "keep   67 (the seed's, under kept items)" in text
    assert "Mailpit: delete every message (170)" in text
    assert "s3 s3://po-copilot at http://silo:9000: delete 1 (drops/inapp/ 1); keep 2 other" in text
    assert "REFUSED" not in text


def test_every_refusal_is_said_and_the_plan_shows_it() -> None:
    blocked = snapshot().plane
    assert blocked is not None
    refused = snapshot(
        open_runs=["analyze #12"],
        plane=PlaneSelection(**(vars(blocked) | {"blocked": ("work item #41 is the parent of BL-02",)})),
        mail_error="MailpitError: GET /messages: ConnectError",
        bucket_error="S3_BUCKET is 'uploads', Plane's bucket",
        storage=[BackendSelection("s3", "s3://x", {}, 0, status="unreachable (EndpointConnectionError)")],
    )
    assert len(refused.refusals) == 5
    text = render_plan(refused, "CAD")
    assert "REFUSED, nothing would be changed:" in text
    assert "analyze #12" in text and "parent of BL-02" in text and "unreachable" in text


def test_plane_unread_or_absent_is_said() -> None:
    assert "cannot be read (PlaneError: boom)" in render_plan(
        snapshot(plane=None, plane_error="PlaneError: boom"), "CAD"
    )
    assert "no project CAD yet" in render_plan(snapshot(plane=None), "CAD")
    assert snapshot(plane=None).refusals == []  # no project: the seed creates it


def test_the_counts_after_fit_in_a_few_lines() -> None:
    text = render_counts(snapshot(), "CAD")
    assert "kept auth_account 3" in text
    assert "feedback 486" in text and "Mailpit: 170 messages" in text
    assert len(text.splitlines()) <= 8


def test_the_clock_says_what_the_seed_and_the_screens_read() -> None:
    assert "real clock (DEMO_NOW empty)" in describe_clock(None, NOW)
    assert "2026-12-15" in describe_clock(None, NOW)
    paris = timezone(timedelta(hours=1))
    fixed = datetime(2026, 12, 4, 9, 0, tzinfo=paris)
    said = describe_clock(fixed, NOW)
    assert "DEMO_NOW=2026-12-04T09:00:00+01:00" in said and "11 day(s) before the real clock" in said
    assert "(today)" in describe_clock(NOW, NOW)


def test_the_seeds_ids_come_from_the_dataset_in_the_release() -> None:
    refs = seed_refs(paths.REPO)
    assert refs.backlog and all(re.fullmatch(r"BL-\d+", i) for i in refs.backlog)
    assert refs.intake and all(re.fullmatch(r"FB-\d+", i) for i in refs.intake)
    assert refs.comments and all(re.fullmatch(r"FB-\d+", i) for i in refs.comments)
    assert refs.intake.isdisjoint(refs.comments)


async def test_a_refused_wipe_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def refused_snapshot(*_: object) -> Snapshot:
        return snapshot(open_runs=["prioritize #4"])

    def no_client(*_: object, **__: object) -> None:
        raise AssertionError("a store was opened for writing")

    monkeypatch.setattr(plan_module, "read_snapshot", refused_snapshot)
    monkeypatch.setattr(plan_module.PlaneClient, "from_settings", no_client)
    monkeypatch.setattr(plan_module.MailpitClient, "from_settings", no_client)
    with pytest.raises(Refused, match="prioritize #4"):
        await plan_module.wipe(Settings(), None, None, NOW)  # type: ignore[arg-type]
