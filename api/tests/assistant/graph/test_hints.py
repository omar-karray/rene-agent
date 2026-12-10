"""Hints read from the PO's message (`app/assistant/graph/hints.py`, ADR-099): a computation asked, a
what-if supposed, René's own docs named, and the notes they put before the model."""

import pytest

from app.assistant.graph.hints import (
    WHAT_IF_NOTE,
    asks_own_docs,
    asks_to_compute,
    asks_what_if,
)
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.hints import MULTIPLY
from tests.support.fakes import answer_json, tool_call


@pytest.mark.parametrize(
    ("message", "computes"),
    [
        (MULTIPLY, True),
        ("Additionne les RICE des trois premières demandes.", True),
        ("Quelle est la moyenne des efforts du prochain sprint ?", True),
        ("Donne-moi le double de son effort.", True),
        ("Quel écart entre REQ-11 et REQ-12 ?", True),
        ("Comment est calculé le RICE ?", False),  # the method, not a computation
        ("Les webhooks arrivent en double depuis hier.", False),
        ("Quel est le RICE de REQ-11 ?", False),
    ],
)
def test_the_po_asks_for_a_computation_in_her_own_words(message: str, computes: bool) -> None:
    assert asks_to_compute(message) is computes


@pytest.mark.parametrize(
    ("message", "supposes"),
    [
        ("Si l'effort de REQ-12 tombait à 2 points, passerait-elle dans le prochain sprint ?", True),
        ("Et si REQ-12 passait en Must ?", True),
        ("S'il fallait un horizon de 2 sprints, qu'est-ce qui sortirait ?", True),
        ("Que changerait une lentille enterprise ?", True),
        ("REQ-12 est-elle dans le prochain sprint ?", False),
        ("Dis-moi si REQ-12 est au-dessus de la ligne de coupe.", False),
        ("Passe REQ-12 en Must.", False),  # a real change: propose_priority, not a what-if
    ],
)
def test_the_po_supposes_a_change_to_the_plan(message: str, supposes: bool) -> None:
    assert asks_what_if(message) is supposes


def test_a_what_if_is_said_to_the_model() -> None:
    question = "Si l'effort de REQ-12 tombait à 1 point, passerait-elle dans le prochain sprint ?"
    chat = Chat(tool_call("simulate_ranking", changes=[{"request": "REQ-12", "effort_points": 1}]), STOP)
    chat.model.script.append(answer_json("Oui : [SSO SAML](REQ-12) entrerait dans le prochain sprint."))
    chat.ask(question)
    assert WHAT_IF_NOTE in chat.screen_seen(0)
    assert chat.answers()[0]["fallback"] is False


# ── « ta doc » is René's documentation; « le wiki » is Cadenza's ─────────────────────────────────────
@pytest.mark.parametrize(
    ("message", "own"),
    [
        ("Qu'est-ce qui reste à venir côté sécurité, d'après ta doc ?", True),
        ("Comment tu as documenté la page des réglages ?", True),
        ("Que dit ta documentation sur le tri des bugs ?", True),
        ("D'après votre doc, à quoi sert la console ?", True),
        ("Que dit le wiki sur les offres ?", False),
        ("Compare ta doc et le wiki sur les quotas.", False),  # both named: no note
        ("Quelle documentation pour l'API ?", False),
    ],
)
def test_the_po_names_rene_s_own_docs(message: str, own: bool) -> None:
    assert asks_own_docs(message) is own


def test_ta_doc_is_said_to_the_model_with_the_docs_search_of_the_bound_set() -> None:
    v2 = Chat(STOP, STOP, answer_json("Rien."))
    v2.ask("Qu'est-ce qui reste à venir côté sécurité, d'après ta doc ?")
    assert "« ta doc » est ta propre documentation, celle de René (search(scope=docs))" in v2.screen_seen(0)
    assert "« Ta doc », « ta documentation »" in v2.system_seen(0)  # the rule, in the instructions
