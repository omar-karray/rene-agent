"""`POST /changes?thread_id=…` (ADR-127): a change made from a card of a conversation is logged via the chat,
in that thread, so the thread tells it once and « Pendant ce temps » does not tell it again."""

from fastapi.testclient import TestClient

from app.changes.routes import get_changes
from app.changes.service import Changes
from app.main import app
from tests.changes.test_ops_service import store as seeded

THREAD = "chat-" + "a" * 32


def test_a_change_from_a_conversations_card_is_that_threads() -> None:
    memory = seeded()
    app.dependency_overrides[get_changes] = lambda: Changes(memory)
    try:
        client = TestClient(app)
        body = {"operation": "judge_need", "need": 5, "resolution": "known_limit"}  # an open need
        made = client.post("/changes", params={"thread_id": THREAD}, json=body)
        assert made.status_code == 201, made.text
        assert (made.json()["via"], made.json()["thread_id"]) == ("chat", THREAD)
        assert client.post("/changes", params={"thread_id": "other"}, json=body).status_code == 422
    finally:
        app.dependency_overrides.pop(get_changes, None)
