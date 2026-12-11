"""Asking a session's questions through the API (ADR-120), on the scripted target: one question again (never
on another model), the whole set, conversations (TC.17), a stop, a selection and a relaunch (TC.34), the chat
view's turns and a turn's trace, the bench's activity, and a real conversation recorded as a session (TC.31).
No René, no model, no database."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.db.models import BenchStatus
from tests.bench.support.client import BENCH, Bench, bench_client
from tests.bench.support.sets import question, question_set
from tests.bench.support.target import GEMMA, FakeRecordings, FakeTarget


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def ask(bench: Bench, sid: int, question_id: str, **more: Any) -> Any:
    return bench.client.post(f"{BENCH}/sessions/{sid}/ask", json={"question_id": question_id, **more})


def ask_all(bench: Bench, sid: int, **body: Any) -> Any:
    return bench.client.post(f"{BENCH}/sessions/{sid}/ask-all", json=body)


def relaunch(bench: Bench, sid: int, **body: Any) -> Any:
    return bench.client.post(f"{BENCH}/sessions/{sid}/relaunch", json=body)


def rows(bench: Bench, sid: int) -> list[Any]:
    return sorted((a for a in bench.store.answers_.values() if a.session_id == sid), key=lambda a: a.id)


# ── One question, the whole set ─────────────────────────────────────────────────────────────────────


def test_an_ask_adds_an_attempt_on_the_session_s_model_and_the_latest_is_shown(bench: Bench) -> None:
    sid = bench.session(provider="mistral", model="mistral-small-test", questions=["q02"])
    bench.settle(sid)
    for _ in range(2):
        assert ask(bench, sid, "q01").status_code == 202
        bench.settle(sid)

    q01 = bench.detail(sid)["questions"][0]
    found = [a for a in rows(bench, sid) if a.question_id == "q01"]
    assert q01["attempts"] == 2 and q01["latest"]["answer_id"] == found[-1].id
    assert {a.model for a in rows(bench, sid)} == {"mistral-small-test"}


def test_an_ask_naming_a_model_is_refused_the_session_s_model_is_the_one(bench: Bench) -> None:
    sid = bench.session(questions=["q02"])
    bench.settle(sid)
    for extra in ({"model": "mistral-small-test"}, {"provider": "mistral"}, {"mode": "alone"}):
        assert ask(bench, sid, "q01", **extra).status_code == 422
    assert ask_all(bench, sid, model="mistral-small-test").status_code == 422
    assert [a.question_id for a in rows(bench, sid)] == ["q02"]


def test_a_question_queued_or_running_cannot_be_asked_again(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(delay=5)):
        sid = bench.session()
        again = ask(bench, sid, "q01")
        assert again.status_code == 409 and "already" in again.json()["detail"]
        assert ask(bench, sid, "q99").status_code == 404
        assert bench.client.post(f"{BENCH}/sessions/{sid}/stop").json() == {"stopped": 2}
        assert bench.settle(sid)["questions"][0]["latest"]["status"] == "stopped"


def test_ask_all_sends_the_po_s_edited_text(bench: Bench) -> None:
    sid = bench.session(questions=["q01"])
    bench.settle(sid)
    bench.client.put(f"{BENCH}/sessions/{sid}/questions/q02", json={"text": "Et le thème 73 ?"})
    asked = ask_all(bench, sid)
    assert asked.status_code == 202 and asked.json() == {"queued": 2, "skipped": []}
    bench.settle(sid)
    assert [t for _, t in bench.target.started][-2:] == [
        "Combien de retours au thème 72 ?",
        "Et le thème 73 ?",
    ]


def test_a_model_that_cannot_answer_any_more_is_refused_before_anything_is_queued(
    bench: Bench, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = bench.session(questions=["q01"])
    bench.settle(sid)
    monkeypatch.setattr(bench.target, "models", lambda: [GEMMA.model_copy(update={"refused": "unloaded"})])
    refused = ask_all(bench, sid)
    assert refused.status_code == 409 and "cannot answer: unloaded" in refused.json()["detail"]
    assert len(bench.target.started) == 1


def test_a_target_that_refuses_the_turn_writes_a_failed_row_that_says_why(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(refuse="the model is not loaded")):
        detail = bench.settle(bench.session(questions=["q01"]))
        row = bench.store.answers_[detail["questions"][0]["latest"]["answer_id"]]
        assert (row.status, row.error, row.thread_id) == (BenchStatus.FAILED, "the model is not loaded", None)


# ── Conversations ───────────────────────────────────────────────────────────────────────────────────


def test_a_conversation_session_asks_in_order_in_one_thread_and_an_ask_appends_the_next_turn(
    bench: Bench,
) -> None:
    sid = bench.session(mode="conversation")
    detail = bench.settle(sid)
    first = rows(bench, sid)
    thread = detail["conversation"]
    assert [(r.question_id, r.turn, r.thread_id) for r in first] == [("q01", 1, thread), ("q02", 2, thread)]

    assert ask(bench, sid, "q01").status_code == 202  # ↻: the next turn of the same conversation
    bench.settle(sid)
    assert (rows(bench, sid)[-1].turn, rows(bench, sid)[-1].thread_id) == (3, thread)


def test_ask_all_in_conversation_opens_a_new_conversation_and_the_earlier_one_stays(bench: Bench) -> None:
    sid = bench.session(mode="conversation")
    first = bench.settle(sid)["conversation"]
    assert ask_all(bench, sid).status_code == 202
    second = bench.settle(sid)["conversation"]
    assert second != first and len(rows(bench, sid)) == 4
    assert [(r.turn, r.thread_id) for r in rows(bench, sid)[2:]] == [(1, second), (2, second)]


def test_a_running_conversation_holds_back_a_new_one(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(delay=5)):
        sid = bench.session(mode="conversation")
        held = ask_all(bench, sid)
        assert held.status_code == 409 and "conversation" in held.json()["detail"]
        bench.client.post(f"{BENCH}/sessions/{sid}/stop")
        bench.settle(sid)
        bench.target.delay = 0.01
        assert ask_all(bench, sid).status_code == 202
        bench.settle(sid)


def test_a_fresh_question_opens_its_own_thread_and_a_scenario_s_steps_stay_in_theirs(tmp_path: Path) -> None:
    """« Et pour l'autre ? » never reads the previous question's thread (ADR-079); a step that follows a
    fresh one continues the thread that one opened, the next question goes back to the session's (ADR-100)."""
    lead = question("q01", "Parle-moi du thème 72.")
    start = question("q02", "/organiser REQ-35", fresh=True)
    step = question("q03", "C'est le même besoin que REQ-34", follows="q02")
    after = question("q04", "Et ses retours ?")
    for bench in bench_client(tmp_path, qs=question_set(lead, start, step, after)):
        sid = bench.session(mode="conversation")
        bench.settle(sid)
        by = {r.question_id: r for r in rows(bench, sid)}
        assert by["q02"].thread_id != by["q01"].thread_id and by["q02"].turn == 1
        assert (by["q03"].thread_id, by["q03"].turn) == (by["q02"].thread_id, 2)
        assert (by["q04"].thread_id, by["q04"].turn) == (by["q01"].thread_id, 2)


# ── A selection and a relaunch ──────────────────────────────────────────────────────────────────────


def scripted(tmp_path: Path) -> Iterator[Bench]:
    """q01 passes, q02 fails, q03 not asked yet."""
    qs = question_set(question("q01", "Un ?"), question("q02", "Deux ?"), question("q03", "Trois ?"))
    return bench_client(tmp_path, FakeTarget(script={"q02": "fail:cites"}), qs=qs)


def test_the_menu_lists_each_preset_with_its_questions_and_resolves_the_field(tmp_path: Path) -> None:
    for bench in scripted(tmp_path):
        sid = bench.session(questions=["q01", "q02"])
        bench.settle(sid)
        got = bench.client.get(f"{BENCH}/sessions/{sid}/selection", params={"only": "fail q03"})
        assert got.status_code == 200, got.text
        presets = {p["name"]: p["questions"] for p in got.json()["presets"]}
        assert (presets["fail"], presets["not_asked"], presets["all"]) == (
            ["q02"],
            ["q03"],
            ["q01", "q02", "q03"],
        )
        assert got.json()["resolved"]["questions"] == ["q02", "q03"] and got.json()["layers"] == ["objects"]
        refused = bench.client.get(f"{BENCH}/sessions/{sid}/selection", params={"only": "q99"})
        assert refused.status_code == 422 and refused.json()["detail"] == "q99 not in this set"


def test_a_relaunch_asks_the_selection_again_in_the_session(tmp_path: Path) -> None:
    for bench in scripted(tmp_path):
        sid = bench.session(questions=["q01", "q02"])
        bench.settle(sid)
        made = relaunch(bench, sid, only="not_pass")
        assert made.status_code == 202, made.text
        assert (made.json()["session"]["id"], made.json()["questions"], made.json()["queued"]) == (
            sid,
            ["q02"],
            1,
        )
        detail = bench.settle(sid)
        assert [q["attempts"] for q in detail["questions"]] == [1, 2, 0]


def test_a_relaunch_into_a_new_session_keeps_the_set_and_the_model(tmp_path: Path) -> None:
    for bench in scripted(tmp_path):
        sid = bench.session(provider="mistral", questions=["q01", "q02"])
        bench.settle(sid)
        bench.client.put(f"{BENCH}/sessions/{sid}/questions/q03", json={"text": "Trois, vraiment ?"})
        made = relaunch(
            bench, sid, only="not_asked", new_session=True, name="catch up", description="q03 only"
        )
        assert made.status_code == 202, made.text
        new = made.json()["session"]
        assert new["id"] != sid and (new["name"], new["description"]) == ("catch-up", "q03 only")
        assert (new["provider"], new["model"], new["set_id"]) == (
            "mistral",
            "mistral-medium-test",
            bench.detail(sid)["session"]["set_id"],
        )
        bench.settle(new["id"])
        assert bench.target.started[-1] == ("mistral", "Trois, vraiment ?")  # the old session's edit is sent


def test_a_relaunch_with_nothing_to_ask_is_refused_with_why(tmp_path: Path) -> None:
    for bench in scripted(tmp_path):
        sid = bench.session(questions=["q01"])
        bench.settle(sid)
        nothing = relaunch(bench, sid, only="partial")
        assert nothing.status_code == 409 and nothing.json()["detail"] == "nothing to ask"
        assert relaunch(bench, sid, only="q01-q09").status_code == 422
        assert relaunch(bench, sid, only="q01", replay=True).status_code == 422  # alone: no conversation
        assert relaunch(bench, sid, only="q01", chats={"a": {}}).status_code == 422


def test_a_relaunch_skips_a_question_that_writes_without_the_opt_in(tmp_path: Path) -> None:
    qs = question_set(question("q01", "Combien ?"), question("w01", "/organiser REQ-35", writes=True))
    for bench in bench_client(tmp_path, qs=qs):
        sid = bench.session()
        bench.settle(sid)
        made = relaunch(bench, sid, only="all").json()
        assert made["questions"] == ["q01"]
        assert made["skipped"][0]["question"] == "w01" and "opt in to writes" in made["skipped"][0]["why"]
        refused = relaunch(bench, sid, only="all", writes=True)
        assert refused.status_code == 409 and "cannot write" in refused.json()["detail"]
        bench.settle(sid)


def test_a_replay_asks_what_a_question_follows_first_in_a_new_conversation(tmp_path: Path) -> None:
    follow = question("q02", "Et le 73 ?", follows="q01", conversation=True)
    qs = question_set(question("q01", "Combien de retours au thème 72 ?"), follow)
    for bench in bench_client(tmp_path, qs=qs):
        sid = bench.session(mode="conversation")
        first = bench.settle(sid)["conversation"]
        made = relaunch(bench, sid, only="q02", replay=True).json()
        assert (made["queued"], made["questions"], made["followed"]) == (2, ["q02"], ["q01"])
        after = bench.settle(sid)
        assert after["conversation"] != first
        assert [(r.question_id, r.turn) for r in rows(bench, sid)[2:]] == [("q01", 1), ("q02", 2)]


# ── The chat view, a turn's trace, the activity ─────────────────────────────────────────────────────


def test_the_turns_are_the_session_s_answers_in_order_each_with_code_s_verdict(tmp_path: Path) -> None:
    for bench in scripted(tmp_path):
        sid = bench.session(questions=["q01", "q02"])
        bench.settle(sid)
        got = bench.client.get(f"{BENCH}/sessions/{sid}/turns").json()
        assert got["session"]["id"] == sid
        assert [(t["question_id"], t["answer"], t["score"]["verdict"]) for t in got["turns"]] == [
            ("q01", "pass", "pass"),
            ("q02", "fail:cites", "fail"),
        ]
        assert got["turns"][0]["variant"] == "fake-v1"  # what the target ran with, said by the target
        assert bench.client.get(f"{BENCH}/sessions/999/turns").status_code == 404


def test_a_turn_s_trace_is_the_target_s_own_with_its_verdict(bench: Bench) -> None:
    sid = bench.session(questions=["q01"])
    answer = bench.settle(sid)["questions"][0]["latest"]["answer_id"]
    got = bench.client.get(f"{BENCH}/answers/{answer}/trace").json()
    assert got["trace"] == {"calls": ["get_themes"]}
    assert (got["answer"]["id"], got["score"]["verdict"], got["run"], got["prompts"]) == (
        answer,
        "pass",
        None,
        {},
    )
    assert bench.client.get(f"{BENCH}/answers/999/trace").status_code == 404


def test_the_activity_lists_each_session_with_turns_queued_or_running(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(delay=5)):
        assert bench.client.get(f"{BENCH}/activity").json() == []
        sid = bench.session()
        (row,) = bench.client.get(f"{BENCH}/activity").json()
        assert (row["session_id"], row["queued"] + row["running"]) == (sid, 2)
        bench.client.post(f"{BENCH}/sessions/{sid}/stop")
        bench.settle(sid)
        assert bench.client.get(f"{BENCH}/activity").json() == []


# ── A real conversation, recorded (TC.31) ───────────────────────────────────────────────────────────


DRAFTS = "/console/question-sets/drafts"


def test_a_thread_set_makes_a_recorded_session_on_the_thread_s_model_and_queues_nothing(
    tmp_path: Path,
) -> None:
    for bench in bench_client(tmp_path, FakeTarget(recordings=FakeRecordings())):
        # A conversation is first a draft (round 6), saved by the PO, then its answers kept on request.
        drafted = bench.client.post(f"{DRAFTS}/conversation", json={"thread_id": "chat-" + "b" * 32})
        assert drafted.status_code == 201, drafted.text
        draft = drafted.json()
        assert draft["origin"] == "conversation" and draft["notes"] == ["t01: 1 e-mail address(es) masked"]
        assert bench.store.rows == {}  # no session from a paste
        edit = {"title": draft["set"]["title"], "questions": draft["set"]["questions"], "folder": None}
        assert bench.client.put(f"{DRAFTS}/{draft['id']}", json=edit).status_code == 201
        made = bench.client.post(f"{BENCH}/thread-sets/{draft['id']}/session")
        assert made.status_code == 201, made.text
        body = made.json()
        session = body["session"]
        assert (session["provider"], session["model"], session["mode"], session["recorded"]) == (
            "local",
            "gemma-recorded",
            "conversation",
            True,
        )
        assert (
            session["name"].startswith("gemma-recorded-")
            and session["description"] == "Recorded: A real talk"
        )
        assert body["set"]["set"] == "qs-20261207-090000-BEEF"
        again = bench.client.post(f"{BENCH}/thread-sets/{draft['id']}/session")
        assert again.status_code == 409  # one recorded session per conversation set
        assert bench.target.started == [] and bench.runner.activity() == []
        detail = bench.detail(session["id"])
        assert [q["attempts"] for q in detail["questions"]] == [1, 1]
        assert detail["recording"]["title"] == "A real talk"

        never = ask(bench, session["id"], "t01")
        assert never.status_code == 409 and "recorded" in never.json()["detail"]
        assert ask_all(bench, session["id"]).status_code == 409
        assert relaunch(bench, session["id"], only="all").status_code == 409
        # replayed live in a session of its own, on the recorded model only while the target still offers it
        gone = relaunch(bench, session["id"], only="all", new_session=True)
        assert gone.status_code == 422 and "not a model this bench offers" in gone.json()["detail"]


def test_a_refused_thread_set_says_why_and_a_target_that_records_nothing_is_404(tmp_path: Path) -> None:
    for bench in bench_client(tmp_path, FakeTarget(recordings=FakeRecordings(refuse=409))):
        refused = bench.client.post(f"{DRAFTS}/conversation", json={"thread_id": "chat-x"})
        assert (refused.status_code, refused.json()["detail"]) == (409, "refused chat-x")
        assert bench.store.rows == {}
    for bench in bench_client(tmp_path / "none"):
        assert bench.client.post(f"{DRAFTS}/conversation", json={"thread_id": "chat-x"}).status_code == 404
