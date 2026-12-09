"""The LLM call log (TC.4): each model call of a run as sent and as answered, offline (fake chat models)."""

import asyncio
from typing import Any, TypedDict, cast
from uuid import uuid4

from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import Runnable, RunnableLambda
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ValidationError

from app.core.llm import LLMRouter
from app.runtime.calls import CallLog, CallRecord, sha, split_messages

ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma-test",
    "LLM_PROVIDER": "local",
}
RULES = "Tu analyses un retour client."


class State(TypedDict, total=False):
    done: bool


class Answer(BaseModel):
    ok: bool


class JsonChatModel(GenericFakeChatModel):
    """Structured output the way ChatOpenAI builds it: the chat model runs, then a parser."""

    def with_structured_output(self, schema: Any, **_: Any) -> Runnable[Any, Any]:  # type: ignore[override]
        def parse(message: BaseMessage) -> dict[str, Any]:
            try:
                parsed = schema.model_validate_json(str(message.content))
            except ValidationError as e:
                return {"raw": message, "parsed": None, "parsing_error": e}
            return {"raw": message, "parsed": parsed, "parsing_error": None}

        return self | RunnableLambda(parse)


class MemorySink:
    def __init__(self, fail: bool = False) -> None:
        self.saved: list[tuple[int, CallRecord]] = []
        self.fail = fail

    async def save(self, run_id: int, call: CallRecord) -> None:
        if self.fail:
            raise RuntimeError("database down")
        self.saved.append((run_id, call))


def run_one_structured_call(sink: MemorySink, answers: list[AIMessage]) -> None:
    router = LLMRouter(ENV, models={"local": cast(BaseChatModel, JsonChatModel(messages=iter(answers)))})

    async def read(state: State) -> State:
        await router.structured(
            Answer, [SystemMessage(RULES), HumanMessage("<retour_client>Super</retour_client>")]
        )
        return {"done": True}

    graph = StateGraph(State)
    graph.add_node("read", read)
    graph.add_edge(START, "read")
    graph.add_edge("read", END)
    asyncio.run(graph.compile().ainvoke({}, {"callbacks": [CallLog(7, sink)]}))


def test_a_call_and_its_retry_are_logged_as_sent_and_as_answered() -> None:
    sink = MemorySink()
    usage = {"input_tokens": 40, "output_tokens": 5, "total_tokens": 45}
    run_one_structured_call(sink, [AIMessage("pas du JSON"), AIMessage('{"ok": true}', usage_metadata=usage)])

    assert [(run_id, c.seq, c.node) for run_id, c in sink.saved] == [(7, 1, "read"), (7, 2, "read")]
    first, retry = (c for _, c in sink.saved)
    assert (first.system, first.system_sha) == (RULES, sha(RULES))  # instructions kept apart, by hash
    assert first.messages == [{"role": "human", "content": "<retour_client>Super</retour_client>"}]
    assert (first.response, first.error) == ("pas du JSON", None)
    # the retry carries the error fed back: the log shows exactly what the model was asked the second time
    assert [m["role"] for m in retry.messages] == ["human", "human"]
    assert (retry.response, retry.input_tokens, retry.output_tokens) == ('{"ok": true}', 40, 5)
    assert retry.system_sha == first.system_sha


def test_a_failing_log_never_fails_the_run() -> None:
    sink = MemorySink(fail=True)
    run_one_structured_call(sink, [AIMessage('{"ok": true}')])  # no exception: LangChain logs and goes on
    assert sink.saved == []


def test_an_error_is_logged_with_its_type_and_no_answer() -> None:
    sink = MemorySink()
    log = CallLog(3, sink, clock=iter([0.0, 2.5]).__next__)
    call = uuid4()
    messages: list[list[BaseMessage]] = [[HumanMessage("bonjour")]]

    async def scenario() -> None:
        await log.on_chat_model_start(None, messages, run_id=call, metadata={"langgraph_node": "extract"})
        await log.on_llm_error(TimeoutError("read timed out"), run_id=call)

    asyncio.run(scenario())
    ((_, record),) = sink.saved
    assert (record.node, record.system, record.response, record.seconds) == ("extract", None, None, 2.5)
    assert record.error == "TimeoutError: read timed out"


def test_messages_split_into_system_text_and_the_rest() -> None:
    system, rest = split_messages(
        [
            SystemMessage("A"),
            SystemMessage("B"),
            HumanMessage([{"type": "text", "text": "x"}]),
            AIMessage("y"),
        ]
    )
    assert system == "A\n\nB"
    assert rest == [
        {"role": "human", "content": '[{"type": "text", "text": "x"}]'},
        {"role": "ai", "content": "y"},
    ]


def test_tool_calls_and_tool_answers_are_readable_in_the_log() -> None:
    """The assistant's turns are tool calls with no text: the log shows the calls and what the tools said."""
    _, rest = split_messages(
        [
            HumanMessage("Quels retours ?"),
            AIMessage("", tool_calls=[{"name": "search_feedback", "args": {"query": "Gantt"}, "id": "c1"}]),
            ToolMessage('<donnees_outil nom="search_feedback">{}</donnees_outil>', tool_call_id="c1"),
        ]
    )
    assert rest[1] == {
        "role": "ai",
        "content": '[tool_calls] [{"name": "search_feedback", "args": {"query": "Gantt"}, "id": "c1"}]',
    }
    assert rest[2] == {"role": "tool", "content": '<donnees_outil nom="search_feedback">{}</donnees_outil>'}
