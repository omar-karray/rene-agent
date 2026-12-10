"""A real conversation into the workbench (TC.31, ADR-093): one of René's threads read by code into a question
set (the PO's messages in order, René's recorded answers), its refusals, and a session on it where René A is
the recording, never asked again, and René B replays it in one conversation.

Offline: the thread is a list of entries (the checkpoint's shape, as `GET /assistant/threads/{id}`
serves it) and its run rows, read by a fake `ThreadReader`; the bench's store is in memory
(`test_bench.MemoryBench`), the turns scripted (`test_bench.FakeTurns`).
"""

import asyncio
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from app.assistant.answers.fallback import FALLBACK  # code's own words when René's answer is refused
from app.assistant.checks.oracles import Facts
from app.bench.model import AnswerView, KeptAnswer
from app.bench.recording import (
    CUT,
    MASKED,
    RECORDED_SLOT,
    ThreadRead,
    ThreadRefused,
    ThreadRun,
    kept_answers,
    refusal,
    runs_by_turn,
    thread_set,
    valid_thread_id,
)
from app.bench.routes import (
    get_bench_runner,
    get_bench_store,
    get_bench_turns,
    get_bench_withdraw,
    get_thread_reader,
)
from app.bench.runner import BenchRunner
from app.bench.score import UNCHECKED, Tally, score_answer, score_session
from app.core.llm import LLMRouter
from app.db.models import BenchMode, BenchSlot, BenchStatus
from app.main import app
from app.platform.llm import get_llm_router
from app.questiongen.routes import get_facts_reader, get_sets_dir
from app.questiongen.store import (
    THREAD_PROVIDER,
    QuestionSet,
    StateRead,
    dump,
    import_set,
    read_set,
    write_set,
)
from tests.assistant.support.chat import Chat
from tests.bench.support.runner import BENCH_ENV, T0, FakeTurns, MemoryBench, question, question_set, recorder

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

    assert (qs.set, qs.provider, qs.created_at, qs.state) == (SET_ID, THREAD_PROVIDER, T0, STATE)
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
    screen = second.screen()
    assert screen is not None and screen.selection is not None
    assert (screen.page, screen.selection.type, screen.selection.id) == ("priorisation", "request", 224)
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
    assert qs.questions[0].page is None and qs.questions[0].screen() is None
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
    with pytest.raises(ThreadRefused):
        made(**more)


def test_a_pasted_id_is_trimmed_and_anything_else_refused() -> None:
    assert valid_thread_id(f"  {THREAD}\n") == THREAD
    for bad in ("", "chat-123", "story-30bd8410804d4e71a76ea42210b81965", f"{THREAD}x"):
        with pytest.raises(ValueError, match="chat thread id"):
            valid_thread_id(bad)


# ── The set as a file, and as René A of a session ───────────────────────────────────────────────────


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


def test_rene_a_of_a_session_is_the_recording_a_turn_each_of_the_source_thread() -> None:
    qs, _ = made()
    rows = kept_answers(qs, session_id=7)

    assert [(r.question_id, r.slot, r.mode, r.thread_id, r.turn, r.status) for r in rows] == [
        ("t01", RECORDED_SLOT, BenchMode.CONVERSATION, THREAD, 1, BenchStatus.DONE),
        ("t02", RECORDED_SLOT, BenchMode.CONVERSATION, THREAD, 2, BenchStatus.DONE),
        ("t03", RECORDED_SLOT, BenchMode.CONVERSATION, THREAD, 3, BenchStatus.FAILED),
    ]
    assert rows[0].answer == "En tête : [REQ-224](REQ-224) et [REQ-233](REQ-233)."
    assert (rows[0].run_id, rows[0].input_tokens, rows[0].model) == (101, 12830, "google/gemma-4-26b-a4b-qat")
    assert kept_answers(question_set(), session_id=7) == []  # a generated set: nothing recorded


def test_the_store_writes_a_recording_whose_run_is_gone_without_its_run() -> None:
    store = MemoryBench()
    store.known_runs = {101}
    qs, _ = made()

    async def scenario() -> list[AnswerView]:
        session = await store.create_session(SET_ID, "x")
        await store.keep_answers(kept_answers(qs, session.id))
        return await store.answers(session.id)

    rows = asyncio.run(scenario())
    assert [r.run_id for r in rows] == [101, None, None]


# ── Code's score ────────────────────────────────────────────────────────────────────────────────────


def _row(kept: KeptAnswer, answer_id: int = 1) -> AnswerView:
    return AnswerView(id=answer_id, **kept.model_dump(), verdict=None, comment=None, asked_at=T0)


def test_code_scores_nothing_of_a_recorded_question_but_the_fallback() -> None:
    qs, _ = made()
    row = _row(kept_answers(qs, 1)[0])
    scored = score_answer(qs.questions[0], row)
    assert (scored.verdict, scored.unchecked, scored.reasons) == (None, True, [UNCHECKED])

    fell = score_answer(qs.questions[0], row.model_copy(update={"answer": FALLBACK}))
    assert (fell.verdict, fell.unchecked) == ("fail", False)

    session = score_session(
        1, SET_ID, qs.questions, [_row(k, i) for i, k in enumerate(kept_answers(qs, 1), 1)], {}, {}
    )
    # Two answered (unchecked), one failed turn (✗, as any failed turn).
    assert session.totals[BenchSlot.A] == Tally(failed=1, unchecked=2)


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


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


class Bench:
    def __init__(
        self, client: TestClient, store: MemoryBench, turns: FakeTurns, threads: FakeThreads, sets: Path
    ) -> None:
        self.client, self.store, self.turns, self.threads, self.sets = client, store, turns, threads, sets

    def thread_set(self) -> str:
        made = self.client.post("/console/bench/thread-sets", json={"thread_id": f" {THREAD} "})
        assert made.status_code == 201, made.text
        return str(made.json()["set"]["set"])

    def session(self, set_id: str) -> int:
        created = self.client.post("/console/bench/sessions", json={"set_id": set_id})
        assert created.status_code == 201
        return int(created.json()["id"])

    def settle(self, sid: int) -> dict[str, Any]:
        for _ in range(500):
            detail = self.client.get(f"/console/bench/sessions/{sid}").json()
            if detail["progress"] == {"queued": 0, "running": 0}:
                return dict(detail)
            time.sleep(0.005)
        raise AssertionError("the bench never settled")


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    async def facts() -> Facts:
        return empty_facts()

    store, runner, turns, threads = MemoryBench(), BenchRunner(), FakeTurns(), FakeThreads(read())
    store.known_runs = {101, 102, 103}
    scripted = Chat().model
    app.dependency_overrides.update(
        {
            get_sets_dir: lambda: tmp_path,
            get_bench_store: lambda: store,
            get_bench_runner: lambda: runner,
            get_bench_turns: lambda: turns,
            get_bench_withdraw: lambda: recorder([]),
            get_thread_reader: lambda: threads,
            get_facts_reader: lambda: facts,
            get_llm_router: lambda: LLMRouter(BENCH_ENV, models={"local": scripted, "mistral": scripted}),
        }
    )
    try:
        with TestClient(app) as client:
            yield Bench(client, store, turns, threads, tmp_path)
    finally:
        app.dependency_overrides.clear()


def test_pasting_a_thread_id_writes_a_thread_set_no_model_call(bench: Bench) -> None:
    made = bench.client.post("/console/bench/thread-sets", json={"thread_id": THREAD})

    assert made.status_code == 201
    body = made.json()
    assert body["source"] == {"thread_id": THREAD, "title": "Quelles demandes sont en tête du classement ?"}
    assert (body["set"]["questions"], body["set"]["thread"], body["notes"]) == (3, THREAD, [])
    raw = yaml.safe_load((bench.sets / f"{body['set']['set']}.yaml").read_text(encoding="utf-8"))
    assert raw["provider"] == "thread" and raw["from_thread"]["thread_id"] == THREAD
    assert bench.turns.started == []  # nothing asked
    listed = bench.client.get(f"/console/question-sets/sets/{body['set']['set']}").json()
    assert listed["questions"][1]["recorded"]["answer"] == "La demande [REQ-224](REQ-224) concerne 4 comptes."


@pytest.mark.parametrize(
    ("thread_id", "found", "status"),
    [
        ("chat-123", read(), 422),  # not a thread id
        ("chat-" + "0" * 32, read(), 404),  # no such thread
        (THREAD, read(running=True), 409),
        (THREAD, read(entries=[]), 422),
    ],
)
def test_the_route_refuses_clearly(bench: Bench, thread_id: str, found: ThreadRead, status: int) -> None:
    bench.threads.found = found
    refused = bench.client.post("/console/bench/thread-sets", json={"thread_id": thread_id})
    assert refused.status_code == status
    assert list(bench.sets.glob("qs-*.yaml")) == []


def test_a_session_on_a_thread_set_opens_with_rene_a_as_the_recording(bench: Bench) -> None:
    sid = bench.session(bench.thread_set())
    detail = bench.client.get(f"/console/bench/sessions/{sid}").json()

    assert detail["recording"]["slot"] == "a" and detail["recording"]["source"]["thread_id"] == THREAD
    chats_a = [q["chats"]["a"]["latest"] for q in detail["questions"]]
    assert [(a["status"], a["thread_id"], a["mode"], a["turn"]) for a in chats_a] == [
        ("done", THREAD, "conversation", 1),
        ("done", THREAD, "conversation", 2),
        ("failed", THREAD, "conversation", 3),
    ]
    assert all(q["chats"]["b"]["latest"] is None for q in detail["questions"])
    assert detail["conversations"]["a"] == {"number": 1, "thread_id": THREAD, "turns": 3}
    assert detail["session"]["answers"] == 3 and detail["session"]["models"]["a"] == [
        "google/gemma-4-26b-a4b-qat"
    ]


def test_rene_a_is_never_asked_again_and_rene_b_replays_in_one_conversation(bench: Bench) -> None:
    sid = bench.session(bench.thread_set())
    url = f"/console/bench/sessions/{sid}"
    local = {"provider": "local"}

    assert (
        bench.client.post(
            f"{url}/ask", json={"question_id": "t01", "slot": "a", "model": local, "mode": "conversation"}
        ).status_code
        == 409
    )
    assert (
        bench.client.post(
            f"{url}/ask-all", json={"chats": {"a": local, "b": local}, "mode": "conversation"}
        ).status_code
        == 409
    )
    assert (
        bench.client.post(f"{url}/ask-all", json={"chats": {"b": local}, "mode": "alone"}).status_code == 422
    )
    assert bench.turns.started == []

    replay = bench.client.post(f"{url}/ask-all", json={"chats": {"b": local}, "mode": "conversation"})
    assert replay.status_code == 202 and replay.json() == {"queued": 3, "skipped": []}
    detail = bench.settle(sid)

    # Asked in order, with the screen each was sent from, as turns 1 to 3 of one thread.
    assert [t for _, t in bench.turns.started] == [q["text"] for q in detail["questions"]]
    assert bench.turns.contexts[detail["questions"][1]["text"]] is not None
    b = [q["chats"]["b"]["latest"] for q in detail["questions"]]
    assert len({a["thread_id"] for a in b}) == 1 and [a["turn"] for a in b] == [1, 2, 3]
    assert all(q["chats"]["a"]["attempts"] == 1 for q in detail["questions"])  # A untouched

    # « New conversation » starts one in René B only: René A's stays the recording.
    assert bench.client.post(f"{url}/conversations").status_code == 201
    conversations = bench.client.get(url).json()["conversations"]
    assert conversations["a"]["thread_id"] == THREAD and conversations["b"]["thread_id"] is None


def test_a_set_relaunched_in_a_new_session_keeps_the_recording_as_rene_a(bench: Bench) -> None:
    set_id = bench.thread_set()
    first, second = bench.session(set_id), bench.session(set_id)
    for sid in (first, second):
        rows = [a for a in bench.store.answers_.values() if a.session_id == sid]
        assert [(a.slot, a.question_id) for a in rows] == [
            (BenchSlot.A, "t01"),
            (BenchSlot.A, "t02"),
            (BenchSlot.A, "t03"),
        ]


def test_a_generated_set_s_sessions_are_unchanged(bench: Bench) -> None:
    write_set(
        bench.sets,
        question_set(question("q01", "Combien de retours au thème 72 ?")).model_copy(update={"set": SET_ID}),
    )
    sid = bench.session(SET_ID)
    detail = bench.client.get(f"/console/bench/sessions/{sid}").json()
    assert detail["recording"] is None and detail["session"]["answers"] == 0
    asked = bench.client.post(
        f"/console/bench/sessions/{sid}/ask",
        json={"question_id": "q01", "slot": "a", "model": {"provider": "local"}},
    )
    assert asked.status_code == 202
