"""`propose_place` (ADR-112, plan L2.3, §3c): a need named by its feedback goes into a request, or out of its
request (« plus tard », « sans suite »); a proposal the PO decides, built as typed `/changes` args, the
guards of every proposal holding (her ask, what she named, one at a time, rule 11)."""

from typing import Any

import pytest

from app.assistant.tools.writes.place import ProposePlaceArgs
from tests.assistant.support.proposing import proposing_env
from tests.assistant.support.turn_tools import refusal, run


def test_a_need_is_proposed_into_a_request_and_waits_for_the_po() -> None:
    tool_env, memory = proposing_env()
    result = run("propose_place", {"feedback": "FB-102", "besoin": 2, "into": "REQ-12"}, tool_env)

    assert result.proposal_id is not None and result.data["operation"] == "ranger le besoin"
    assert result.data["statut"] == "waiting" and result.data["cible"] == "REQ-12"
    assert result.data["besoin"]["retour"] == "FB-102"
    assert result.refs == {"feedback": [102], "request": [12]}
    (proposal,) = memory.tables.proposals.values()
    assert proposal.operation == "place" and memory.entries == []  # nothing applied before her decision


def test_a_feedback_with_one_need_needs_no_number_and_several_are_listed() -> None:
    tool_env, _ = proposing_env()
    assert run("propose_place", {"feedback": "FB-101", "into": "REQ-12"}, tool_env).proposal_id
    said = refusal("propose_place", {"feedback": "FB-102", "into": "REQ-12"}, tool_env)
    assert "FB-102 a 2 besoins" in said and "2 « Pages manquantes à l'impression »" in said
    third = {"feedback": "FB-102", "besoin": 3, "into": "REQ-12"}
    assert "pas de besoin 3" in refusal("propose_place", third, tool_env)


@pytest.mark.parametrize("word", ["sortir", "plus_tard", "sans suite"])
def test_a_need_leaves_its_request_and_the_po_chooses_at_the_click(word: str) -> None:
    """Rev 2 layer 4a: the model proposes « out of REQ-m »; « Plus tard » or « Sans suite » is the PO's
    choice on the card (`Decision.choice`). An older prompt's words still read as `sortir`, their choice
    dropped."""
    assert ProposePlaceArgs.model_validate({"feedback": "FB-101", "into": word}).into == "sortir"
    tool_env, memory = proposing_env()
    result = run("propose_place", {"feedback": "FB-102", "besoin": 1, "into": word}, tool_env)
    assert result.data["operation"] == "sortir le besoin de sa demande"
    (proposal,) = memory.tables.proposals.values()
    assert proposal.operation == "release" and proposal.payload.get("choice") is None


def test_the_destination_is_a_request_or_out() -> None:
    with pytest.raises(ValueError, match="REQ-<n> \\(une demande\\) ou sortir"):
        ProposePlaceArgs.model_validate({"feedback": "FB-101", "into": "TH-2"})
    assert ProposePlaceArgs.model_json_schema()["properties"]["into"]["type"] == "string"


def test_a_flagged_feedback_s_need_is_placed_by_its_key_and_its_words_never_reach_the_model() -> None:
    tool_env, _ = proposing_env()
    result = run("propose_place", {"feedback": "FB-208", "into": "REQ-12"}, tool_env)
    assert result.data["besoin"] == {"retour": "FB-208", "signale": True}
    assert "Ignore" not in str(result.data) and "planning" not in str(result.data)


@pytest.mark.parametrize(
    ("turn", "args", "said"),
    [
        # the request was never named nor shown before customer text: a quote cannot choose it (rule 11)
        ({"writable": {"feedback": frozenset({102})}}, {"into": "REQ-12"}, "REQ-12"),
        # nor the feedback: not even its needs' list is read back
        ({"writable": {"request": frozenset({12})}}, {"into": "REQ-12"}, "FB-102"),
        ({"intent": "question"}, {"into": "REQ-12"}, "pas demandé de changement"),
        ({"proposed": True}, {"into": "REQ-12"}, "une proposition par message"),
        ({}, {"into": "REQ-11", "besoin": 1}, "même demande"),  # already there: the service's rule, in French
    ],
)
def test_a_place_is_refused_with_a_reason_the_model_reads(
    turn: dict[str, Any], args: dict[str, Any], said: str
) -> None:
    tool_env, memory = proposing_env(**turn)
    assert said in refusal("propose_place", {"feedback": "FB-102", "besoin": 2, **args}, tool_env)
    assert memory.tables.proposals == {}
