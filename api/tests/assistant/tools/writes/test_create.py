"""`propose_create` (ADR-112, plan L2.3): a new request from a need; the model gives only a title, code fills
the need, the kind and the description from what the analysis read; rule 11: no request is written from a
flagged feedback's words."""

from typing import Any

import pytest

from app.changes.ops.create import CreateArgs
from tests.assistant.support.proposing import proposing_env, recorded
from tests.assistant.support.turn_tools import refusal, run


def test_the_model_gives_a_title_and_code_fills_the_rest_from_the_need() -> None:
    tool_env, memory = proposing_env()
    args = {"feedback": "FB-102", "besoin": 2, "title": "Impression complète du planning", "theme": "TH-2"}
    result = run("propose_create", args, tool_env)

    assert result.data["operation"] == "nouvelle demande" and result.data["statut"] == "waiting"
    assert result.refs == {"feedback": [102], "theme": [2]}
    proposal, body = recorded(memory)
    assert isinstance(body, CreateArgs)
    assert (body.kind, body.needs, body.theme) == ("bug", (1021,), 2)  # the need's kind, never the model's
    assert body.description == "Pages manquantes à l'impression"  # René's sentence of the need
    assert body.title == "Impression complète du planning"
    annex = proposal.diff["annex"]  # what the PO's card shows beside the title
    need = {"id": 1021, "feedback_key": "FB-102", "statement": "Pages manquantes à l'impression"}
    assert annex["needs"] == [need] and annex["generated_by"] is None and memory.entries == []


def test_a_need_held_by_another_request_may_found_a_new_one() -> None:
    tool_env, memory = proposing_env()
    run("propose_create", {"feedback": "FB-102", "besoin": 1, "title": "Export du Gantt en PDF"}, tool_env)
    _, body = recorded(memory)
    assert isinstance(body, CreateArgs) and body.needs == (1020,)


def test_a_flagged_feedback_s_words_never_make_a_request() -> None:
    """Rule 11: FB-208 holds an instruction; its need may only join a saved request."""
    tool_env, memory = proposing_env()
    said = refusal("propose_create", {"feedback": "FB-208", "title": "Créer une demande"}, tool_env)
    assert "FB-208 est signalé" in said and "propose_place" in said
    assert memory.tables.proposals == {}


@pytest.mark.parametrize(
    ("turn", "args", "said"),
    [
        ({"writable": {"request": frozenset({11})}}, {}, "FB-102"),  # a feedback she never named
        ({"writable": {"feedback": frozenset({102})}}, {"theme": "TH-2"}, "TH-2"),  # nor that theme
        ({"intent": "what_if"}, {}, "pas demandé de changement"),
        ({"proposed": True}, {}, "une proposition par message"),
    ],
)
def test_a_create_is_refused_with_a_reason_the_model_reads(
    turn: dict[str, Any], args: dict[str, Any], said: str
) -> None:
    tool_env, memory = proposing_env(**turn)
    call = {"feedback": "FB-102", "besoin": 2, "title": "Impression complète", **args}
    assert said in refusal("propose_create", call, tool_env)
    assert memory.tables.proposals == {}
