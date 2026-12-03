"""Console playground (TC.2): free text streamed from the active model as server-sent events, offline."""

import json
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any, ClassVar, cast

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGenerationChunk

from app.core.llm import LLMRouter
from app.llm_routes import get_llm_router
from app.main import app

LOCAL_ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma",
    "LLM_PROVIDER": "local",
}
ASK = {"system": "Réponds en français.", "messages": [{"role": "user", "content": "Bonjour ?"}]}


class SeenModel(GenericFakeChatModel):
    """A fake model that streams its answer word by word and keeps what it was sent."""

    seen: ClassVar[list[list[BaseMessage]]] = []

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.seen.append(messages)
        async for chunk in super()._astream(messages, stop, run_manager, **kwargs):
            yield chunk


class DownModel(GenericFakeChatModel):
    async def _astream(self, *args: Any, **kwargs: Any) -> AsyncIterator[ChatGenerationChunk]:
        raise httpx.ConnectError("refused")
        yield  # pragma: no cover  (makes this an async generator)


def client_with(model: BaseChatModel, tmp_path: Path, **env: str) -> Iterator[TestClient]:
    router = LLMRouter({**LOCAL_ENV, "LLM_REPLAY_DIR": str(tmp_path), **env}, models={"local": model})
    app.dependency_overrides[get_llm_router] = lambda: router
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def answering(tmp_path: Path) -> Iterator[TestClient]:
    SeenModel.seen = []
    model = SeenModel(messages=iter([AIMessage("Bonjour, je suis le modèle local.")]))
    yield from client_with(cast(BaseChatModel, model), tmp_path)


def events(response: httpx.Response) -> list[tuple[str, dict[str, Any]]]:
    out = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n")
        out.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


def test_the_answer_streams_token_by_token_then_reports_timings(answering: TestClient) -> None:
    response = answering.post("/llm/playground", json=ASK)

    assert response.headers["content-type"].startswith("text/event-stream")
    received = events(response)
    tokens = [data["text"] for name, data in received if name == "token"]
    assert len(tokens) > 1 and "".join(tokens) == "Bonjour, je suis le modèle local."
    name, done = received[-1]
    assert name == "done"
    assert (done["provider"], done["model"], done["chars"]) == ("local", "gemma", 33)
    assert done["first_token_ms"] is not None


def test_the_system_prompt_and_the_turns_reach_the_model_in_order(answering: TestClient) -> None:
    turns = [
        {"role": "user", "content": "Qui es-tu ?"},
        {"role": "assistant", "content": "Un modèle."},
        {"role": "user", "content": "Et encore ?"},
    ]
    answering.post("/llm/playground", json={"system": "Sois bref.", "messages": turns})

    sent = SeenModel.seen[-1]
    assert [(m.type, m.content) for m in sent] == [
        ("system", "Sois bref."),
        ("human", "Qui es-tu ?"),
        ("ai", "Un modèle."),
        ("human", "Et encore ?"),
    ]


def test_a_conversation_must_end_with_the_user(answering: TestClient) -> None:
    last_is_assistant = {"messages": [{"role": "assistant", "content": "Bonjour"}]}
    assert answering.post("/llm/playground", json=last_is_assistant).status_code == 422
    assert answering.post("/llm/playground", json={"messages": []}).status_code == 422


def test_replay_cannot_chat_and_says_so_before_any_token(tmp_path: Path) -> None:
    model = SeenModel(messages=iter([AIMessage("jamais")]))
    for client in client_with(cast(BaseChatModel, model), tmp_path, LLM_PROVIDER="replay"):
        response = client.post("/llm/playground", json=ASK)
        assert response.status_code == 409
        assert "replay" in response.json()["detail"]


def test_an_unreachable_model_ends_the_stream_with_an_error_event(tmp_path: Path) -> None:
    model = DownModel(messages=iter([]))
    for client in client_with(cast(BaseChatModel, model), tmp_path):
        received = events(client.post("/llm/playground", json=ASK))
        assert received == [("error", {"detail": "local: ConnectError: refused"})]
