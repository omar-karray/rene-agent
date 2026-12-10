"""The cloud client masks PII in every call shape (app/core/llm.py + core/redaction.py, TT.1, ADR-058).

Offline, on fake chat models: what the model receives holds no name of the lexicon, no address, no phone;
what the code reads back holds the real values; the call log keeps the redacted text."""

import asyncio
import itertools
from typing import Any, TypedDict, cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from app.analysis.reading.read import read_one, system_prompt
from app.analysis.reading.select import UnreadFeedback
from app.core.embeddings import server_config
from app.core.llm import (
    Final,
    LLMClient,
    LLMRouter,
    LLMUnavailable,
    Partial,
    ProviderConfig,
    Retry,
    ToolSpec,
)
from app.core.redaction import PLACEHOLDER, Lexicon, Names, Pseudonymizer, StaticNames
from app.core.settings import get_settings
from app.runtime.calls import CallLog, CallRecord
from tests.analysis.support.fakes import MODULES, ReadingModel, need, reading
from tests.support.fakes import ScriptedToolModel, tool_call

pytestmark = pytest.mark.anyio

NAMES = Names.of(
    people=["Élodie Marchetti", "Romain Petit"],
    organisations=[("Groupe Hexalis", "hexalis.test")],
)
LEXICON = Lexicon(NAMES)
CLOUD_ENV = {"MISTRAL_API_KEY": "k", "LLM_PROVIDER": "mistral"}
CLOUD = ProviderConfig.from_env("mistral", CLOUD_ENV)
TEXT = (
    "Bonjour, ici Élodie Marchetti (Groupe Hexalis). L'export Gantt plante depuis lundi. "
    "Rappelez-moi au 06 12 34 56 78 ou elodie.marchetti@hexalis.test.\nÉlodie"
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def masker() -> Pseudonymizer:
    return Pseudonymizer(StaticNames(NAMES))


def leaks(messages: list[BaseMessage]) -> list[str]:
    """Every lexicon value, address, phone or URL left in what a model received."""
    found: list[str] = []
    for m in messages:
        found += [f.text for f in LEXICON.find(str(m.content))]
        for call in getattr(m, "tool_calls", None) or []:
            found += [f.text for f in LEXICON.find(str(call["args"]))]
    return found


class Verdict(BaseModel):
    summary: str
    quote: str


class StructuredFake:
    """A structured model answering from what it received: `answer(messages)` → a dict (or invalid)."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.seen: list[list[BaseMessage]] = []

    def with_structured_output(self, schema: type[BaseModel], **_: Any) -> RunnableLambda[Any, Any]:
        async def call(messages: list[BaseMessage]) -> dict[str, Any]:
            self.seen.append(list(messages))
            out = self.answers.pop(0)
            if out is None:
                return {"parsed": None, "parsing_error": "summary: field required", "raw": None}
            return {"parsed": schema.model_validate(out), "raw": AIMessage("{}")}

        return RunnableLambda(call)


# ── structured ───────────────────────────────────────────────────────────────────────────────────────


async def test_a_structured_call_sends_placeholders_and_returns_real_values() -> None:
    model = StructuredFake(
        {"summary": "[PERSONNE_1] de [ORGANISATION_1] signale un bug", "quote": "[PERSONNE_2]"}
    )
    client = LLMClient(CLOUD, cast(BaseChatModel, model), masker=masker())

    result = await client.structured(Verdict, [SystemMessage("Résume."), HumanMessage(TEXT)])

    sent = model.seen[0]
    assert leaks(sent) == []
    assert "[PERSONNE_1] ([ORGANISATION_1])" in str(sent[1].content)
    assert "[TELEPHONE_1] ou [EMAIL_1]" in str(sent[1].content)
    assert result.value.summary == "Élodie Marchetti de Groupe Hexalis signale un bug"
    assert result.value.quote == "Élodie"  # the signature alone: its own placeholder


async def test_the_check_reads_restored_values_and_its_error_goes_back_redacted() -> None:
    model = StructuredFake(
        {"summary": "x", "quote": "[PERSONNE_1] dit"}, {"summary": "y", "quote": "[PERSONNE_1]"}
    )
    client = LLMClient(CLOUD, cast(BaseChatModel, model), masker=masker())
    checked: list[str] = []

    def check(v: Verdict) -> Verdict:
        checked.append(v.quote)
        if v.quote != "Élodie Marchetti":
            raise ValueError(f"« {v.quote} » n'est pas une citation exacte")
        return v

    result = await client.structured(Verdict, [HumanMessage(TEXT)], check=check)

    assert checked == ["Élodie Marchetti dit", "Élodie Marchetti"]
    assert result.attempts == 2
    retry = model.seen[1][-1]
    assert "« [PERSONNE_1] dit » n'est pas une citation exacte" in str(retry.content)
    assert leaks(model.seen[1]) == []


async def test_a_lexicon_that_cannot_be_read_sends_nothing() -> None:
    class Down:
        async def names(self) -> Names:
            raise ConnectionError("database down")

    model = StructuredFake({"summary": "x", "quote": "y"})
    client = LLMClient(CLOUD, cast(BaseChatModel, model), masker=Pseudonymizer(Down()))

    with pytest.raises(LLMUnavailable, match="PII lexicon"):
        await client.structured(Verdict, [HumanMessage(TEXT)])
    assert model.seen == []


async def test_a_local_client_sends_the_text_as_is() -> None:
    model = StructuredFake({"summary": "x", "quote": "[PERSONNE_1]"})
    local = ProviderConfig.from_env("local", {"LMSTUDIO_URL": "http://h.test/v1", "LMSTUDIO_MODEL": "m"})
    result = await LLMClient(local, cast(BaseChatModel, model)).structured(Verdict, [HumanMessage(TEXT)])

    assert model.seen[0][0].content == TEXT
    assert result.value.quote == "[PERSONNE_1]"  # nothing to restore on the local path


# ── the analysis reading: quotes restored before the word-for-word check ─────────────────────────────


async def test_a_reading_quote_holding_a_redacted_name_is_kept_word_for_word() -> None:
    def answer(text: str) -> dict[str, Any]:
        assert "Élodie" not in text and "[PERSONNE_1]" in text
        return reading(
            need("Exporter le Gantt", "ici [PERSONNE_1] ([ORGANISATION_1]). L'export Gantt plante")
        )

    model = ReadingModel(answer)
    router = LLMRouter(CLOUD_ENV, models={"mistral": cast(BaseChatModel, model)}, masker=masker())
    item = UnreadFeedback(id=1, channel="email", text=TEXT)

    call, value = await read_one(router, system_prompt(MODULES), item)

    assert call.ok and call.attempts == 1 and call.check_failures == 0
    assert value is not None
    assert value.needs[0].quotes == ["ici Élodie Marchetti (Groupe Hexalis). L'export Gantt plante"]
    assert leaks(model.seen[0]) == []


# ── the assistant: tool turns and the streamed answer ───────────────────────────────────────────────


class Search(BaseModel):
    query: str


SEARCH = ToolSpec("search_feedback", "Cherche des retours.", Search)


class Reply(BaseModel):
    reponse: str
    refs: list[int]


async def test_a_tool_turn_masks_the_history_and_restores_the_arguments_before_the_tool_runs() -> None:
    model = ScriptedToolModel(script=[tool_call("search_feedback", query="[ORGANISATION_1] export")])
    client = LLMClient(CLOUD, model, masker=masker())
    history: list[BaseMessage] = [
        SystemMessage("Tu es René."),
        HumanMessage("Que dit Groupe Hexalis ?"),
        AIMessage(
            "", tool_calls=[{"name": "search_feedback", "args": {"query": "Romain Petit"}, "id": "c1"}]
        ),
        ToolMessage('{"retours": [{"id": 12, "auteur": "Romain Petit"}]}', tool_call_id="c1"),
    ]

    turn = await client.tool_turn(history, [SEARCH])

    sent = model.seen[0]
    assert leaks(sent) == []
    assert sent[2].tool_calls[0]["args"] == {"query": "[PERSONNE_1]"}  # type: ignore[attr-defined]
    assert '"auteur": "[PERSONNE_1]"' in str(sent[3].content)  # same value, same placeholder
    assert turn.message.tool_calls[0]["args"] == {"query": "Groupe Hexalis export"}
    assert "tool_calls" not in turn.message.additional_kwargs


async def test_the_numbers_stay_the_same_as_the_conversation_grows() -> None:
    model = ScriptedToolModel(
        script=[tool_call("search_feedback", query="a"), tool_call("search_feedback", query="b")]
    )
    client = LLMClient(CLOUD, model, masker=masker())
    first: list[BaseMessage] = [HumanMessage("Romain Petit et Groupe Hexalis ?")]
    await client.tool_turn(first, [SEARCH])
    await client.tool_turn([*first, AIMessage("Élodie Marchetti aussi")], [SEARCH])

    assert model.seen[0][0].content == model.seen[1][0].content == "[PERSONNE_1] et [ORGANISATION_1] ?"
    assert model.seen[1][1].content == "[PERSONNE_2] aussi"


async def test_a_streamed_answer_shows_real_names_and_never_a_cut_placeholder() -> None:
    answer = '{"reponse": "Selon [PERSONNE_1] de [ORGANISATION_1], le Gantt plante.", "refs": [12]}'
    model = ScriptedToolModel(script=[AIMessage(answer)], piece=4)
    client = LLMClient(CLOUD, model, masker=masker())

    events = [e async for e in client.stream_structured(Reply, [HumanMessage(TEXT)])]

    shown = [e.data.get("reponse", "") for e in events if isinstance(e, Partial)]
    assert all("[PERS" not in s and "[ORGA" not in s for s in shown)
    assert all(b.startswith(a) for a, b in itertools.pairwise(shown))  # the chat appends deltas
    final = events[-1]
    assert isinstance(final, Final)
    assert final.result.value.reponse == "Selon Élodie Marchetti de Groupe Hexalis, le Gantt plante."
    assert leaks(model.seen[0]) == []


async def test_a_refused_streamed_answer_retries_with_a_redacted_error() -> None:
    model = ScriptedToolModel(
        script=[
            AIMessage('{"reponse": "[PERSONNE_1] ?", "refs": []}'),
            AIMessage('{"reponse": "ok", "refs": []}'),
        ]
    )
    client = LLMClient(CLOUD, model, masker=masker())

    def check(r: Reply) -> Reply:
        if "Élodie Marchetti" in r.reponse:
            raise ValueError(f"réponse refusée : {r.reponse}")
        return r

    events = [e async for e in client.stream_structured(Reply, [HumanMessage(TEXT)], check=check)]

    assert any(isinstance(e, Retry) for e in events)
    assert "réponse refusée : [PERSONNE_1] ?" in str(model.seen[1][-1].content)
    assert leaks(model.seen[1]) == []


async def test_the_playground_stream_restores_a_placeholder_split_across_pieces() -> None:
    model = ScriptedToolModel(script=[AIMessage("Bonjour [PERSONNE_1], merci [ORGANISATION_1] !")], piece=3)
    client = LLMClient(CLOUD, model, masker=masker())

    text = "".join([piece async for piece in client.stream([HumanMessage(TEXT)])])

    assert text == "Bonjour Élodie Marchetti, merci Groupe Hexalis !"


# ── the router: Mistral is a real provider now ───────────────────────────────────────────────────────


def test_mistral_can_be_the_startup_provider_and_is_never_locked() -> None:
    router = LLMRouter(CLOUD_ENV, masker=masker())
    assert router.active == "mistral"
    assert (router.locked("mistral"), router.locked("local")) == (False, False)
    local = LLMRouter({"LLM_PROVIDER": "local", "MISTRAL_API_KEY": "k"}, masker=masker())
    assert local.refusal("mistral") is None  # a graph can be given Mistral (ADR-062): its client masks


def test_the_routers_default_masker_is_built_without_reading_anything() -> None:
    router = LLMRouter({"LLM_PROVIDER": "local", "MISTRAL_API_KEY": "k"})
    client = router.client("mistral")  # no database, no file read here: only at a call
    assert isinstance(client._masker, Pseudonymizer)
    assert router.client("local")._masker is None


def test_embeddings_never_use_the_cloud_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "mistral")
    monkeypatch.setenv("MISTRAL_API_KEY", "k")
    config = server_config(get_settings())
    assert (config.name, config.cloud) == ("local", False)


# ── the call log: what the provider received, redacted ───────────────────────────────────────────────


class State(TypedDict, total=False):
    done: bool


class MemorySink:
    def __init__(self) -> None:
        self.saved: list[CallRecord] = []

    async def save(self, run_id: int, call: CallRecord) -> None:
        self.saved.append(call)


def test_the_call_log_keeps_the_redacted_payload_and_never_the_mapping() -> None:
    model = ScriptedToolModel(script=[AIMessage('{"reponse": "[PERSONNE_1] attend", "refs": []}')])
    router = LLMRouter(CLOUD_ENV, models={"mistral": model}, masker=masker())
    sink = MemorySink()

    async def answer(state: State) -> State:
        async for _ in router.stream_structured(Reply, [SystemMessage("René"), HumanMessage(TEXT)]):
            pass
        return {"done": True}

    graph = StateGraph(State)
    graph.add_node("answer", answer)
    graph.add_edge(START, "answer")
    graph.add_edge("answer", END)
    asyncio.run(graph.compile().ainvoke({}, {"callbacks": [CallLog(3, sink)]}))

    (record,) = sink.saved
    logged = " ".join([record.system or "", *(m["content"] for m in record.messages), record.response or ""])
    assert LEXICON.find(logged) == []
    assert PLACEHOLDER.search(logged)
    assert "Élodie" not in record.model_dump_json()
