"""Helpers other test files import, first written for `tests/bench/test_launch.py`."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from app.assistant.checks.oracles import Facts
from app.bench.routes import get_flagged_texts, get_golden_dir
from app.bench.set_routes import get_repo_dir
from app.core.settings import Settings, get_settings
from app.main import app
from app.questiongen.routes import get_facts_reader, get_pipeline_runners
from app.questiongen.store import QuestionSet
from tests.bench.support.runner import SET_ID, Bench, bench_client, question, question_set
from tests.bench.support.score import Flagged
from tests.support.oracle_facts import REPO, facts

LOCAL = {"provider": "local"}


def with_writes() -> QuestionSet:
    """q01 reads; q02 writes (a draft, a proposal): asked only on the opt-in, writes on."""
    writes = question("q02", "Renomme le thème 72.").model_copy(update={"writes": True})
    return question_set(question("q01", "Combien de retours au thème 72 ?"), writes)


def setup(tmp_path: Path, qs: QuestionSet | None = None, writes_on: bool = False) -> Iterator[Bench]:
    async def read() -> Facts:
        return facts()

    (tmp_path / "golden").mkdir()
    for bench in bench_client(tmp_path, qs=qs):
        app.dependency_overrides.update(
            {
                get_settings: lambda: Settings(assistant_writes=writes_on),
                get_golden_dir: lambda: tmp_path / "golden",
                get_flagged_texts: lambda: Flagged({}),
                get_repo_dir: lambda: REPO,
                get_facts_reader: lambda: read,
                get_pipeline_runners: lambda: [],
            }
        )
        yield bench


def launch(bench: Bench, **body: Any) -> Any:
    return bench.client.post("/console/bench/launch", json={"set_id": SET_ID, "chats": {"a": LOCAL}, **body})
