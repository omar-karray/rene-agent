"""The trusted note René reads about a waiting proposal (`graph/proposals.py`): rev 2's operations said by
key, never by a need's sentence (rule 11), each from the card's own diff."""

import asyncio

import pytest

from app.assistant.graph.proposals import what_it_does
from app.changes.ops.base import OperationArgs
from app.changes.ops.bug_severity import BugSeverityArgs
from app.changes.ops.create_theme import CreateThemeArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from app.changes.ops.release import ReleaseArgs
from app.changes.service import Changes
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
