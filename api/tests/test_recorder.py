"""The step recorder (TC.3): per-node time and model calls, from LangGraph's own callbacks, offline."""

import asyncio
import itertools
from typing import Any, TypedDict, cast

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import Runnable, RunnableLambda
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ValidationError

from app.core.llm import LLMRouter
from app.runtime.recorder import StepRecorder


class State(TypedDict, total=False):
    loops: int


def build(model: GenericFakeChatModel, *, fail: bool = False):  # type: ignore[no-untyped-def]
    async def prepare(state: State) -> State:
        return {"loops": 0}

    async def ask(state: State) -> State:
        await model.ainvoke("première")  # no config passed, as LLMRouter calls the model
        await model.ainvoke("seconde")
        if fail:
            raise RuntimeError("boom")
        return {"loops": state.get("loops", 0) + 1}

    def again(state: State) -> str:  # a routing function: runs inside `ask`'s step, not a node
        return "ask" if state["loops"] < 3 else END

    graph = StateGraph(State)
    graph.add_node("prepare", prepare)
    graph.add_node("ask", ask)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "ask")
    graph.add_conditional_edges("ask", again, ["ask", END])
    return graph.compile()


def fake_model() -> GenericFakeChatModel:
    return GenericFakeChatModel(messages=iter(AIMessage(f"r{i}") for i in itertools.count()))


def ticking_clock() -> "itertools.count[float]":
    return itertools.count(start=0.0, step=0.5)


def test_nodes_in_run_order_with_runs_time_and_model_calls() -> None:
    clock = ticking_clock()
    recorder = StepRecorder(clock=lambda: next(clock))
    asyncio.run(build(fake_model()).ainvoke({}, {"callbacks": [recorder]}))
    steps = {s.node: s for s in recorder.steps()}
    assert [s.node for s in recorder.steps()] == ["prepare", "ask"]
    assert (steps["prepare"].runs, steps["prepare"].llm_calls) == (1, 0)
    # three turns of the loop, two model calls each; the routing function is not a node run
    assert (steps["ask"].runs, steps["ask"].llm_calls, steps["ask"].errors) == (3, 6, 0)
    assert steps["ask"].seconds == 1.5  # three runs of one 0.5 s tick each, summed


def test_a_failing_node_is_counted_as_an_error_and_its_calls_still_count() -> None:
    recorder = StepRecorder()
    with pytest.raises(RuntimeError, match="boom"):
        asyncio.run(build(fake_model(), fail=True).ainvoke({}, {"callbacks": [recorder]}))
    ask = next(s for s in recorder.steps() if s.node == "ask")
    assert (ask.runs, ask.errors, ask.llm_calls) == (1, 1, 2)


def test_a_node_paused_by_interrupt_is_a_pause_not_an_error() -> None:
    # The stories graph waits for the PO in `review` through interrupt(): LangGraph raises to pause the run,
    # and a pause counted as an error would show every story awaiting review as a failed step (G1 found it).
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import interrupt

    async def review(state: State) -> State:
        interrupt({"waiting": True})
        return {}

    graph = StateGraph(State)
    graph.add_node("review", review)
    graph.add_edge(START, "review")
    recorder = StepRecorder()
    config: Any = {"callbacks": [recorder], "configurable": {"thread_id": "t"}}
    asyncio.run(graph.compile(checkpointer=InMemorySaver()).ainvoke({}, config))
    (step,) = recorder.steps()
    assert (step.node, step.runs, step.errors) == ("review", 1, 0)


def test_the_record_holds_names_and_numbers_only() -> None:
    recorder = StepRecorder()
    asyncio.run(build(fake_model()).ainvoke({}, {"callbacks": [recorder]}))
    dumped = str([s.model_dump() for s in recorder.steps()])
    assert "première" not in dumped and "r0" not in dumped


# ── through the product's own LLM router, as the analyze graph calls the model ──────────────────────


class Answer(BaseModel):
    ok: bool


class JsonChatModel(GenericFakeChatModel):
    """A chat model answering JSON, with structured output the way ChatOpenAI builds it: the chat model
    itself runs (so LangChain fires its callbacks), then a parser fills `parsed` / `parsing_error`."""

    def with_structured_output(self, schema: Any, **_: Any) -> Runnable[Any, Any]:  # type: ignore[override]
        def parse(message: BaseMessage) -> dict[str, Any]:
            try:
                return {
                    "raw": message,
                    "parsed": schema.model_validate_json(str(message.content)),
                    "parsing_error": None,
                }
            except ValidationError as e:
                return {"raw": message, "parsed": None, "parsing_error": e}

        return self | RunnableLambda(parse)


def test_calls_through_the_router_are_counted_retry_included() -> None:
    model = JsonChatModel(messages=iter([AIMessage("pas du JSON"), AIMessage('{"ok": true}')]))
    env = {
        "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
        "LMSTUDIO_MODEL": "gemma-test",
        "LLM_PROVIDER": "local",
    }
    router = LLMRouter(env, models={"local": cast(BaseChatModel, model)})

    async def read(state: State) -> State:
        answer = await router.structured(Answer, [HumanMessage("Réponds.")])
        assert answer.attempts == 2  # invalid first, valid on the retry
        return {"loops": 1}

    graph = StateGraph(State)
    graph.add_node("read", read)
    graph.add_edge(START, "read")
    graph.add_edge("read", END)
    recorder = StepRecorder()
    asyncio.run(graph.compile().ainvoke({}, {"callbacks": [recorder]}))
    assert [(s.node, s.runs, s.llm_calls) for s in recorder.steps()] == [("read", 1, 2)]
