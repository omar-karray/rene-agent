"""`make eval-assistant` and `make bench-resolve` (`app/bench/cli.py`, TC.32, ADR-120), driven through the
same app as the console (a `TestClient` is an httpx client): a session per model on each set, a wait, the
score and the bundle; a relaunch in a session on its own model; the lead's sources resolved. Offline: the
store in memory, the scripted target, a temp sets dir, the repository's sources read-only."""

import argparse
import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.assistant.checks.oracles import Facts
from app.bench import cli
from app.bench.targets.rene.set_routes import get_repo_dir
from app.bench.targets.rene.wiring import get_facts_reader, get_pipeline_runners
from app.db.models import BenchMode
from app.main import app
from tests.bench.support.client import Bench, bench_client
from tests.bench.support.sets import SET_ID
from tests.support.oracle_facts import REPO, facts

POLL = ["--poll", "0.01"]


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    async def read() -> Facts:
        return facts()

    for bench in bench_client(tmp_path):
        app.dependency_overrides.update(
            {get_repo_dir: lambda: REPO, get_facts_reader: lambda: read, get_pipeline_runners: lambda: []}
        )
        yield bench


# ── Pure ────────────────────────────────────────────────────────────────────────────────────────────


def test_models_are_parsed_a_session_each() -> None:
    assert cli.parse_models("local, mistral:mistral-small-test") == [
        cli.Model("local"),
        cli.Model("mistral", "mistral-small-test"),
    ]
    with pytest.raises(cli.BenchCliError, match="unknown provider"):
        cli.parse_models("openai")
    with pytest.raises(cli.BenchCliError, match="at least one model"):
        cli.parse_models(" , ")


def test_auto_mode_asks_in_conversation_when_a_question_follows_another() -> None:
    alone = {"questions": [{"follows": None}], "from_thread": None}
    threaded = {"questions": [{"follows": None}, {"follows": "q01"}], "from_thread": None}
    recorded = {"questions": [{"follows": None}], "from_thread": {"thread_id": "chat-x"}}
    assert cli.mode_of(alone, "auto") == BenchMode.ALONE
    assert cli.mode_of(threaded, "auto") == cli.mode_of(recorded, "auto") == BenchMode.CONVERSATION
    assert cli.mode_of(threaded, "alone") == BenchMode.ALONE


def test_the_score_lines_read_as_the_console_shows_them() -> None:
    score = {
        "totals": {"passed": 3, "partial": 1, "failed": 0, "unchecked": 0, "unscored": 0},
        "grades": {"graded": 2, "answered": 4},
        "target": {
            "gates": [{"name": "Fallback rate", "value": "0.0 % (0/4)", "threshold": "≤ 20%", "ok": True}]
        },
    }
    assert cli.score_lines(score) == [
        "  3 passed, 1 partial, 0 failed, 0 for the PO, 0 unscored; graded 2 of 4",
        "    [ok ] Fallback rate: 0.0 % (0/4) (≤ 20%)",
    ]
    assert cli.gates_met([score]) and cli.gates_met([{"target": None}])
    assert not cli.gates_met([{"target": {"gates": [{"ok": False}]}}])
    assert isinstance(cli.parser().parse_args(["run", "--set", "golden"]), argparse.Namespace)


# ── Through the app ─────────────────────────────────────────────────────────────────────────────────


def test_a_set_runs_a_session_per_model_and_prints_the_score_and_the_bundle(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ["run", "--set", SET_ID, "--models", "local,mistral:mistral-small-test", "--limit", "1", *POLL]
    assert cli.main(args, client=bench.client) == 0
    out = capsys.readouterr()
    doc = json.loads(out.out)
    assert (doc["kind"], doc["set"]) == ("assistant-bench", SET_ID)
    sessions = [s for launch in doc["launches"] for s in launch["sessions"]]
    assert [s["export"]["session"]["model"] for s in sessions] == ["gemma-test", "mistral-small-test"]
    assert all(len(s["score"]["answers"]) == 1 for s in sessions)
    assert "1 passed, 0 partial, 0 failed" in out.err and "gates: all met" in out.err


def test_a_session_run_asks_again_on_its_own_model(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    sid = bench.session(questions=["q01"])
    bench.settle(sid)
    code = cli.main(["run", "--session", str(sid), "--only", "not_asked", *POLL], client=bench.client)
    out = capsys.readouterr()
    assert code == 0, out.err
    assert "1 turn(s) (q02)" in out.err
    doc = json.loads(out.out)
    assert (doc["session"], doc["only"]) == (sid, "not_asked")
    assert [q["attempts"] for q in bench.detail(sid)["questions"]] == [1, 1]


def test_the_command_says_plainly_what_it_cannot_take(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    sid = bench.session()
    bench.settle(sid)
    for extra in (["--repeat", "2"], ["--models", "mistral"], ["--limit", "1"]):
        assert cli.main(["run", "--session", str(sid), *extra], client=bench.client) == 2
        assert "with SESSION, select with ONLY only" in capsys.readouterr().err
    assert cli.main(["run"], client=bench.client) == 2
    assert "name a set" in capsys.readouterr().err
    assert cli.main(["run", "--set", "nope"], client=bench.client) == 2
    assert (
        cli.main(["run", "--set", SET_ID, "--models", "local:gemma-unknown", *POLL], client=bench.client) == 2
    )
    assert "not a model this bench offers" in capsys.readouterr().err


def test_resolve_then_run_a_lead_source(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["run", "--set", "questions", *POLL], client=bench.client) == 2
    assert "questions never resolved: run make bench-resolve first" in capsys.readouterr().err
    assert cli.main(["resolve", "--source", "questions"], client=bench.client) == 0
    assert "questions v1:" in capsys.readouterr().err
    assert cli.main(["resolve", "--source", "questions"], client=bench.client) == 0
    assert "questions unchanged (v1)" in capsys.readouterr().err  # the same state: nothing written

    assert cli.main(["run", "--set", "questions", "--limit", "2", *POLL], client=bench.client) == 0
    doc = json.loads(capsys.readouterr().out)
    ((run,),) = [launch["sessions"] for launch in doc["launches"]]
    assert run["export"]["session"]["id"] == run["id"] and len(run["score"]["answers"]) == 2
