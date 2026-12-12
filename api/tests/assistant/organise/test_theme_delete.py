"""« Supprime le thème TH-x » on a theme that still holds requests (LT.4, rev 2 layer 4b): code refuses the
delete with the way forward, René reads it and ends on the merge card, which the PO decides (graph test on a
fake chat model over the change service's in-memory store)."""

from dataclasses import replace
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.graph.state import AssistantContext
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.writes.proposal import REFUSED
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from tests.assistant.graph.test_tools_per_intent import announcing, intent_json
from tests.assistant.support.chat import STOP, Chat
from tests.cleanup.support import backlog_store
from tests.support.fakes import tool_call


class ThemeChat(Chat):
    """René with writes on, over the cleanup's world: TH-12 holds REQ-34 and REQ-35, TH-13 holds REQ-36."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        self.memory = backlog_store()
        self.memory.tables.threads.add("chat-test")
        self.proposals = ChatProposals(
            ChangesContext(changes=Changes(self.memory), checkpointer=InMemorySaver())
        )

    def context(self) -> AssistantContext:
        tools = ToolEnv(data=self.data, drafts=self.drafts, changes=self.proposals)
        return replace(super().context(), intent=True, writes=True, tools=tools)


def test_deleting_a_theme_with_requests_is_refused_and_ends_on_the_merge_card() -> None:
    chat = ThemeChat(
        intent_json("change", action="delete_theme"),
        tool_call("propose_delete", ref="TH-13"),
        tool_call("propose_merge", absorbed="TH-13", into="TH-12"),
        STOP,
        announcing(
            "TH-13 contient encore une demande : je propose de le fusionner dans TH-12.", "proposition"
        ),
    )
    chat.ask("supprime le thème TH-13 et range sa demande dans TH-12")

    refused = [e for e in chat.events if e["type"] == "tool_result" and e["name"] == "propose_delete"]
    assert refused and REFUSED["not_empty"] in refused[0]["error"]
    cards = list(chat.memory.tables.proposals.values())
    assert [(c.operation, c.status) for c in cards] == [("merge_theme", "waiting")]
