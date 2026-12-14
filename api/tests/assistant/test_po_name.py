"""The signed-in PO's name in René's prompts (owner report R13): the gate's display name (`Remote-Name`) is
said to a self-hosted model only; a cloud provider never receives it (rule 12, the owner's word); an account
with no name, or no gate, is « la PO » with no name. The name is invented (no seed or eval text)."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from typing import cast

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel

from app.assistant.tools.sets.v2 import V2
from app.assistant.views import system_text
from app.core.llm import LLMRouter
from app.core.llm.config import ModelLimits
from app.core.redaction import Names, Pseudonymizer, StaticNames
from tests.assistant.support.api import connect, events
from tests.assistant.support.chat import ENV, STOP, WIDE_WINDOW, Chat, everything_seen
from tests.support.fakes import answer_json

NAME = "Ysée Marlowe"
SAID = f"La PO connectée s'appelle {NAME}."
SIGNED_IN = {"Remote-User": "ysee", "Remote-Name": "Ys%C3%A9e%20Marlowe"}  # the gate's percent-encoding
NO_NAME = {"Remote-User": "ysee"}


def answered() -> Chat:
    """A turn with no tool: the reminder, then the answer (each call's instructions name the PO, or not)."""
    return Chat(STOP, STOP, answer_json("Bonjour, que puis-je regarder pour vous ?"))


def ask(client: TestClient, headers: dict[str, str]) -> None:
    created = client.post("/assistant/threads", headers=headers)
    thread = created.json()["thread_id"]
    sent = client.post(f"/assistant/threads/{thread}/messages", json={"text": "Bonjour"}, headers=headers)
    assert sent.status_code == 202
    with client.stream("GET", f"/assistant/threads/{thread}/events", headers=headers) as response:
        response.read()  # the thread is the signed-in person's: its events too (ADR-116)
    assert events(response)[-1]["reason"] == "answered"


def instructions(chat: Chat) -> list[str]:
    """The system message of every call the model received."""
    return [str(call[0].content) for call in chat.model.seen]


@pytest.fixture
def local() -> Iterator[tuple[TestClient, Chat]]:
    chat = answered()
    for client in connect(chat):
        yield client, chat


def test_the_instructions_name_the_po_only_when_a_name_is_given() -> None:
    today = datetime(2026, 12, 4, tzinfo=UTC)
    named, unnamed = system_text(today, V2, po_name=NAME), system_text(today, V2)
    assert SAID in named
    assert "la\nProduct Owner (la PO)" in unnamed and "s'appelle" not in unnamed and "Camille" not in unnamed


def test_a_self_hosted_turn_says_the_signed_in_po_s_name(local: tuple[TestClient, Chat]) -> None:
    client, chat = local
    ask(client, SIGNED_IN)
    said = instructions(chat)
    assert len(said) == 3 and all(SAID in s for s in said)  # the agent's two calls and the answer's


def test_an_account_with_no_name_is_the_po_with_no_name(local: tuple[TestClient, Chat]) -> None:
    client, chat = local
    ask(client, NO_NAME)
    assert not any("s'appelle" in s for s in instructions(chat))


def test_without_the_gate_a_name_header_alone_names_no_one(local: tuple[TestClient, Chat]) -> None:
    client, chat = local
    ask(client, {"Remote-Name": "Ys%C3%A9e%20Marlowe"})  # inside the stack's network: no `Remote-User`
    assert NAME not in everything_seen(chat.model)


def test_the_cloud_provider_never_receives_the_display_name() -> None:
    chat = answered()
    # An empty lexicon: the masker knows no name, so only code's choice keeps the name out (rule 12)
    cloud = LLMRouter(
        {**ENV, "MISTRAL_API_KEY": "k", "LLM_PROVIDER": "mistral"},
        models={"mistral": cast(BaseChatModel, chat.model)},
        masker=Pseudonymizer(StaticNames(Names.of())),
    )
    mistral = cloud.configs["mistral"]
    wide = {mistral.model: ModelLimits(context=WIDE_WINDOW)}
    cloud.configs["mistral"] = replace(mistral, model_limits=wide)
    for client in connect(chat, router=cloud):
        ask(client, SIGNED_IN)
    sent = everything_seen(chat.model)
    assert chat.model.seen and "Ysée" not in sent and "Marlowe" not in sent and "s'appelle" not in sent
