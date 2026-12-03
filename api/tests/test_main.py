import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_sse_streams_requested_ticks_then_done() -> None:
    with client.stream("GET", "/debug/sse", params={"ticks": 3, "interval": 0}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "no-cache"
        body = "".join(response.iter_text())

    events = [block for block in body.split("\n\n") if block]
    ticks = [json.loads(e.split("data: ", 1)[1]) for e in events if e.startswith("event: tick")]
    assert [t["tick"] for t in ticks] == [1, 2, 3]
    assert events[-1].startswith("event: done")


def test_sse_rejects_out_of_range_parameters() -> None:
    assert client.get("/debug/sse", params={"ticks": 0}).status_code == 422
    assert client.get("/debug/sse", params={"ticks": 21}).status_code == 422
