"""A session's report (`app/bench/report.py`): one model's attempts per question with their calls and why
calls are missing, the PO's notes and grades, the set's header; a session in conversation read in its
conversations, in order. Then the export route, both formats as downloads. Pure first; offline, on the fake
target.
"""

from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from app.bench.model import AnswerView, NoteView, SessionView
from app.bench.report import ERASED, NO_RUN, RUN_GONE, as_markdown, build
from app.bench.store import CallRecord, RunCalls
from app.db.models import BenchMode, BenchStatus
from tests.bench.support.client import Bench, bench_client
from tests.bench.support.sets import SET_ID, T0, question, question_set


def session(mode: BenchMode = BenchMode.ALONE, **more: Any) -> SessionView:
    return SessionView(
        id=1,
        set_id=SET_ID,
        name="gemma-test-3f9a",
        description=None,
        provider="local",
        model="gemma-test",
        mode=mode,
        recorded=False,
        created_at=T0,
        updated_at=T0,
    ).model_copy(update=more)


def _answer(answer_id: int, run_id: int | None, **more: Any) -> AnswerView:
    """An answer asked alone, unless `more` says otherwise (its question, thread, turn, grade…)."""
    fields = {
        "question_id": "q01",
        "thread_id": f"chat-{answer_id:032x}",
        "turn": 1,
        "status": BenchStatus.DONE,
        "grade": None,
        "comment": None,
        "error": None,
        **more,
    }
    return AnswerView(
        id=answer_id,
        session_id=1,
        provider="local",
        model="gemma-test",
        question="Combien de retours au thème 72 ?",
        run_id=run_id,
        answer="Le thème TH-72 compte 16 retours.",
        refs=["TH-72"],
        tools=[{"name": "get_themes", "args": {}, "summary": {"count": 1, "ids": {}}, "ms": 9}],
        seconds=3.5,
        input_tokens=900,
        output_tokens=40,
        asked_at=T0 + timedelta(minutes=answer_id),
        **fields,
    )


def _call(seq: int, node: str) -> CallRecord:
    return CallRecord(
        seq=seq,
        node=node,
        model="gemma-test",
        system_sha="abc",
        messages=[{"role": "user", "content": "Combien ?"}],
        response="{}",
        error=None,
        input_tokens=500,
        output_tokens=20,
        seconds=1.25,
    )


@pytest.fixture
def report_inputs() -> dict[str, Any]:
    notes = [
        NoteView(
            question_id="q01", text=None, expected="16 retours, TH-72", observation="trop long", updated_at=T0
        )
    ]
    answers = [
        _answer(1, 11, grade=4, comment="juste"),
        _answer(2, None),  # its run was deleted since
        _answer(3, 13),  # its thread was deleted: texts erased
    ]
    runs = {
        11: RunCalls(
            run_id=11, erased=False, calls=[_call(1, "agent"), _call(2, "agent"), _call(3, "answer")]
        ),
        13: RunCalls(run_id=13, erased=True, calls=[_call(1, "answer")]),
    }
    return {
        "qs": question_set(
            question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?")
        ),
        "session": session(),
        "notes": notes,
        "answers": answers,
        "runs": runs,
        "prompts": {"abc": "Tu es René."},
        "exported_at": T0,
    }


def test_the_json_report_holds_every_attempt_its_calls_and_why_calls_are_missing(
    report_inputs: dict[str, Any],
) -> None:
    data = build(**report_inputs).model_dump(mode="json")

    q01, q02 = data["questions"]
    assert (q01["po_expected"], q01["observation"], q01["expected_tools"]) == (
        "16 retours, TH-72",
        "trop long",
        ["get_themes"],
    )
    assert q01["expected"]["cites"][0]["ids"] == [72]
    first, gone, erased = q01["attempts"]
    assert (first["attempt"], first["answer"]["grade"], len(first["calls"]), first["calls_note"]) == (
        1,
        4,
        3,
        None,
    )
    assert (gone["attempt"], gone["calls"], gone["calls_note"]) == (2, None, RUN_GONE)
    assert (erased["attempt"], erased["calls_note"], erased["calls"][0]["input_tokens"]) == (3, ERASED, 500)
    assert q02["attempts"] == [] and data["conversations"] == []
    assert data["session"]["name"] == "gemma-test-3f9a" and data["session"]["model"] == "gemma-test"
    assert data["system_prompts"] == {"abc": "Tu es René."}
    assert data["set"]["state"]["analysis_run"] == 280


def test_a_turn_that_never_started_says_it_has_no_run() -> None:
    refused = _answer(1, None).model_copy(update={"thread_id": None, "status": BenchStatus.FAILED})
    report = build(question_set(), session(), [], [refused], {}, {}, T0)
    assert report.questions[0].attempts[0].calls_note == NO_RUN


def test_the_markdown_report_reads_question_by_question(report_inputs: dict[str, Any]) -> None:
    md = as_markdown(build(**report_inputs))

    assert md.startswith("# Bench session · gemma-test-3f9a\n")
    assert "- Model: local · gemma-test · alone" in md
    assert "## q01 · objects · theme-size" in md and "## q02 · objects · theme-size" in md
    assert "- Expected figure: retours du thème = 16" in md
    assert "- Expected cite: thème « Journal d'audit » (theme:72)" in md
    assert "- PO's expected answer: 16 retours, TH-72" in md and "- PO's observation: trop long" in md
    assert "#### Attempt 1 · local · gemma-test" in md and "#### Attempt 3 · local · gemma-test" in md
    assert "## Conversations" not in md  # nothing was asked in a conversation
    assert "- Model calls: 3: agent: 2 (2.5 s), answer: 1 (1.2 s)" in md
    assert f"- Model calls: {RUN_GONE}" in md
    assert f"({ERASED})" in md
    assert "- Grade: 4 🙂 OK · juste" in md and "- Grade: not graded" in md
    assert "> Le thème TH-72 compte 16 retours." in md
    assert "Not asked yet." in md
    assert "Tu es René." not in md  # the instructions stay in the JSON


def test_the_report_header_names_the_set_by_its_title_and_id_and_the_session_by_its_name(
    report_inputs: dict[str, Any],
) -> None:
    assert f"- Set: {SET_ID} (written" in as_markdown(build(**report_inputs))  # no title: the id alone
    assert "- Description:" not in as_markdown(build(**report_inputs))
    titled = report_inputs | {
        "qs": report_inputs["qs"].model_copy(update={"title": "Tailles des thèmes"}),
        "session": session(description="gemma4 testing toolv1"),
    }
    md = as_markdown(build(**titled))
    assert f"- Set: Tailles des thèmes · {SET_ID} (written" in md
    assert "- Description: gemma4 testing toolv1" in md
    assert "- Session 1, started" in md
    assert build(**titled).set.title == "Tailles des thèmes"


def test_the_report_reads_each_conversation_in_order_and_points_its_questions_to_it(
    report_inputs: dict[str, Any],
) -> None:
    def turn(answer_id: int, question_id: str, n: int, thread: str) -> AnswerView:
        return _answer(answer_id, None, turn=n, thread_id=thread, question_id=question_id)

    refused = _answer(4, None, thread_id=None, status=BenchStatus.FAILED, error="model refused")
    answers = [
        turn(1, "q01", 1, "ta"),
        turn(2, "q02", 2, "ta"),
        turn(3, "q02", 1, "tb"),  # after « New conversation »
        refused,  # refused before it reached a thread: listed with its question
    ]
    report = build(
        **{
            **report_inputs,
            "session": session(BenchMode.CONVERSATION),
            "answers": answers,
            "notes": [],
            "runs": {},
        }
    )

    assert [
        (c.number, c.thread_id, [(t.turn, t.question_id) for t in c.turns]) for c in report.conversations
    ] == [
        (1, "ta", [(1, "q01"), (2, "q02")]),
        (2, "tb", [(1, "q02")]),
    ]
    q01, q02 = report.questions
    assert [a.answer.id for a in q01.attempts] == [4] and q02.attempts == []  # outside a conversation only
    assert q01.attempts[0].attempt == 2  # q01's second ask in the session
    assert report.conversations[1].turns[0].attempt.attempt == 2  # q02's second ask

    md = as_markdown(report)
    order = [
        "- Model: local · gemma-test · conversation",
        "## Conversations",
        "### Conversation 1 · thread ta",
        "#### Turn 1 · q01 · local · gemma-test",
        "#### Turn 2 · q02 · local · gemma-test",
        "### Conversation 2 · thread tb",
        "## Questions",
        "## q01 · objects · theme-size",
        "- In conversations: conversation 1, turn 1",
        "#### Attempt 2 · local · gemma-test",
        "## q02 · objects · theme-size",
        "- In conversations: conversation 1, turn 2; conversation 2, turn 1",
    ]
    assert all(line in md for line in order)
    assert [md.index(line) for line in order] == sorted(md.index(line) for line in order)
    assert "Not asked yet." not in md  # q02 was asked, in conversations only


def test_an_alone_session_lists_every_attempt_under_its_question_and_no_conversation(
    report_inputs: dict[str, Any],
) -> None:
    report = build(**report_inputs)
    assert report.conversations == [] and len(report.questions[0].attempts) == 3


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def test_the_export_route_serves_both_formats_as_downloads(bench: Bench) -> None:
    sid = bench.session(limit=1)
    bench.settle(sid)
    name = bench.detail(sid)["session"]["name"]
    url = f"/console/bench/sessions/{sid}/export"

    md = bench.client.get(url, params={"format": "md"})
    js = bench.client.get(url, params={"format": "json"})
    assert md.status_code == 200, md.text
    assert md.headers["content-type"].startswith("text/markdown")
    assert f'filename="bench-{name}.md"' in md.headers["content-disposition"]
    assert f'filename="bench-{name}.json"' in js.headers["content-disposition"]
    assert md.text.startswith(f"# Bench session · {name}\n")
    assert f"- Model calls: {RUN_GONE}" in md.text  # the fake run is not in the store's run log
    (attempt,) = js.json()["questions"][0]["attempts"]
    assert attempt["answer"]["refs"] == ["TH-72"] and attempt["answer"]["variant"] == "fake-v1"
    assert "run_stats" not in attempt["answer"]  # the target's own, never served
    assert js.json()["questions"][1]["attempts"] == []
    assert bench.client.get(url, params={"format": "pdf"}).status_code == 422
    assert bench.client.get("/console/bench/sessions/999/export").status_code == 404
