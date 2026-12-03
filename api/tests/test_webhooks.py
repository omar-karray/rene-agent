import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PAYLOAD = {
    "event": "issue",
    "action": "create",
    "webhook_id": "w1",
    "workspace_id": "ws1",
    "workspace_slug": "cadenza",
    "data": {"id": "i1", "name": "Export Gantt en PDF"},
    "activity": None,
}


def _sign(secret: str, body: bytes) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_signed_delivery_is_accepted_and_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLANE_WEBHOOK_SECRET", "s3cret")
    body = json.dumps(PAYLOAD).encode()  # Plane signs json.dumps(payload) with default separators

    response = client.post(
        "/webhooks/plane",
        content=body,
        headers={"X-Plane-Event": "issue", "X-Plane-Signature": _sign("s3cret", body)},
    )

    assert response.status_code == 202
    latest = client.get("/debug/webhooks").json()[0]
    assert latest["item_name"] == "Export Gantt en PDF"
    assert latest["action"] == "create"


def test_bad_signature_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLANE_WEBHOOK_SECRET", "s3cret")
    body = json.dumps(PAYLOAD).encode()

    response = client.post("/webhooks/plane", content=body, headers={"X-Plane-Signature": "deadbeef"})

    assert response.status_code == 401


def test_missing_signature_is_refused_when_secret_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLANE_WEBHOOK_SECRET", "s3cret")

    response = client.post("/webhooks/plane", content=json.dumps(PAYLOAD).encode())

    assert response.status_code == 401
