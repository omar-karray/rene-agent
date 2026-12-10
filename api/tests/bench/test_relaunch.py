"""Relaunch any selection (TC.34 parts 1 to 3): the « Select » menu's route, the relaunch route and
`make eval-assistant SESSION=<id>`, on the store in memory with scripted turns (`FakeTurns`). The selection's
own rules are `tests/bench/test_selection.py`'s. Offline: no model, no database."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.bench import cli
from app.bench.model import ModelChoice
from app.db.models import BenchSlot
from tests.bench.support.launch import LOCAL, setup, with_writes
from tests.bench.support.runner import Bench, question, question_set

# A model named: the relaunch takes a chat's model from its latest answer, and the scripted turns record the
# model they were given (an unnamed one reads « local-configured », which the router does not allow).
GEMMA = {"provider": "local", "model": "gemma-test"}


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from setup(tmp_path)


def asked_in_a(bench: Bench) -> int:
    """A session where René A answered both questions (local); René B never asked."""
    sid = bench.session()
    queued = bench.client.post(f"/console/bench/sessions/{sid}/ask-all", json={"chats": {"a": GEMMA}})
    assert queued.status_code == 202
    bench.settle(sid)
    return sid


def relaunch(bench: Bench, sid: int, **body: Any) -> Any:
    return bench.client.post(f"/console/bench/sessions/{sid}/relaunch", json=body)


def pairs(cells: list[dict[str, str]]) -> list[tuple[str, str]]:
    return [(c["question"], c["slot"]) for c in cells]


# ── The menu and the field ──────────────────────────────────────────────────────────────────────────


def test_the_menu_lists_each_preset_with_its_cells_and_resolves_the_field(bench: Bench) -> None:
    sid = asked_in_a(bench)
    got = bench.client.get(f"/console/bench/sessions/{sid}/selection", params={"only": "q01:a q02"})
    assert got.status_code == 200, got.text
    body = got.json()
    presets = {p["name"]: pairs(p["cells"]) for p in body["presets"]}
    assert presets["not_asked"] == [("q01", "b"), ("q02", "b")]
    assert len(presets["all"]) == 4 and body["layers"] == ["objects"]
    assert pairs(body["resolved"]["cells"]) == [("q01", "a"), ("q02", "a"), ("q02", "b")]
    refused = bench.client.get(f"/console/bench/sessions/{sid}/selection", params={"only": "q99"})
    assert refused.status_code == 422 and refused.json()["detail"] == "q99 not in this set"


# ── The relaunch ────────────────────────────────────────────────────────────────────────────────────


def test_a_relaunch_asks_the_selection_on_each_chat_s_latest_model(bench: Bench) -> None:
    sid = asked_in_a(bench)
    made = relaunch(bench, sid, only="q02")  # no chats given: René A on its latest model; René B has none
    assert made.status_code == 202, made.text
    body = made.json()
    assert body["session"]["id"] == sid and body["queued"] == 1
    assert pairs(body["cells"]) == [("q02", "a")]
    (skip,) = body["skipped"]
    assert pairs([skip]) == [("q02", "b")] and skip["why"].startswith("René B has no model")
    detail = bench.settle(sid)
    assert [q["chats"]["a"]["attempts"] for q in detail["questions"]] == [1, 2]
    assert bench.turns.started[-1][0] == "local"


def test_a_relaunch_with_models_given_into_a_new_session(bench: Bench) -> None:
    sid = asked_in_a(bench)
    made = relaunch(bench, sid, only="not_asked", chats={"b": LOCAL}, new_session=True, label="B catches up")
    assert made.status_code == 202, made.text
    body = made.json()
    assert body["session"]["id"] != sid and body["session"]["label"] == "B catches up"
    assert body["queued"] == 2
    new = bench.settle(body["session"]["id"])
    assert [q["chats"]["b"]["attempts"] for q in new["questions"]] == [1, 1]
    assert [q["chats"]["a"]["attempts"] for q in new["questions"]] == [0, 0]


def test_a_relaunch_with_nothing_to_ask_is_refused_with_why(bench: Bench) -> None:
    sid = asked_in_a(bench)
    nothing = relaunch(bench, sid, only="fail:b")
    assert nothing.status_code == 409 and nothing.json()["detail"] == "nothing to ask"
    no_model = relaunch(bench, sid, only="q01:b")
    assert no_model.status_code == 409 and "René B has no model" in no_model.json()["detail"]
    assert relaunch(bench, sid, only="q01-q09").status_code == 422


def test_a_relaunch_skips_a_question_that_writes_without_the_opt_in(tmp_path: Path) -> None:
    for bench in setup(tmp_path, with_writes()):
        sid = asked_in_a(bench)
        made = relaunch(bench, sid, only="all:a").json()
        assert pairs(made["cells"]) == [("q01", "a")]
        assert made["skipped"][0]["question"] == "q02" and "opt in to writes" in made["skipped"][0]["why"]
        refused = relaunch(bench, sid, only="all:a", writes=True)
        assert refused.status_code == 409 and "ASSISTANT_WRITES" in refused.json()["detail"]


def test_a_replay_asks_what_a_question_follows_first_in_a_new_conversation(tmp_path: Path) -> None:
    follow = question("q02", "Et le 73 ?").model_copy(update={"follows": "q01", "conversation": True})
    qs = question_set(question("q01", "Combien de retours au thème 72 ?"), follow)
    for bench in setup(tmp_path, qs):
        sid = bench.session()
        ran = bench.client.post(
            f"/console/bench/sessions/{sid}/ask-all", json={"chats": {"a": LOCAL}, "mode": "conversation"}
        )
        assert ran.status_code == 202
        first = bench.settle(sid)["conversations"]["a"]
        made = relaunch(bench, sid, only="q02:a", chats={"a": LOCAL}, replay=True).json()
        assert made["queued"] == 2 and pairs(made["followed"]) == [("q01", "a")]
        after = bench.settle(sid)
        threads = {q["chats"]["a"]["latest"]["thread_id"] for q in after["questions"]}
        assert len(threads) == 1 and threads != {first["thread_id"]}  # one new conversation, both turns
        assert after["conversations"]["a"]["number"] == 2


# ── The command ─────────────────────────────────────────────────────────────────────────────────────


def test_the_command_asks_again_in_a_session_and_scores_it(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    sid = asked_in_a(bench)
    code = cli.main(["run", "--session", str(sid), "--only", "q01", "--poll", "0.01"], client=bench.client)
    out = capsys.readouterr()
    assert code == 0, out.err
    assert f"session {sid}: 1 turn(s) (q01:a), alone" in out.err
    assert "skipped q01:b: René B has no model" in out.err
    doc = json.loads(out.out)
    assert (doc["session"], doc["only"]) == (sid, "q01")
    assert doc["launches"][0]["sessions"][0]["id"] == sid
    assert bench.settle(sid)["questions"][0]["chats"]["a"]["attempts"] == 2
    # CHAT and MODELS: René B on the model named
    args = ["run", "--session", str(sid), "--only", "not_asked", "--chat", "b", "--models", "local"]
    assert cli.main([*args, "--poll", "0.01"], client=bench.client) == 0
    assert "2 turn(s) (q01:b q02:b)" in capsys.readouterr().err


def test_the_command_says_plainly_what_a_session_run_cannot_take(
    bench: Bench, capsys: pytest.CaptureFixture[str]
) -> None:
    sid = asked_in_a(bench)
    assert cli.main(["run", "--session", str(sid), "--repeat", "2"], client=bench.client) == 2
    assert "LIMIT and REPEAT make new sessions" in capsys.readouterr().err
    assert cli.main(["run"], client=bench.client) == 2
    assert "name a set" in capsys.readouterr().err
    with pytest.raises(cli.BenchCliError, match="2 models for René B only"):
        cli.relaunch_chats(cli.parse_models("local,mistral"), BenchSlot.B, recording=False)
    assert cli.relaunch_chats(None, None, recording=False) == {}
    assert cli.relaunch_chats(cli.parse_models("local"), None, recording=True) == {
        BenchSlot.B: ModelChoice(provider="local")
    }
