"""Helpers other test files import, moved out of `tests/test_console_seed.py` (TQ pass)."""

import json
from typing import Any

from fastapi.testclient import TestClient

from app.runtime.graph_runs import GraphRunner


class FakeRunLog:
    def __init__(self) -> None:
        self.runs: dict[int, dict[str, Any]] = {}

    async def start(self, graph: str) -> int:
        run_id = len(self.runs) + 1
        self.runs[run_id] = {"graph": graph, "stats": None}
        return run_id

    async def finish(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


def read_events(client: TestClient, run_id: int) -> list[dict[str, Any]]:
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # ends with the run
        assert response.status_code == 200
        body = "".join(response.iter_text())
    return [json.loads(line[len("data: ") :]) for line in body.splitlines() if line.startswith("data: ")]
