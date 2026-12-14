"""René's cards on a story (rev 2 layer 4b, plan L5.3 and L5.4): `propose_story_edit`,
`propose_story_set_aside`, `propose_story_delete`. They write nothing: each checks what code can check now
and returns the card the chat shows; the PO decides on it with the story's own routes (tested in
`tests/stories/test_lifecycle.py`).
Never on a story sent to Plane (hard rule 4); the proposals' guards hold (writes on, one card per message,
a change asked, a story the PO named)."""

from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.writes.proposal import NOT_ASKED, NOT_ENABLED, ONE_AT_A_TIME
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from tests.assistant.support.chat import THREAD
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts, card
from tests.changes.support.fakes import MemoryChangeStore

NEW_TITLE = "Se connecter avec le SSO SAML de l'entreprise"
THREE = [
    {
        "given": "un compte relié au SSO",
        "when": "la personne se connecte",
        "then": "elle entre sans mot de passe",
    },
    {"given": "un compte désactivé", "when": "la personne se connecte", "then": "l'accès est refusé"},
    {"given": "une session expirée", "when": "la personne revient", "then": "le SSO la reconnecte"},
]


def drafts_with(**changes: Any) -> FakeDrafts:
    """US-7, REQ-12's draft waiting for the PO, as `changes` leave it."""
    return FakeDrafts(waiting={12: card(story_id=7, request_id=12).model_copy(update=changes)})


def story_env(drafts: FakeDrafts | None = None, **turn: Any) -> ToolEnv:
    changes = ChatProposals(
        ChangesContext(changes=Changes(MemoryChangeStore({}, threads=[THREAD])), checkpointer=InMemorySaver())
    )
    base: dict[str, Any] = {"writable": {"story": frozenset({7})}, "intent": "change", "changes": changes}
    return ToolEnv(data=FakeData(), drafts=drafts or drafts_with(), **{**base, **turn})


# ── Edit: the diff, code's fields kept ─────────────────────────────────────────────────────────────────
def test_an_edit_card_holds_the_story_before_and_after_and_what_changed() -> None:
    drafts = drafts_with()
    result = run("propose_story_edit", {"story": "US-7", "titre": NEW_TITLE}, story_env(drafts))
    proposal = result.story_proposal
    assert proposal is not None
    assert (proposal["kind"], proposal["story_id"], proposal["request_id"]) == ("edit", 7, 12)
    assert proposal["changed"] == ["title"]
    assert proposal["before"]["title"] == card().title and proposal["after"]["title"] == NEW_TITLE
    assert proposal["line"] == "En attente de votre décision : modifier la story US-7 (le titre)."
    assert result.data["changements"] == ["titre"] and result.data["statut"] == "en attente"
    assert result.refs == {"story": [7], "request": [12]}
    assert drafts.texts[7].title == card().title  # nothing applied: the PO's Appliquer does


def test_an_edit_keeps_code_s_fields_and_takes_all_the_criteria_after_it() -> None:
    result = run("propose_story_edit", {"story": "US-7", "criteres": THREE}, story_env())
    proposal = result.story_proposal
    assert proposal is not None
    after, before = proposal["after"], proposal["before"]
    assert len(after["acceptance_criteria"]) == 3
    assert (after["persona_id"], after["evidence_ids"]) == (before["persona_id"], before["evidence_ids"])
    assert result.data["apres"]["criteres"][2] == (
        "étant donné une session expirée, quand la personne revient, alors le SSO la reconnecte"
    )


@pytest.mark.parametrize("criteria", [THREE[:1], THREE * 3])
def test_a_criteria_count_out_of_bounds_is_refused_with_the_rule(criteria: list[dict[str, str]]) -> None:
    said = refusal("propose_story_edit", {"story": "US-7", "criteres": criteria}, story_env())
    assert said == "Une story compte entre 2 et 6 critères : je n'ai donc pas appliqué cette modification."


def test_an_edit_that_changes_nothing_is_refused() -> None:
    said = refusal("propose_story_edit", {"story": "US-7", "titre": card().title}, story_env())
    assert "rien à proposer" in said


# ── Set aside (ADR-127, the tool keeps its name) and delete ─────────────────────────────────────────────
def test_a_set_aside_card_on_a_waiting_story() -> None:
    proposal = run("propose_story_set_aside", {"story": "US-7"}, story_env()).story_proposal
    assert proposal is not None
    assert proposal["kind"] == "set_aside"
    assert proposal["line"] == "En attente de votre décision : laisser la story US-7 de côté."


@pytest.mark.parametrize("status", ["draft", "set_aside"])
def test_a_delete_card_on_a_draft_or_a_set_aside_story(status: str) -> None:
    drafts = drafts_with(status=status, waiting=status == "draft")
    result = run("propose_story_delete", {"story": "US-7"}, story_env(drafts))
    assert result.story_proposal is not None and result.story_proposal["kind"] == "delete"
    assert result.story_proposal["line"] == "En attente de votre décision : supprimer la story US-7."
    assert 7 in drafts.cards  # nothing deleted before the PO's click


# ── Never on a story in Plane; only on one that waits ──────────────────────────────────────────────────
@pytest.mark.parametrize("tool", ["propose_story_edit", "propose_story_set_aside", "propose_story_delete"])
def test_a_story_sent_to_plane_is_refused_with_its_plane_key(tool: str) -> None:
    args = {"story": "US-7", **({"titre": NEW_TITLE} if tool == "propose_story_edit" else {})}
    said = refusal(tool, args, story_env(drafts_with(status="pushed", waiting=False, plane_issue_id="wi-1")))
    assert said == "US-7 est déjà dans Plane (CAD-185) : c'est désormais là-bas qu'elle se gère."


@pytest.mark.parametrize("tool", ["propose_story_set_aside", "propose_story_delete"])
def test_an_approved_story_whose_send_is_to_retry_is_refused(tool: str) -> None:
    said = refusal(tool, {"story": "US-7"}, story_env(drafts_with(status="approved", waiting=False)))
    assert "son envoi dans Plane est à reprendre" in said


def test_a_set_aside_story_no_longer_waits_for_an_edit_card() -> None:
    drafts = drafts_with(status="set_aside", waiting=False)
    said = refusal("propose_story_edit", {"story": "US-7", "titre": NEW_TITLE}, story_env(drafts))
    assert said == "US-7 n'attend plus de décision (de côté) : rien à proposer"


def test_a_story_that_is_gone_is_refused() -> None:
    said = refusal("propose_story_set_aside", {"story": "US-7"}, story_env(FakeDrafts()))
    assert "n'existe pas (ou plus)" in said


# ── The proposals' guards ───────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("turn", "refused"),
    [
        ({"changes": None}, NOT_ENABLED),
        ({"proposed": True}, ONE_AT_A_TIME),
        ({"intent": "question"}, NOT_ASKED),
    ],
)
def test_the_proposals_guards_hold(turn: dict[str, Any], refused: str) -> None:
    assert refusal("propose_story_set_aside", {"story": "US-7"}, story_env(**turn)) == refused


def test_a_story_the_po_never_named_is_refused() -> None:
    said = refusal("propose_story_delete", {"story": "US-7"}, story_env(writable={}))
    assert "US-7" in said
