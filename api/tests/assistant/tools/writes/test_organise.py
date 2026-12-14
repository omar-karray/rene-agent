"""Merge, move, delete and a new theme (`app/assistant/tools/writes/organise.py`): proposals the PO decides,
built as typed `/changes` args (ADR-117), on requests or themes (LT.1, LT 5b), the changes service's rules
holding. Bound in « Organiser les demandes »: the binding decides it (`graph/binding.py`), not the tool."""

from typing import Any

import pytest

from app.changes.ops.create_theme import CreateThemeArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from app.changes.ops.move import MoveArgs
from tests.assistant.support.proposing import proposing_env, recorded
from tests.assistant.support.turn_tools import refusal, run


@pytest.mark.parametrize(
    ("name", "args", "built", "word"),
    [
        (
            "propose_merge",
            {"absorbed": "REQ-12", "into": "REQ-11"},
            MergeArgs(absorbed=12, into=11),
            "fusionner",
        ),
        (
            "propose_merge",
            {"absorbed": "TH-2", "into": "TH-1"},
            MergeThemeArgs(absorbed=2, into=1),
            "fusionner les thèmes",
        ),
        ("propose_move", {"request": "REQ-12", "theme": "TH-2"}, MoveArgs(request=12, theme=2), "déplacer"),
        (
            "propose_delete",
            {"ref": "REQ-12", "besoins": "plus_tard"},
            DeleteArgs(request=12, choice="later"),
            "pas une demande",
        ),
        ("propose_delete", {"ref": "TH-2"}, DeleteThemeArgs(theme=2), "supprimer le thème"),
        (
            "propose_theme",
            {"label": "Impression", "requests": ["REQ-12"], "summary": "Tout ce qui s'imprime."},
            CreateThemeArgs(label="Impression", requests=(12,), summary="Tout ce qui s'imprime."),
            "nouveau thème",
        ),
    ],
)
def test_each_organise_proposal_is_built_as_its_operation_and_waits_for_the_po(
    name: str, args: dict[str, Any], built: Any, word: str
) -> None:
    tool_env, memory = proposing_env(skill="organiser")
    result = run(name, args, tool_env)
    assert result.proposal_id is not None and result.data["operation"] == word
    assert result.data["statut"] == "waiting" and memory.entries == []  # nothing applied
    _, body = recorded(memory)
    reserved = {"theme"} if isinstance(body, CreateThemeArgs) else set()  # the id the service reserves
    assert body.model_dump(exclude=reserved) == built.model_dump(exclude=reserved)


@pytest.mark.parametrize(
    ("name", "args", "turn", "said"),
    [
        ("propose_merge", {"absorbed": "REQ-12", "into": "REQ-12"}, {}, "même demande"),
        ("propose_merge", {"absorbed": "REQ-12", "into": "TH-1"}, {}, "pas une demande avec un thème"),
        ("propose_delete", {"ref": "TH-1"}, {}, "contient encore des demandes"),  # TH-1 holds REQ-11
        (
            "propose_delete",
            {"ref": "REQ-12"},
            {"writable": {"request": frozenset({11})}},
            "REQ-12",
        ),  # rule 11
        (
            "propose_theme",
            {"label": "Impression", "requests": ["REQ-12"]},
            {"intent": "question"},
            "pas demandé",
        ),
    ],
)
def test_an_organise_proposal_is_refused_with_a_reason_the_model_reads(
    name: str, args: dict[str, Any], turn: dict[str, Any], said: str
) -> None:
    tool_env, memory = proposing_env(**turn)
    assert said in refusal(name, args, tool_env)
    assert memory.tables.proposals == {}


def test_a_request_with_a_story_never_disappears() -> None:
    tool_env, memory = proposing_env()
    memory.tables.stories[12] = 1  # a story was drafted from REQ-12
    assert "story" in refusal("propose_delete", {"ref": "REQ-12"}, tool_env)


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}),
        ("propose_move", {"request": "REQ-12", "theme": "TH-2"}),
        ("propose_delete", {"ref": "REQ-12"}),
    ],
)
def test_a_change_whose_card_waits_in_the_conversation_is_not_proposed_again(
    name: str, args: dict[str, Any]
) -> None:
    # Bench session 230 (set C16B, q21): « Fusionne REQ-290 dans REQ-291 » after the same merge's card was
    # proposed and still waited: René proposed it a second time. The fact, by key, as ADR-125 (4) says it.
    first, memory = proposing_env()
    waiting = run(name, args, first).proposal_id
    again, _ = proposing_env(memory)  # the PO's next message: same conversation, the card still waits

    said = refusal(name, args, again)

    assert f"proposition {waiting}" in said and "attend déjà" in said and "ne la propose pas" in said
    assert list(memory.tables.proposals) == [waiting]  # no second card


def test_another_change_on_the_same_request_is_proposed_beside_a_waiting_card() -> None:
    first, memory = proposing_env()
    run("propose_move", {"request": "REQ-12", "theme": "TH-2"}, first)
    again, _ = proposing_env(memory)
    assert run("propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}, again).proposal_id is not None
    assert len(memory.tables.proposals) == 2
