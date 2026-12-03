"""Plane webhook receiver.

Spike S1 version: verify the signature, keep the last deliveries in memory, expose them on
`/debug/webhooks`. T8.2 replaces the in-memory buffer with ingest + triage of the item.

Plane v1.5.1 signs `json.dumps(payload)` with HMAC-SHA256 (hex) using the webhook's secret and sends it
in `X-Plane-Signature` (see plane/bgtasks/webhook_task.py). The body is serialized the same way, so the
raw body is what we verify.
"""

import hashlib
import hmac
import json
import os
from collections import deque
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Header, HTTPException, Request

router = APIRouter()

_MAX_KEPT = 50
_deliveries: deque[dict[str, Any]] = deque(maxlen=_MAX_KEPT)


def signature_is_valid(secret: str, body: bytes, signature: str | None) -> bool:
    """Constant-time check of Plane's HMAC-SHA256 hex signature over the raw body."""
    if not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/plane", status_code=202)
async def receive_plane_webhook(
    request: Request,
    x_plane_event: Annotated[str | None, Header()] = None,
    x_plane_delivery: Annotated[str | None, Header()] = None,
    x_plane_signature: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    body = await request.body()
    secret = os.environ.get("PLANE_WEBHOOK_SECRET", "")
    # Once a secret is configured, unsigned or mis-signed deliveries are refused.
    if secret and not signature_is_valid(secret, body, x_plane_signature):
        raise HTTPException(status_code=401, detail="invalid signature")

    payload: dict[str, Any] = json.loads(body or b"{}")
    data = payload.get("data") or {}
    _deliveries.appendleft(
        {
            "received_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "delivery": x_plane_delivery,
            "event": x_plane_event or payload.get("event"),
            "action": payload.get("action"),
            "signed": bool(secret),
            "item_id": data.get("id"),
            "item_name": data.get("name"),
        }
    )
    return {"status": "accepted"}


def last_delivery() -> dict[str, Any] | None:
    """The most recent Plane delivery since the API started, if any (shown in the console)."""
    return _deliveries[0] if _deliveries else None


@router.get("/debug/webhooks")
async def recent_webhooks() -> list[dict[str, Any]]:
    """Most recent Plane deliveries first (in-memory, lost on restart)."""
    return list(_deliveries)
