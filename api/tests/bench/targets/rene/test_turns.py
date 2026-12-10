"""René's chat as the bench drives it (`LiveTurns`, his `BenchTarget.ask`): a bench question is a real turn
of René's chat, on the session's model, with its screen; its end says whom to blame when it failed (ADR-096).

Offline. First on fakes for the hub, the router and the runs: the `error` event's cause, a lost stream, our
own refusal of the model, a thread gone. Then real turns of the assistant graph on a scripted model (the
graph tests' `Chat`): a question alone opens a fresh console thread; a conversation's next question is the
next turn of that thread; a question with a page is sent with it.
"""

import asyncio
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import HTTPException
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.checkpoint import read_entries
from app.assistant.hub import AssistantHub
from app.bench.target import AskInput, Started, TurnRefused, TurnResult
from app.bench.targets.rene import turns as live
from app.bench.targets.rene.ending import RunRecord
from app.bench.targets.rene.turns import GONE, LOST, LiveTurn, LiveTurns, message_of
from app.db.models import BenchErrorKind, BenchStatus
from app.questiongen.store import SetQuestion
from tests.assistant.support.chat import STOP, Chat, MemoryRuns
from tests.bench.support.sets import question
from tests.support.fakes import MemoryThreads, answer_json, tool_call, with_usage

KIND = BenchErrorKind
PAYMENT = "modèle injoignable : mistral: HTTPStatusError: Error response 402 … Out of credits"
THREAD = "chat-" + "1" * 32
BEGUN = Started(thread_id=THREAD, turn=1, run_id=7, provider="mistral", model="m")


def ask(
    q: SetQuestion, provider: str = "local", model: str = "gemma-test", thread: str | None = None
) -> AskInput:
    return AskInput(question=q, text=q.text, provider=provider, model=model, thread_id=thread)


# ── The message ─────────────────────────────────────────────────────────────────────────────────────


def test_the_bench_message_carries_the_session_s_provider_and_model_and_no_tool_set() -> None:
    message = message_of("Combien ?", None, "mistral", "mistral-small-test")
    assert (message.text, message.provider, message.model, message.context, message.tools) == (
        "Combien ?",
        "mistral",
        "mistral-small-test",
        None,
        None,  # no tool set named: the app's own, as the product chat (ADR-120)
    )


# ── On fakes: how a turn ends, and what refuses it ──────────────────────────────────────────────────


class Hub:
    def __init__(self, events: list[dict[str, Any] | None]) -> None:
        self.events = events

    async def subscribe(self, thread_id: str) -> Any:
        for event in self.events:
            yield event


class Runs:
    async def run(self, run_id: int) -> RunRecord | None:
        return RunRecord(provider="mistral", model="m", stats={})


class Router:
    def __init__(self, why: str | None = None) -> None:
        self.why = why

    def refusal(self, name: str, model: str | None = None) -> str | None:
        return self.why


def ctx() -> Any:
    return cast(Any, SimpleNamespace(checkpointer=InMemorySaver()))


def ended(events: list[dict[str, Any] | None]) -> TurnResult:
    turn = LiveTurn(hub=cast(Any, Hub(events)), ctx=ctx(), runs=Runs(), begun=BEGUN)
    return asyncio.run(turn.result())


def fake_turns(why: str | None = None) -> LiveTurns:
    return LiveTurns(
        hub=cast(Any, Hub([])), ctx=ctx(), llm=cast(Any, Router(why)), threads=cast(Any, None), runs=Runs()
    )


@pytest.mark.parametrize(
    ("cause", "kind"), [("provider", KIND.PROVIDER), ("timeout", KIND.TIMEOUT), (None, KIND.RENE)]
)
def test_the_chat_s_error_event_says_whom_to_blame(cause: str | None, kind: BenchErrorKind) -> None:
    error = {"type": "error", "detail": PAYMENT, "retryable": True} | ({"cause": cause} if cause else {})
    result = ended([None, error, {"type": "done", "reason": "failed"}])
    assert (result.status, result.error, result.error_kind) == (BenchStatus.FAILED, PAYMENT, kind)
    assert (result.provider, result.model) == ("mistral", "m")  # the run's


def test_a_stream_that_ends_without_done_lost_the_turn() -> None:
    result = ended([])
    assert (result.status, result.error, result.error_kind) == (BenchStatus.FAILED, LOST, KIND.INTERRUPTED)


def test_our_own_refusal_of_the_model_is_rene_s_and_opens_no_thread() -> None:
    with pytest.raises(TurnRefused) as refused:
        asyncio.run(
            fake_turns(why="mistral: not configured").start(ask(question("q01", "?"), "mistral", "m"))
        )
    assert refused.value.kind == KIND.RENE and "not configured" in str(refused.value)


def test_a_provider_rene_does_not_run_is_refused_as_his() -> None:
    with pytest.raises(TurnRefused) as refused:
        asyncio.run(fake_turns().start(ask(question("q01", "?"), "elsewhere", "m")))
    assert refused.value.kind == KIND.RENE and "elsewhere" in str(refused.value)


def test_a_thread_gone_is_interrupted(monkeypatch: pytest.MonkeyPatch) -> None:
    async def gone(*args: Any) -> int:
        raise HTTPException(status_code=404, detail="unknown thread")

    monkeypatch.setattr(live, "start_turn", gone)
    with pytest.raises(TurnRefused) as refused:
        asyncio.run(fake_turns().start(ask(question("q01", "?"), "mistral", "m", thread=THREAD)))
    assert (str(refused.value), refused.value.kind) == (GONE, KIND.INTERRUPTED)


# ── Real turns of René's chat, on a scripted model ──────────────────────────────────────────────────


class RunsOf:
    """The run reader over the graph tests' run log."""

    def __init__(self, runs: MemoryRuns) -> None:
        self._runs = runs

    async def run(self, run_id: int) -> RunRecord | None:
        found = self._runs.runs.get(run_id)
        if found is None:
            return None
        return RunRecord(provider=found["provider"], model=found["model"], stats=found["stats"])


def real_turns(
    chat: Chat, *asked: SetQuestion, conversation: bool = False
) -> tuple[list[tuple[Started, TurnResult]], MemoryThreads, list[list[dict[str, Any]]]]:
    """`asked` as turns of René's chat, one after the other (each a fresh thread, or one conversation);
    each turn's start and result, the threads' history, and each thread's entries."""
    threads = MemoryThreads(chat.runs.runs)

    async def scenario() -> tuple[list[tuple[Started, TurnResult]], list[list[dict[str, Any]]]]:
        context = chat.context()
        turns = LiveTurns(
            hub=AssistantHub(), ctx=context, llm=context.router, threads=threads, runs=RunsOf(chat.runs)
        )
        out: list[tuple[Started, TurnResult]] = []
        thread: str | None = None
        for q in asked:
            turn = await turns.start(ask(q, thread=thread))
            out.append((turn.started, await turn.result()))
            thread = turn.started.thread_id if conversation else None
        ids = list(dict.fromkeys(s.thread_id for s, _ in out))
        return out, [await read_entries(context.checkpointer, t) for t in ids]

    results, entries = asyncio.run(scenario())
    return results, threads, entries


def test_a_bench_question_is_a_real_turn_of_a_fresh_console_thread() -> None:
    chat = Chat(
        with_usage(tool_call("search", scope="feedback", query="Gantt"), 1200, 20),
        with_usage(STOP, 1500, 2),
        with_usage(answer_json("Deux retours : [FB-101](FB-101), [FB-102](FB-102)."), 1800, 60),
    )
    [(begun, result)], threads, _ = real_turns(chat, question("q01", "Combien de retours au thème 72 ?"))

    assert (begun.turn, begun.run_id, begun.provider, begun.model) == (1, 1, "local", "gemma-test")
    assert result.status == BenchStatus.DONE
    assert result.answer == "Deux retours : [FB-101](FB-101), [FB-102](FB-102)."
    assert result.refs == ["FB-101", "FB-102"]
    assert [(t["name"], t.get("auto", False)) for t in result.tools] == [
        ("get_items", True),  # TH-72, named in the question: fetched by code first
        ("search", False),
    ]
    assert (result.input_tokens, result.output_tokens) == (4500, 82)
    assert (result.provider, result.model) == ("local", "gemma-test")
    assert result.seconds == chat.runs.runs[1]["stats"]["seconds"]
    assert threads.rows[begun.thread_id].origin == "console"


def test_a_conversation_asks_its_questions_as_turns_of_one_real_thread() -> None:
    # Turn 1: TH-72 prefetched by code, no tool, the answer. Turn 2 names nothing to prefetch: René's agent is
    # reminded once to call a tool (`assistant_nudge`) before its second « no tool » goes to the answer.
    chat = Chat(STOP, answer_json("Seize retours."), STOP, STOP, answer_json("Douze retours."))
    first, second = question("q01", "Combien de retours au thème 72 ?"), question("q02", "Et le 73 ?")
    results, threads, [entries] = real_turns(chat, first, second, conversation=True)

    assert [(s.turn, r.status, r.answer) for s, r in results] == [
        (1, BenchStatus.DONE, "Seize retours."),
        (2, BenchStatus.DONE, "Douze retours."),
    ]
    (thread_id,) = {s.thread_id for s, _ in results}
    assert threads.rows[thread_id].origin == "console"
    assert [e["text"] for e in entries if e["kind"] == "user"] == [
        "Combien de retours au thème 72 ?",
        "Et le 73 ?",
    ]  # one thread: René had the first question in view when asked the second


def test_a_question_asked_from_a_screen_is_sent_with_its_page_and_selection() -> None:
    """As the app sends a screen to René (`Message.context`): the page, and the object selected on it."""
    on_screen = question("q01", "Ce thème, il monte ?").model_copy(
        update={"page": "insights", "selection": "th", "selected": "TH-72"}
    )
    plain = question("q02", "Combien de thèmes ?")
    chat = Chat(STOP, answer_json("Oui."), STOP, STOP, answer_json("Trente-six."))
    _, _, [first, second] = real_turns(chat, on_screen, plain)

    sent = [e.get("context") for e in (*first, *second) if e["kind"] == "user"]
    assert sent == [{"page": "insights", "selection": {"type": "theme", "id": 72}}, None]
