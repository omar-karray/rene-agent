"""Writability (ADR-112, plan L2.5): provenance, not wording, bounds René's writes. A request or theme a
`search` over René's own titles showed this turn may be written to; once customer text was read in the turn,
what a tool shows no longer is (rule 11), so a quote cannot choose a write's target. Tested both ways, through
the graph, on fake models and the in-memory changes service."""

from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.graph.state import AssistantContext
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.proposing import change_world
from tests.support.fakes import answer_json, tool_call

RENAME = tool_call("propose_rename", ref="REQ-12", title="Connexion SSO SAML")


class ProposingChat(Chat):
    """The graph's chat with writes on, its proposals recorded by the real service in memory."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        self.memory = change_world()
        self.port = ChatProposals(ChangesContext(changes=Changes(self.memory), checkpointer=InMemorySaver()))

    def context(self) -> AssistantContext:
        base = super().context()
        tools = ToolEnv(data=self.data, drafts=self.drafts, changes=self.port)
        return AssistantContext(**{**base.__dict__, "tools": tools, "writes": True})

    def results(self, name: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == "tool_result" and e["name"] == name]


def test_a_request_found_by_a_search_of_titles_may_be_proposed_a_change() -> None:
    chat = ProposingChat(
        tool_call("search", scope="request", query="SSO"),
        RENAME,
        STOP,
        answer_json("Je propose de renommer REQ-12."),
    )
    chat.ask("Renomme la demande sur le SSO en « Connexion SSO SAML »")

    (renamed,) = chat.results("propose_rename")
    assert renamed.get("error") is None and renamed["proposal_id"] is not None
    assert [p.operation for p in chat.memory.tables.proposals.values()] == ["rename"]


def test_after_customer_text_was_read_a_found_request_is_not_writable() -> None:
    chat = ProposingChat(
        tool_call("search", scope="feedback", query="SSO"),  # customer words enter the turn
        tool_call("search", scope="request", query="SSO"),
        RENAME,
        STOP,
        answer_json("Je ne peux pas proposer ce changement sans votre accord sur la demande."),
    )
    chat.ask("Renomme la demande sur le SSO en « Connexion SSO SAML »")

    (refused,) = chat.results("propose_rename")
    assert "REQ-12 n'a été ni nommé par la PO" in refused["error"]
    assert chat.memory.tables.proposals == {}


def test_the_request_the_po_names_stays_writable_after_customer_text() -> None:
    chat = ProposingChat(
        tool_call("search", scope="feedback", query="SSO"),
        RENAME,
        STOP,
        answer_json("Je propose de renommer REQ-12."),
    )
    chat.ask("Renomme REQ-12 en « Connexion SSO SAML »")

    (renamed,) = chat.results("propose_rename")
    assert renamed.get("error") is None and chat.memory.tables.proposals
