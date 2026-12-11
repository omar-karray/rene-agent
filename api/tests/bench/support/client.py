"""The bench's API on the store in memory and the scripted target: no model, no database."""

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.bench.routes.deps import get_bench_runner, get_bench_store, get_sets_dir
from app.bench.runner import BenchRunner
from app.bench.sets import QuestionSet, write_set
from app.bench.sets.drafts import DraftStore, get_drafts
from app.bench.targets.plug import get_target
from app.main import app
from tests.bench.support.memory import MemoryBench
from tests.bench.support.sets import SET_ID, question, question_set
from tests.bench.support.target import FakeTarget

BENCH = "/console/bench"


class Bench:
    def __init__(
        self, client: TestClient, store: MemoryBench, target: FakeTarget, runner: BenchRunner, sets: Path
    ) -> None:
        self.client, self.store, self.target, self.runner, self.sets = client, store, target, runner, sets

    def create(self, **body: Any) -> Any:
        """`POST /sessions` on the set, on Gemma unless the body says otherwise."""
        return self.client.post(f"{BENCH}/sessions", json={"set_id": SET_ID, "provider": "local", **body})

    def session(self, **body: Any) -> int:
        """A session created and launched; its id."""
        made = self.create(**body)
        assert made.status_code == 201, made.text
        return int(made.json()["sessions"][0]["id"])

    def detail(self, session_id: int) -> dict[str, Any]:
        got = self.client.get(f"{BENCH}/sessions/{session_id}")
        assert got.status_code == 200, got.text
        return dict(got.json())

    def settle(self, session_id: int) -> dict[str, Any]:
        """The session once nothing of it is queued or running."""
        for _ in range(500):
            detail = self.detail(session_id)
            if detail["progress"] == {"queued": 0, "running": 0}:
                return detail
            time.sleep(0.005)
        raise AssertionError("the bench never settled")


def two_questions() -> QuestionSet:
    return question_set(question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?"))


def bench_client(
    tmp_path: Path, target: FakeTarget | None = None, qs: QuestionSet | None = None
) -> Iterator[Bench]:
    """The app on `tmp_path`'s sets (`qs`, else two questions), the store in memory and `target`."""
    write_set(tmp_path, qs or two_questions())
    store, runner = MemoryBench(), BenchRunner()
    drafts = DraftStore()
    fake = target or FakeTarget(stats=store.stats)
    fake.stats = store.stats
    app.dependency_overrides.update(
        {
            get_sets_dir: lambda: tmp_path,
            get_bench_store: lambda: store,
            get_bench_runner: lambda: runner,
            get_target: lambda: fake,
            get_drafts: lambda: drafts,
        }
    )
    try:
        with TestClient(app) as client:
            yield Bench(client, store, fake, runner, tmp_path)
    finally:
        app.dependency_overrides.clear()
