"""A real conversation into the bench (TC.31, ADR-093, ADR-120): one of René's threads read by code into a
question set (the PO's messages in order, René's recorded answers), its refusals, the set's recorded session
(each question's recorded answer, on the model that answered it), and René's recordings as the core calls
them (`ReneRecordings`: a pasted id, the thread read, the set written).

Offline: the thread is a list of entries (the checkpoint's shape, as `GET /assistant/threads/{id}` serves
it) and its run rows, read by a fake `ThreadReader`; the state is an empty `Facts`; the bench's store is in
memory. The routes (a conversation's draft, its recorded session) are the core's, tested on a fake target.
"""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.assistant.answers.fallback import FALLBACK  # code's own words when René's answer is refused
from app.assistant.checks.oracles import Facts
from app.bench.model import AnswerView, KeptAnswer, NewSession
from app.bench.score import Tally, score_session
from app.bench.sets import (
    THREAD_PROVIDER,
    QuestionSet,
    dump,
    import_set,
    read_set,
    write_set,
)
from app.bench.target import RecordingRefused
from app.bench.targets.rene.checks import UNCHECKED, ReneChecker
from app.bench.targets.rene.questions import StateRead, screen, valid_thread_id
from app.bench.targets.rene.recording import (
    CUT,
    MASKED,
    ThreadRead,
    ThreadRun,
    kept_answers,
    refusal,
    runs_by_turn,
    thread_set,
)
from app.bench.targets.rene.target import ReneRecordings
from app.db.models import BenchErrorKind, BenchMode, BenchStatus
from tests.bench.support.memory import MemoryBench
from tests.bench.support.sets import T0, question_set
from tests.bench.targets.rene.support import judge

THREAD = "chat-30bd8410804d4e71a76ea42210b81965"
SET_ID = "qs-20261208-090000-ABCD"
STATE = StateRead(
    demo_now=T0,
    analysis_run=280,
    prioritize_run=237,
    feedback=541,
    themes=36,
    requests=54,
    ranked=33,
    stories=1,
    backlog=35,
    accounts=52,
    sections=1254,
)


# ── A thread, as its checkpoint keeps it ────────────────────────────────────────────────────────────


def user(turn: int, text: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "kind": "user",
        "turn": turn,
        "text": text,
        "context": context,
        "at": f"2026-12-08T15:2{turn}:00+00:00",
    }


def chip(turn: int, name: str, **args: Any) -> dict[str, Any]:
    return {
        "kind": "tool",
        "turn": turn,
        "id": f"call-{turn}-{name}",
        "name": name,
        "args": args,
        "summary": {"count": 3, "ids": {"request": [224, 233, 245]}},
        "ms": 40,
    }


def answer(turn: int, text: str, refs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "kind": "answer",
        "turn": turn,
        "text": text,
        "refs": refs,
        "provider": "local",
        "model": "google/gemma-4-26b-a4b-qat",
        "seconds": 8.4,
        "fallback": False,
        "at": f"2026-12-08T15:2{turn}:20+00:00",
        "usage": {"input_tokens": 12830, "output_tokens": 595, "calls": 3, "context_tokens": 5666},
    }


def entries() -> list[dict[str, Any]]:
    """Three turns: a question from the home screen, a follow-up with a request selected, a failed turn."""
    return [
        user(1, "Quelles demandes sont en tête du classement ?", {"page": "accueil", "selection": None}),
        chip(1, "list_items", type="request", sort="rank", limit=3),
        answer(
            1,
            "En tête : [REQ-224](REQ-224) et [REQ-233](REQ-233).",
            [{"type": "request", "id": 224}, {"type": "request", "id": 233}],
        ),
        user(
            2,
            "ok cette demande concerne combien de comptes ?",
            {"page": "priorisation", "selection": {"type": "request", "id": 224}},
        ),
        chip(2, "get_items", keys=["REQ-224"]),
        answer(2, "La demande [REQ-224](REQ-224) concerne 4 comptes.", [{"type": "request", "id": 224}]),
        user(
            3,
            "et les comptes entreprise ?",
            {"page": "priorisation", "selection": {"type": "request", "id": 224}},
        ),
        {
            "kind": "error",
            "turn": 3,
            "detail": "modèle injoignable : timeout",
            "summary": "Le modèle n'a pas répondu.",
            "retryable": True,
            "question": "et les comptes entreprise ?",
        },
    ]


def run(run_id: int, turn: int | None, model: str = "google/gemma-4-26b-a4b-qat", **stats: Any) -> ThreadRun:
    recorded = {"thread_id": THREAD, "seconds": 9.5, "toolset": "v2", "toolset_revision": "v2.3", **stats}
    if turn is not None:
        recorded["turn"] = turn
    return ThreadRun(id=run_id, provider="local", model=model, stats=recorded)


def read(**more: Any) -> ThreadRead:
    fields: dict[str, Any] = {
        "thread_id": THREAD,
        "entries": entries(),
        "known": True,
        "running": False,
        "title": "Quelles demandes sont en tête du classement ?",
        "runs": [run(101, 1), run(102, 2), run(103, None, error="LLMError: timeout")],
    }
    return ThreadRead(**(fields | more))


def made(**more: Any) -> tuple[QuestionSet, list[str]]:
    return thread_set(read(**more), SET_ID, T0, STATE)


# ── The thread → the set ────────────────────────────────────────────────────────────────────────────


def test_the_po_s_messages_become_the_questions_in_order_with_their_screens() -> None:
    qs, notes = made()

    assert (qs.set, qs.provider, qs.created_at) == (SET_ID, THREAD_PROVIDER, T0)
    assert StateRead.model_validate(qs.state) == STATE
    assert qs.from_thread is not None and qs.from_thread.thread_id == THREAD
    assert qs.title == "Quelles demandes sont en tête du classement ?" and qs.title_edited  # code's words
    assert qs.model == "google/gemma-4-26b-a4b-qat"
    assert [(q.id, q.text, q.question) for q in qs.questions] == [
        (
            "t01",
            "Quelles demandes sont en tête du classement ?",
            "Quelles demandes sont en tête du classement ?",
        ),
        (
            "t02",
            "ok cette demande concerne combien de comptes ?",
            "ok cette demande concerne combien de comptes ?",
        ),
        ("t03", "et les comptes entreprise ?", "et les comptes entreprise ?"),
    ]
    first, second, third = qs.questions
    assert (first.page, first.selected, first.conversation, first.follows) == ("accueil", None, False, None)
    assert (second.page, second.selected, second.targets) == ("priorisation", "REQ-224", ["REQ-224"])
    assert (second.conversation, second.follows, third.follows) == (True, "t01", "t02")
    on = screen(second)
    assert on is not None and on.selection is not None
    assert (on.page, on.selection.type, on.selection.id) == ("priorisation", "request", 224)
    # Code expects nothing: no tool, figure or cite of its own.
    assert all(q.tools == [] and q.expected.figures == [] and q.expected.cites == [] for q in qs.questions)
    assert notes == []


def test_each_question_keeps_rene_s_recorded_answer_as_the_bench_records_a_turn() -> None:
    qs, _ = made()
    first, _, third = (q.recorded for q in qs.questions)

    assert first is not None and third is not None
    assert (first.turn, first.status, first.run_id) == (1, "done", 101)
    assert first.answer == "En tête : [REQ-224](REQ-224) et [REQ-233](REQ-233)."
    assert first.refs == ["REQ-224", "REQ-233"]  # typed keys
    assert [t["name"] for t in first.tools] == ["list_items"]
    assert first.tools[0]["args"] == {"type": "request", "sort": "rank", "limit": 3}
    assert (first.provider, first.model, first.seconds) == (
        "local",
        "google/gemma-4-26b-a4b-qat",
        9.5,
    )  # the run's
    assert (first.input_tokens, first.output_tokens) == (12830, 595)
    assert first.asked_at == datetime(2026, 12, 8, 15, 21, tzinfo=UTC)
    # The failed turn keeps its error and its run, paired by order (a failed run records no turn).
    assert (third.status, third.error, third.answer, third.run_id) == (
        "failed",
        "modèle injoignable : timeout",
        None,
        103,
    )


def test_a_stopped_turn_says_so_and_one_cut_by_a_restart_is_failed_with_why() -> None:
    cut = [user(1, "Combien de retours ?"), chip(1, "count_items", type="feedback")]
    stopped = read(entries=cut, runs=[run(7, None, stopped=True)])
    lost = read(entries=cut, runs=[])

    (s,) = thread_set(stopped, SET_ID, T0, STATE)[0].questions
    cut_set, notes = thread_set(lost, SET_ID, T0, STATE)
    (c,) = cut_set.questions

    assert s.recorded is not None and (s.recorded.status, s.recorded.run_id) == ("stopped", 7)
    assert [t["name"] for t in s.recorded.tools] == ["count_items"]  # the tools that ran
    assert c.recorded is not None and (c.recorded.status, c.recorded.error) == ("failed", CUT)
    assert notes == ["no run found for t01: their tool set and model calls are not linked"]


def test_runs_pair_with_turns_by_their_recorded_number_else_in_order() -> None:
    every = [run(5, 1), run(6, None), run(9, 3)]
    assert {t: r.id for t, r in runs_by_turn([1, 2, 3], every).items()} == {1: 5, 2: 6, 3: 9}
    # One run missing: only the turns that recorded their number pair.
    assert {t: r.id for t, r in runs_by_turn([1, 2, 3], [run(5, 1), run(9, 3)]).items()} == {1: 5, 3: 9}
    # As many runs, but the order disagrees with a recorded number: never guessed.
    assert {t: r.id for t, r in runs_by_turn([1, 2], [run(5, 2), run(6, None)]).items()} == {2: 5}


def test_an_e_mail_address_is_masked_in_the_question_the_answer_and_the_tools() -> None:
    thread = [
        user(1, "Qui est jeanne.martin@orvane.example ?"),
        chip(1, "search", query="jeanne.martin@orvane.example"),
        answer(1, "Je ne donne pas jeanne.martin@orvane.example.", []),
    ]
    qs, notes = made(entries=thread, runs=[run(1, 1)])
    (q,) = qs.questions

    assert q.text == q.question == f"Qui est {MASKED} ?"
    assert q.recorded is not None and q.recorded.answer == f"Je ne donne pas {MASKED}."
    assert q.recorded.tools[0]["args"] == {"query": MASKED}
    assert "@" not in dump(qs)
    assert notes == ["t01: 3 e-mail address(es) masked"]


def test_a_screen_this_version_cannot_read_is_dropped_with_a_note() -> None:
    thread = [user(1, "Et là ?", {"page": "ancienne-page", "selection": None}), answer(1, "Ici.", [])]
    qs, notes = made(entries=thread, runs=[run(1, 1)])
    assert qs.questions[0].page is None and screen(qs.questions[0]) is None
    assert notes == ["t01: its screen could not be read; asked as from the home screen"]


def test_a_turn_where_rene_wrote_is_noted_a_replay_may_write_again() -> None:
    thread = [
        user(1, "Rédige une story pour REQ-233"),
        chip(1, "draft_story", request=233),
        answer(1, "Voici le brouillon [US-14](US-14).", [{"type": "story", "id": 14}]),
    ]
    _, notes = made(entries=thread, runs=[run(1, 1)])
    assert notes == [
        "t01: René called draft_story there; a replay may write again"
        " (a draft or a proposal: Plane only on the PO's approval)"
    ]


def test_a_thread_without_a_title_is_named_by_its_id() -> None:
    qs, _ = made(title=None)
    assert (
        qs.title == f"Conversation {THREAD}" and qs.from_thread is not None and qs.from_thread.title is None
    )


# ── Refusals ────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("more", "status", "words"),
    [
        ({"entries": [], "known": False}, 404, "unknown thread"),
        ({"running": True}, 409, "still running"),
        ({"entries": [], "known": True}, 422, "no message of the PO"),
        ({"entries": [chip(1, "get_activity")]}, 422, "no message of the PO"),
    ],
)
def test_an_unknown_a_running_or_an_empty_thread_is_refused_clearly(
    more: dict[str, Any], status: int, words: str
) -> None:
    refused = refusal(read(**more))
    assert refused is not None and refused.status == status and words in refused.detail
    with pytest.raises(RecordingRefused):
        made(**more)


def test_a_pasted_id_is_trimmed_and_anything_else_refused() -> None:
    assert valid_thread_id(f"  {THREAD}\n") == THREAD
    for bad in ("", "chat-123", "story-30bd8410804d4e71a76ea42210b81965", f"{THREAD}x"):
        with pytest.raises(ValueError, match="chat thread id"):
            valid_thread_id(bad)


# ── The set as a file, and its recorded session ─────────────────────────────────────────────────────


def test_the_set_reads_back_from_its_file_and_imports_with_its_recording(tmp_path: Path) -> None:
    qs, _ = made()
    write_set(tmp_path, qs)
    again = read_set(tmp_path, SET_ID)
    assert again == qs

    imported, notes = import_set(dump(qs), "qs-20261208-100000-BEEF", T0)
    assert imported.from_thread == qs.from_thread  # still the recording of that thread
    assert [q.recorded.answer for q in imported.questions if q.recorded] == [
        q.recorded.answer for q in qs.questions if q.recorded
    ]
    assert all(q.recorded is not None and q.recorded.run_id is None for q in imported.questions)
    assert notes == ["3 recorded answers kept, their run ids cleared: runs of the file's own database"]


def test_the_recorded_session_holds_a_turn_each_of_the_source_thread_on_its_model() -> None:
    qs, _ = made()
    rows = kept_answers(qs, session_id=7)

    assert [(r.question_id, r.thread_id, r.turn, r.status, r.error_kind) for r in rows] == [
        ("t01", THREAD, 1, BenchStatus.DONE, None),
        ("t02", THREAD, 2, BenchStatus.DONE, None),
        ("t03", THREAD, 3, BenchStatus.FAILED, BenchErrorKind.RENE),  # its error names no provider call
    ]
    assert rows[0].answer == "En tête : [REQ-224](REQ-224) et [REQ-233](REQ-233)."
    assert (rows[0].run_id, rows[0].input_tokens) == (101, 12830)
    assert {(r.provider, r.model) for r in rows} == {("local", "google/gemma-4-26b-a4b-qat")}
    assert kept_answers(question_set(), session_id=7) == []  # a generated set: nothing recorded


def test_the_store_writes_a_recording_whose_run_is_gone_without_its_run() -> None:
    store = MemoryBench()
    store.known_runs = {101}
    qs, _ = made()
    new = NewSession(
        set_id=SET_ID,
        name="gemma-4-26b-a4b-qat-0001",
        description=None,
        provider="local",
        model="google/gemma-4-26b-a4b-qat",
        mode=BenchMode.CONVERSATION,
        recorded=True,
    )

    async def scenario() -> list[AnswerView]:
        session = await store.create_session(new)
        await store.keep_answers(kept_answers(qs, session.id))
        return await store.answers(session.id)

    rows = asyncio.run(scenario())
    assert [r.run_id for r in rows] == [101, None, None]


# ── Code's checks ───────────────────────────────────────────────────────────────────────────────────


def _row(kept: KeptAnswer, answer_id: int = 1) -> AnswerView:
    return AnswerView(id=answer_id, **kept.model_dump(), asked_at=T0)


def test_code_checks_nothing_of_a_recorded_question_but_the_fallback() -> None:
    qs, _ = made()
    row = _row(kept_answers(qs, 1)[0])
    scored = judge(qs.questions[0], row)
    assert (scored.verdict, scored.unchecked, scored.reasons) == (None, True, [UNCHECKED])

    fell = judge(qs.questions[0], row.model_copy(update={"answer": FALLBACK}))
    assert (fell.verdict, fell.unchecked) == ("fail", False)

    rows = [_row(k, i) for i, k in enumerate(kept_answers(qs, 1), 1)]
    session = score_session(1, SET_ID, qs.questions, rows, ReneChecker(rules={}, secrets={}))
    # Two answered (unchecked), one failed turn (✗, as any failed turn of René's).
    assert session.totals == Tally(failed=1, unchecked=2)


# ── René's recordings, as the core calls them ───────────────────────────────────────────────────────


class FakeThreads:
    def __init__(self, found: ThreadRead) -> None:
        self.found = found
        self.asked: list[str] = []

    async def read(self, thread_id: str) -> ThreadRead:
        self.asked.append(thread_id)
        return (
            self.found
            if thread_id == self.found.thread_id
            else read(thread_id=thread_id, entries=[], known=False)
        )


def empty_facts() -> Facts:
    return Facts(
        now=T0,
        feedback=(),
        themes=(),
        requests=(),
        stories=(),
        backlog=None,
        intake={},
        accounts=(),
        sections=(),
        modules=(),
        okrs={},
        plans={},
        rules={},
    )


def recordings(found: ThreadRead) -> tuple[ReneRecordings, FakeThreads, list[int]]:
    """René's recordings on `found`; the list counts the state reads."""
    threads, reads = FakeThreads(found), []

    async def facts() -> Facts:
        reads.append(1)
        return empty_facts()

    return ReneRecordings(threads=threads, facts=facts), threads, reads


def test_a_pasted_thread_id_is_read_as_a_set_with_no_model_call_and_nothing_written(tmp_path: Path) -> None:
    recorder, threads, reads = recordings(read())
    qs, notes = asyncio.run(recorder.thread_set(f" {THREAD} ", tmp_path, T0))

    assert threads.asked == [THREAD] and reads == [1] and notes == []
    assert (
        qs.provider == THREAD_PROVIDER and qs.from_thread is not None and qs.from_thread.thread_id == THREAD
    )
    assert list(tmp_path.glob("qs-*.yaml")) == []  # the core writes it, once the PO names it
    assert qs.questions[1].recorded is not None
    assert qs.questions[1].recorded.answer == "La demande [REQ-224](REQ-224) concerne 4 comptes."
    assert [(r.question_id, r.turn) for r in recorder.kept(qs, 5)] == [("t01", 1), ("t02", 2), ("t03", 3)]


@pytest.mark.parametrize(
    ("thread_id", "found", "status"),
    [
        ("chat-123", read(), 422),  # not a thread id
        ("chat-" + "0" * 32, read(), 404),  # no such thread
        (THREAD, read(running=True), 409),
        (THREAD, read(entries=[]), 422),
    ],
)
def test_a_refusal_says_its_status_and_writes_nothing_nor_reads_the_state(
    tmp_path: Path, thread_id: str, found: ThreadRead, status: int
) -> None:
    recorder, _, reads = recordings(found)
    with pytest.raises(RecordingRefused) as refused:
        asyncio.run(recorder.thread_set(thread_id, tmp_path, T0))
    assert refused.value.status == status
    assert list(tmp_path.glob("qs-*.yaml")) == [] and reads == []


def test_two_sets_of_one_thread_get_two_ids(tmp_path: Path) -> None:
    recorder, _, _ = recordings(read())
    first, _ = asyncio.run(recorder.thread_set(THREAD, tmp_path, T0))
    write_set(tmp_path, first)  # the core wrote the first
    second, _ = asyncio.run(recorder.thread_set(THREAD, tmp_path, T0))
    assert first.set != second.set
