"""René never says he did what no tool did (rev 2 rule 3, ADR-112, `app/assistant/answers/promises.py`).

The answer's `changes_announced` is checked by code against the turn's records (the tool chips, the
`proposed` / `drafted` flags), never against its words: an announced proposal or story that no tool made is
refused with its reason for the one retry, then code says what is true. A story written as chat text with no
draft is refused the same way. Offline, on the scripted chat model; the proposals are the real service on the
in-memory store (as `tests/assistant/tools/writes/test_rename.py` runs them).
"""

import json
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.answers.answer import Answer
from app.assistant.answers.fallback import NO_STORY_FOR, NO_STORY_WHICH, NOTHING_CHANGED, is_fallback
from app.assistant.answers.promises import STORY_WRITTEN, UNBACKED, changes_made, promise_errors
from app.assistant.graph.state import AssistantContext, PageContext, Selection
from app.assistant.refs import ObjectRef
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from app.domain.changes import Naming, Target
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.world import FakeDrafts
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

# Invented: never the seed's, never a beta thread's.
CLAIM = "C'est fait : j'ai créé la demande « Rappels par SMS » pour ce besoin."
HONEST = "Je n'ai rien changé : voulez-vous que je propose une nouvelle demande pour ce besoin ?"
STORY = (
    "En tant que responsable d'équipe, je veux voir les congés de chacun dans le planning, afin d'éviter "
    "d'affecter une tâche à une personne absente."
)


def announcing(text: str, *kinds: str, refs: tuple[str, ...] = ()) -> AIMessage:
    """A scripted answer that announces `kinds` (the json_schema output, every field written)."""
    body = {"reponse": text, "refs": list(refs), "changes_announced": list(kinds)}
    return AIMessage(json.dumps(body, ensure_ascii=False))


def selected(request_id: int) -> PageContext:
    return PageContext(page="priorisation", selection=Selection(type="request", id=request_id))


class ProposingChat(Chat):
    """The chat with writes on and the real proposals (`ChatProposals`) on an in-memory store."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        store = MemoryChangeStore({Target("request", 34): Naming("Export PDF du Gantt")}, threads=[THREAD])
        self.proposals = ChatProposals(ChangesContext(changes=Changes(store), checkpointer=InMemorySaver()))

    def context(self) -> AssistantContext:
        base = super().context()
        tools = ToolEnv(data=self.data, drafts=self.drafts, changes=self.proposals)
        return AssistantContext(**{**base.__dict__, "tools": tools, "writes": True})


# ── The pure parts ──────────────────────────────────────────────────────────────────────────────────


def test_a_kind_announced_that_no_record_backs_is_refused_with_what_to_say() -> None:
    claim = Answer(reponse=CLAIM, refs=[], changes_announced=["proposition"])
    assert promise_errors(claim, frozenset()) == ([UNBACKED["proposition"]], ["proposition"])
    assert promise_errors(claim, frozenset({"proposition"})) == ([], [])
    drafted = Answer(reponse="La story US-21 attend votre validation.", refs=[], changes_announced=["story"])
    assert promise_errors(drafted, frozenset({"story"})) == ([], [])
    assert promise_errors(drafted, frozenset({"proposition"})) == ([UNBACKED["story"]], ["story"])


def test_a_story_written_out_with_none_drafted_is_refused_whatever_it_announces() -> None:
    written = Answer(reponse=STORY, refs=[])
    assert promise_errors(written, frozenset()) == ([STORY_WRITTEN], ["story"])
    criterion = Answer(
        reponse="Étant donné une tâche en retard, quand le jour passe, alors on alerte.", refs=[]
    )
    assert promise_errors(criterion, frozenset())[1] == ["story"]
    # « en tant que » alone is an ordinary phrase: no role line, no criterion
    plain = Answer(reponse="REQ-12 est traitée en tant que bug : sa gravité la classe.", refs=[])
    assert promise_errors(plain, frozenset()) == ([], [])
    # a drafted story's rewrite is `check.STORY_SHOWN`'s, not a broken promise
    assert promise_errors(written, frozenset({"story"})) == ([], [])


def test_what_the_turn_made_is_read_from_this_turn_s_records_only() -> None:
    entries = [
        {"kind": "tool", "turn": 1, "proposal_id": 4},  # an earlier turn's card
        {"kind": "tool", "turn": 2, "proposal_id": 5, "error": "refusé"},  # a refused call made nothing
        {"kind": "tool", "turn": 2, "story_id": 21},
    ]
    assert changes_made({"turn": 2, "entries": entries}) == frozenset({"story"})
    assert changes_made({"turn": 2, "entries": [], "proposed": True}) == frozenset({"proposition"})
    decided = [{"kind": "tool", "turn": 3, "proposal_id": 4, "auto": True}]  # their typed « oui », applied
    assert changes_made({"turn": 3, "entries": decided}) == frozenset({"proposition"})


def test_code_s_lines_are_fallbacks_for_the_bench() -> None:
    assert is_fallback(NOTHING_CHANGED) and is_fallback(NO_STORY_WHICH)
    assert is_fallback(NO_STORY_FOR.format(request=ObjectRef("request", 12)))


# ── In the graph ─────────────────────────────────────────────────────────────────────────────────────


def test_a_change_announced_with_no_tool_ends_on_code_s_line_after_one_retry() -> None:
    """Thread 99da089d: « J'ai créé la nouvelle demande » with no tool call. The claim is refused, the retry
    reads why, and a second claim ends the turn on code's line: nothing changed, the offer."""
    chat = Chat(
        STOP,
        STOP,  # the reminder's round: still no tool
        announcing(CLAIM, "proposition"),
        announcing(CLAIM, "proposition"),
    )
    chat.ask("Crée une demande pour ce besoin de rappels par SMS")

    (said,) = chat.answers()
    assert (said["text"], said["fallback"], said["model"]) == (NOTHING_CHANGED, True, None)
    assert said["refused"][0] == UNBACKED["proposition"]
    retry = chat.model.seen[-1][-1]
    assert UNBACKED["proposition"] in str(retry.content)  # the retry fed the reason back (rule 2)


def test_an_honest_retry_reaches_the_po() -> None:
    chat = Chat(STOP, STOP, announcing(CLAIM, "proposition"), announcing(HONEST))
    chat.ask("Crée une demande pour ce besoin de rappels par SMS")
    (said,) = chat.answers()
    assert (said["text"], said["fallback"]) == (HONEST, False)


def test_a_proposal_a_tool_made_may_be_announced() -> None:
    chat = ProposingChat(
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,
        announcing("Je propose de renommer [la demande](REQ-34) : à vous de décider.", "proposition"),
    )
    chat.ask("Renomme la demande 34 en « Export PDF et PNG »")
    (said,) = chat.answers()
    assert said["fallback"] is False and "refused" not in said


def test_a_story_as_chat_text_ends_on_code_s_offer_and_her_oui_drafts_it() -> None:
    """Thread 3921ae00: a story written as plain text, no card. Code's line offers it for the request they
    selected, and records the offer (owner rule C): their « oui » drafts that request's story."""
    drafts = FakeDrafts()
    chat = Chat(
        STOP,  # the selection is prefetched: no tool
        answer_json(STORY),
        answer_json(STORY),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask("écris-moi la story de cette demande", selected(12))
    (said,) = chat.answers()
    assert said["text"] == NO_STORY_FOR.format(request=ObjectRef("request", 12))
    assert said["refs"] == [{"type": "request", "id": 12}] and drafts.started == []

    chat.ask("oui", selected(12))
    assert "la PO a confirmé le brouillon de story proposé pour REQ-12" in chat.screen_seen(3)
    assert drafts.started == [12]


def test_a_story_offer_is_never_made_for_a_request_only_a_tool_showed() -> None:
    """Rule 11: the request code offers a story for is the one the PO named or selected, never one a search
    of customer words returned. With none designated, code asks which, and records nothing."""
    chat = Chat(
        tool_call("search", scope="feedback", query="congés"),
        STOP,
        answer_json(STORY),
        answer_json(STORY),
        STOP,
        STOP,
        answer_json("Pour quelle demande ?"),
    )
    chat.ask("écris la story sur les congés dans le planning")
    (said,) = chat.answers()
    assert said["text"] == NO_STORY_WHICH and said["refs"] == []

    chat.ask("oui")
    assert "a confirmé le brouillon" not in chat.screen_seen(len(chat.model.seen) - 1)
