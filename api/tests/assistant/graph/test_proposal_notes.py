"""The trusted note René reads about a waiting proposal (`graph/proposals.py`): rev 2's operations said by
key, never by a need's sentence (rule 11), each from the card's own diff."""

import asyncio

import pytest

from app.assistant.answers.promises import denies_card
from app.assistant.graph.proposals import decided_cards, noted_line, proposed_line, what_it_does
from app.changes.ops.base import OperationArgs
from app.changes.ops.bug_severity import BugSeverityArgs
from app.changes.ops.create_theme import CreateThemeArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from app.changes.ops.release import ReleaseArgs
from app.changes.ops.rename import RenameArgs
from app.changes.service import Changes, ProposalView
from tests.assistant.support.proposing import change_world


@pytest.mark.parametrize(
    ("args", "note"),
    [
        (ReleaseArgs(need=2080, choice="later"), "sortir le besoin de FB-208 de sa demande (plus tard)"),
        (ExcludeArgs(feedback=101), "sortir FB-101 de l'analyse (hors analyse)"),
        (CreateThemeArgs(label="Impression", requests=(12,)), "créer le thème TH-3 avec 1 demande(s)"),
        (MergeThemeArgs(absorbed=2, into=1), "fusionner le thème TH-2 dans TH-1"),
        (DeleteThemeArgs(theme=2), "supprimer le thème vide TH-2"),
        (EditNeedArgs(need=1021, kind="feature"), "corriger le besoin de FB-102"),
        (BugSeverityArgs(request=14, severity="S1", note="Bloquant"), "fixer la sévérité du bug REQ-14"),
    ],
)
def test_a_rev2_proposal_is_said_by_key(args: OperationArgs, note: str) -> None:
    view = asyncio.run(Changes(change_world()).propose(args, thread_id=None))
    said = what_it_does(view)
    assert said.startswith(note)
    assert "Ignore" not in said and "planning" not in said  # a need's words never enter the note


# ── René logic 1: code's own words for the cards, from their records (owner, 2026-12-12) ──────────────


def _proposed(args: OperationArgs) -> ProposalView:
    return asyncio.run(Changes(change_world()).propose(args, thread_id=None))


RENAME = RenameArgs(target="TH-1", title="Exports du planning")


def test_codes_sentence_proposes_each_card_by_key_and_title() -> None:
    rename = _proposed(RENAME)
    assert proposed_line([rename]) == (
        "Je vous propose de renommer le thème TH-1 « Export Gantt en PDF » en « Exports du planning »."
    )
    request = _proposed(RenameArgs(target="REQ-11", title="Export complet du planning"))
    assert proposed_line([request]).startswith(
        "Je vous propose de renommer la demande REQ-11 « Export Gantt PDF »"
    )
    merge = _proposed(MergeThemeArgs(absorbed=2, into=1))
    assert proposed_line([merge]) == "Je vous propose de fusionner le thème TH-2 dans TH-1."
    # the same words as René's note on the card (`what_it_does`): one source
    assert proposed_line([rename, merge]) == (
        f"Je vous propose de {what_it_does(rename)}. Je vous propose de {what_it_does(merge)}."
    )


def test_codes_confirmation_says_what_the_change_log_holds() -> None:
    rename = _proposed(RENAME)
    applied = rename.model_copy(update={"status": "applied", "applied": "Exports du planning", "entry_id": 7})
    assert noted_line([applied]) == "C'est noté : le thème TH-1 s'appelle bien « Exports du planning »."
    # the PO's own title, if they edited it on the card: the one applied
    edited = applied.model_copy(update={"applied": "Exports et impressions"})
    assert noted_line([edited]) == "C'est noté : le thème TH-1 s'appelle bien « Exports et impressions »."
    assert noted_line([applied], undone={7}).endswith("a été appliquée puis annulée : rien n'a changé.")
    assert noted_line([rename.model_copy(update={"status": "rejected"})]) == (
        "C'est noté : je laisse tout en l'état, rien n'a changé."
    )
    merge = _proposed(MergeThemeArgs(absorbed=2, into=1)).model_copy(update={"status": "applied"})
    assert (
        noted_line([merge])
        == "C'est noté : la proposition de fusionner le thème TH-2 dans TH-1 est appliquée."
    )


def test_the_decided_cards_the_intent_reader_sees_carry_keys_and_outcomes_only() -> None:
    applied = _proposed(RENAME).model_copy(update={"status": "applied", "applied": "Exports du planning"})
    (line,) = decided_cards([applied])
    assert line == f"proposition {applied.id} sur TH-1 : appliquée"
    assert "Export" not in line  # no title: rule 11


@pytest.mark.parametrize(
    ("text", "denies"),
    [
        ("Je n'ai encore rien changé.", True),
        ("Rien n'a changé pour l'instant.", True),
        ("Souhaitez-vous que je vous le propose ?", True),
        ("Voulez-vous que je propose un autre nom ?", True),
        ("Je peux vous le proposer si vous voulez.", True),
        ("Rien ne change sans votre décision.", False),
        ("Ce nom dit mieux le besoin des comptes.", False),
        ("Le changement s'appliquera après votre décision sur la carte.", False),
    ],
)
def test_a_model_text_denying_the_card_is_read_on_the_models_words(text: str, denies: bool) -> None:
    assert denies_card(text) is denies
