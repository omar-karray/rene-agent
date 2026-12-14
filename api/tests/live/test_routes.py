"""René live's endpoints (R7, ADR-126, `app/live/routes.py`), on the in-memory log: the snapshot a screen
opens on (what René works on now, what he just found, where the stream resumes), one object's, and the stream
from an id, with its heartbeat and its resume."""

import asyncio
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.live.routes import router, work_rows
from app.live.store import Focus, get_live_work, now_query, recent_query
from app.main import app as api
from tests.live.memory import MemoryLiveWork, row


def client(store: MemoryLiveWork) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_live_work] = lambda: store
    return TestClient(app)


def analysis_under_way() -> MemoryLiveWork:
    """Run 1 goes on: #1 read (2 needs, 40 s ago), #2 read now; need 7 judged; a draft being written. Run 2
    ended (its process died): its `start` on #9 is no work going on."""
    return MemoryLiveWork(
        rows=[
            row(1, "read_feedback", "feedback", 1, "start", ago=41),
            row(2, "read_feedback", "feedback", 1, "end", ago=40, outcome={"needs": 2, "bugs": 0}),
            row(3, "read_feedback", "feedback", 2, "start", ago=5),
            row(4, "judge_needs", "need", 7, "start", ago=4, outcome={"feedback_id": 1}),
            row(
                5, "judge_needs", "need", 7, "end", ago=3, outcome={"resolution": "defect", "feedback_id": 1}
            ),
            row(6, "write_requests", "request", None, "start", ago=2, draft="feature-7"),
            row(7, "read_feedback", "feedback", 9, "start", ago=60, run_id=2),
        ]
    )


def test_the_snapshot_says_what_rene_works_on_now_and_what_he_just_found() -> None:
    body = client(analysis_under_way()).get("/live/work").json()
    assert [(r["step"], r["object_id"], r["draft"]) for r in body["now"]] == [
        ("read_feedback", 2, None),
        ("write_requests", None, "feature-7"),
    ]
    assert [r["id"] for r in body["recent"]] == [5]  # #1's reading ended 40 s ago: out of the window
    assert body["last_id"] == 7
    first = body["now"][0]
    assert set(first) == {
        "id",
        "at",
        "run_id",
        "graph",
        "step",
        "kind",
        "object_id",
        "draft",
        "phase",
        "outcome",
        "call_seq",
    }


def test_a_panel_asks_about_its_own_object() -> None:
    http = client(analysis_under_way())
    assert http.get("/live/work", params={"kind": "need", "id": 7}).json()["recent"][0]["outcome"] == {
        "resolution": "defect",
        "feedback_id": 1,
    }
    body = http.get("/live/work", params={"kind": "feedback", "id": 2}).json()
    assert [r["id"] for r in body["now"]] == [3] and body["recent"] == []
    assert http.get("/live/work", params={"kind": "ticket"}).status_code == 422


def test_the_stream_sends_every_row_after_its_mark_then_keeps_the_line_alive() -> None:
    store = analysis_under_way()

    async def take(count: int) -> list[str]:
        sent: list[str] = []

        async def sleep(_: float) -> None:
            return None

        async for chunk in work_rows(store, 5, poll=1.0, heartbeat=2.0, sleep=sleep):
            sent.append(chunk)
            if len(sent) == count:
                break
        return sent

    six, seven, keepalive = asyncio.run(take(3))
    assert six.startswith("id: 6\nevent: work\ndata: ")
    assert json.loads(six.split("data: ", 1)[1])["draft"] == "feature-7"
    assert seven.startswith("id: 7\n") and keepalive == ": keepalive\n\n"


def test_the_stream_is_in_the_api_and_its_openapi() -> None:
    paths = api.openapi()["paths"]
    assert "/live/work" in paths and "/live/stream" in paths
    work = paths["/live/work"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert work["$ref"].endswith("/LiveWork")


def test_the_snapshot_reads_the_runs_going_on_and_the_window_on_the_databases_clock() -> None:
    sql = str(now_query(Focus(kind="need", object_id=7)).compile(dialect=postgresql.dialect()))
    assert "DISTINCT ON (run_work.kind, run_work.object_id" in sql and "pg_locks" in sql
    assert "run.finished_at IS NULL" in sql and "anon_1.phase = " in sql
    # The newest under the cap: a long queue written as the run began never hides the work going on.
    assert "ORDER BY anon_1.id DESC" in sql
    recent = str(recent_query(Focus(), 30).compile(dialect=postgresql.dialect()))
    assert "run_work.at >= now() - make_interval(" in recent
