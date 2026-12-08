"""Launch control, history and `make eval-assistant` on the bench (TC.32, ADR-094).

The launch route: `repeat` sessions, the first `limit` questions, the questions that write only on an opt-in
with `ASSISTANT_WRITES` on (skipped, or 409, said plainly); the history of a source across its versions and
two versions compared by source id; and the command line (`app/bench/cli.py`), driven through the same app
as the console (a `TestClient` is an httpx client): resolve, then run a set, wait, print the score and keep
the bundle. Offline: the store in memory, the turns scripted (`FakeTurns`), a temp sets dir, the
repository's sources read-only.
"""

import argparse
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.assistant.checks.oracles import Facts
from app.bench import cli
from app.bench.model import ModelChoice
from app.bench.resolve import resolve_sources
from app.bench.routes import get_flagged_texts, get_golden_dir
from app.bench.set_routes import get_repo_dir
from app.core.settings import Settings, get_settings
from app.db.models import BenchMode, BenchSlot
from app.main import app
from app.questiongen.routes import get_facts_reader, get_pipeline_runners
from app.questiongen.store import QuestionSet
from tests.oracle_facts import REPO, facts
from tests.test_bench import SET_ID, T0, Bench, bench_client, question, question_set
from tests.test_bench_score import Flagged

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


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from setup(tmp_path)


def launch(bench: Bench, **body: Any) -> Any:
    return bench.client.post("/console/bench/launch", json={"set_id": SET_ID, "chats": {"a": LOCAL}, **body})


# ── Launch control ──────────────────────────────────────────────────────────────────────────────────


def test_a_launch_makes_a_session_per_pass_and_asks_the_first_questions_only(bench: Bench) -> None:
    made = launch(bench, repeat=2, limit=1, label="Gemma, twice")
    assert made.status_code == 201, made.text
    body = made.json()
    assert body["queued"] == 2 and body["skipped"] == []
    assert [s["label"] for s in body["sessions"]] == ["Gemma, twice · pass 1/2", "Gemma, twice · pass 2/2"]
    for s in body["sessions"]:
        detail = bench.settle(s["id"])
        asked = {q["id"]: bool(q["chats"]["a"]["attempts"]) for q in detail["questions"]}
        assert asked == {"q01": True, "q02": False}


def test_a_refused_launch_leaves_no_session_behind(bench: Bench) -> None:
    assert launch(bench, repeat=11).status_code == 422
    assert launch(bench, chats={"a": {"provider": "mistral", "model": "not-allowed"}}).status_code == 409
    assert bench.client.get("/console/bench/sessions", params={"set_id": SET_ID}).json() == []


def test_questions_that_write_are_skipped_without_the_opt_in(tmp_path: Path) -> None:
    for bench in setup(tmp_path, with_writes()):
        made = launch(bench).json()
        assert (made["queued"], made["skipped"]) == (1, ["q02"])
        refused = launch(bench, writes=True)
        assert refused.status_code == 409 and "ASSISTANT_WRITES" in refused.json()["detail"]
        sid = made["sessions"][0]["id"]
        bench.settle(sid)
        one = bench.client.post(
            f"/console/bench/sessions/{sid}/ask", json={"question_id": "q02", "slot": "a", "model": LOCAL}
        )
        assert one.status_code == 409 and "q02 writes" in one.json()["detail"]


def test_with_writes_on_the_opt_in_asks_them(tmp_path: Path) -> None:
    for bench in setup(tmp_path, with_writes(), writes_on=True):
        made = launch(bench, writes=True).json()
        assert (made["queued"], made["skipped"]) == (2, [])


def test_a_set_whose_every_question_writes_needs_the_opt_in(tmp_path: Path) -> None:
    only = with_writes().model_copy(update={"questions": with_writes().questions[1:]})
    for bench in setup(tmp_path, only, writes_on=True):
        refused = launch(bench)
        assert refused.status_code == 409 and "opt in to writes" in refused.json()["detail"]


# ── History and versions compared ───────────────────────────────────────────────────────────────────


def two_versions(directory: Path) -> tuple[str, str]:
    v1 = resolve_sources(REPO, directory, facts(), "questions", T0)[0].qs.set
    reset = facts(stories=())  # the state moved: a second version
    v2 = resolve_sources(REPO, directory, reset, "questions", T0.replace(minute=5))[0].qs.set
    return v1, v2


def test_the_history_reads_every_version_of_the_source_and_compare_meets_them_by_source_id(
    tmp_path: Path, bench: Bench
) -> None:
    v1, v2 = two_versions(tmp_path)
    ran = {}
    for set_id in (v1, v2):
        made = launch(bench, set_id=set_id, limit=2).json()
        ran[set_id] = made["sessions"][0]["id"]
        bench.settle(ran[set_id])
    rows = bench.client.get("/console/bench/history", params={"set_id": v2}).json()
    assert [(r["set_id"], r["version"]) for r in rows] == [(v2, 2), (v1, 1)]
    assert (
        rows[0]["totals"]["a"]["passed"]
        + rows[0]["totals"]["a"]["partial"]
        + rows[0]["totals"]["a"]["failed"]
        == 2
    )

    compared = bench.client.get("/console/bench/compare", params={"before": ran[v1], "after": ran[v2]})
    assert compared.status_code == 200, compared.text
    body = compared.json()
    assert body["set_id"] == "questions"
    assert all(not q["question_id"].startswith("q0") for q in body["questions"])  # keyed by source id

    other = launch(bench).json()["sessions"][0]["id"]
    bench.settle(other)
    unrelated = bench.client.get("/console/bench/compare", params={"before": ran[v1], "after": other})
    assert unrelated.status_code == 422 and "unrelated sets" in unrelated.json()["detail"]
    alone = bench.client.get("/console/bench/history", params={"set_id": SET_ID}).json()
    assert [(r["set_id"], r["version"]) for r in alone] == [(SET_ID, None)]


# ── The command line ────────────────────────────────────────────────────────────────────────────────


def test_models_are_parsed_into_chats_and_a_recording_replays_in_rene_b() -> None:
    models = cli.parse_models("local, mistral:mistral-small-test", tools="v2")
    assert models == [
        ModelChoice(provider="local", tools="v2"),
        ModelChoice(provider="mistral", model="mistral-small-test", tools="v2"),
    ]
    assert cli.chats_of(models, recording=False) == [{BenchSlot.A: models[0], BenchSlot.B: models[1]}]
    assert cli.chats_of(models, recording=True) == [{BenchSlot.B: models[0]}, {BenchSlot.B: models[1]}]
    with pytest.raises(cli.BenchCliError, match="two chats"):
        cli.chats_of(models * 2, recording=False)
    with pytest.raises(cli.BenchCliError, match="unknown provider"):
        cli.parse_models("openai")


def test_auto_mode_asks_in_conversation_when_a_question_follows_another() -> None:
    alone = {"questions": [{"follows": None}], "from_thread": None}
    threaded = {"questions": [{"follows": None}, {"follows": "q01"}], "from_thread": None}
    assert cli.mode_of(alone, "auto") == BenchMode.ALONE
    assert cli.mode_of(threaded, "auto") == BenchMode.CONVERSATION
    assert cli.mode_of(threaded, "alone") == BenchMode.ALONE


def test_resolve_then_run_launches_waits_and_prints_the_score_and_the_bundle(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["resolve", "--source", "questions"], client=bench.client) == 0
    assert "questions v1:" in capsys.readouterr().err
    assert cli.main(["resolve", "--source", "questions"], client=bench.client) == 0
    assert "questions unchanged (v1)" in capsys.readouterr().err  # the same state: nothing written

    code = cli.main(["run", "--set", "questions", "--limit", "2", "--poll", "0.01"], client=bench.client)
    out = capsys.readouterr()
    assert code == 0, out.err
    doc = json.loads(out.out)
    assert (doc["kind"], doc["set"]) == ("assistant-bench", "questions")
    ((run,),) = [launch["sessions"] for launch in doc["launches"]]
    assert (
        run["score"]["set_id"] == doc["launches"][0]["set_id"] and run["export"]["session"]["id"] == run["id"]
    )
    assert len(run["score"]["answers"]) == 2
    assert "René A:" in out.err and "Tool choice, overall" in out.err and "gates:" in out.err


def test_a_source_never_resolved_is_said_plainly(bench: Bench, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["run", "--set", "focus", "--poll", "0.01"], client=bench.client) == 2
    assert "focus never resolved: run make bench-resolve first" in capsys.readouterr().err
    assert cli.main(["run", "--set", "nope"], client=bench.client) == 2


def test_a_set_id_runs_as_is_and_strict_fails_on_a_gate_not_met(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ["run", "--set", SET_ID, "--models", "local,local", "--poll", "0.01"]
    assert cli.main(args, client=bench.client) == 0
    doc = json.loads(capsys.readouterr().out)
    (session,) = doc["launches"][0]["sessions"]
    assert set(session["score"]["totals"]) == {"a", "b"}
    scores = [session["score"]]
    met = cli.gates_met(scores)
    assert cli.main([*args, "--strict"], client=bench.client) == (0 if met else 1)


def test_the_score_lines_read_as_the_console_shows_them() -> None:
    score = {
        "totals": {"a": {"passed": 3, "partial": 1, "failed": 0, "unchecked": 0, "unscored": 0}},
        "gates": {"a": [{"name": "Fallback rate", "value": "0.0 % (0/4)", "threshold": "≤ 20%", "ok": True}]},
    }
    assert cli.score_lines(score) == [
        "  René A: 3 passed, 1 partial, 0 failed, 0 for the PO, 0 unscored",
        "    [ok ] Fallback rate: 0.0 % (0/4) (≤ 20%)",
    ]
    assert cli.gates_met([score]) and not cli.gates_met([{"gates": {"a": [{"ok": False}]}}])
    assert isinstance(cli.parser().parse_args(["run", "--set", "golden"]), argparse.Namespace)
