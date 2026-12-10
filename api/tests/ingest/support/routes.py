"""Helpers other test files import, moved out of `tests/test_ingest_routes.py` (TQ pass)."""

import json
from typing import Any

from fastapi.testclient import TestClient


def read_events(client: TestClient, run_id: int) -> list[dict[str, Any]]:
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # ends with the run
        assert response.status_code == 200
        body = "".join(response.iter_text())
    return [json.loads(line[len("data: ") :]) for line in body.splitlines() if line.startswith("data: ")]
