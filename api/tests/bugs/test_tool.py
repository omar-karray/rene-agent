"""`draft_bug_sheet` (plan LB.2): René drafts a bug's sheet in the chat, bounded like `draft_story` (ADR-112),
and never sends it: the result tells the model the send is the PO's click (rule 4). Offline: the chat's fake
world (`tests/assistant/support/world.py`: REQ-14 and REQ-16 are bugs, REQ-11 a feature) and a fake port."""

from typing import Any

from app.assistant.tools.env import ToolEnv
from app.bugs.basis import NotABug
from app.bugs.runner import AlreadySent
from app.core.llm import LLMUnavailable
from app.stories.basis.select import NoNeedToShow
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.bugs.support import FakeBugSheets, card


def env(sheets: FakeBugSheets | None = None, **turn: Any) -> ToolEnv:
    base: dict[str, Any] = {"writable": {"request": frozenset({11, 14, 16})}}
    base["bug_sheets"] = sheets if sheets is not None else FakeBugSheets(card(14))
    return ToolEnv(data=FakeData(), drafts=FakeDrafts(), **{**base, **turn})


def test_a_named_bug_gets_its_waiting_sheet_and_the_model_learns_the_send_is_the_pos() -> None:
    sheets = FakeBugSheets(card(14))
    result = run("draft_bug_sheet", {"request": "REQ-14"}, env(sheets))
    assert sheets.asked == [14] and result.bug_sheet_id == 101
    assert result.refs == {"request": [14], "feedback": [21, 22]}
    data = result.data
    assert (data["bug_ref"], data["gravite"], data["attend_la_po"]) == ("REQ-14", "S2", True)
    assert data["preuves"] == ["FB-21", "FB-22"] and data["comptes"] == ["ACC-03", "ACC-07"]
    assert "Valider et envoyer dans Plane" in data["envoi"] and "tu n'envoies rien" in data["envoi"]
    assert "impact" not in data and "steps" not in data  # René's words are on the card, not re-read


def test_the_bounds() -> None:
    sheets = FakeBugSheets(card(14))
    assert "ne se rédige pas ici" in refusal("draft_bug_sheet", {"request": "REQ-14"}, env(bug_sheets=None))
    assert "une seule rédaction" in refusal("draft_bug_sheet", {"request": "REQ-14"}, env(drafted=True))
    assert "n'a pas demandé" in refusal("draft_bug_sheet", {"request": "REQ-14"}, env(intent="question"))
    assert "ni nommée" in refusal("draft_bug_sheet", {"request": "REQ-16"}, env(writable={"request": [14]}))
    assert "fonctionnalité" in refusal("draft_bug_sheet", {"request": "REQ-11"}, env(sheets))
    assert "n'existe pas" in refusal(
        "draft_bug_sheet", {"request": "REQ-99"}, env(writable={"request": [99]})
    )
    assert sheets.asked == []


class Failing(FakeBugSheets):
    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    async def draft(self, request_id: int) -> Any:
        raise self.error


def test_what_the_graph_refuses_is_a_french_refusal() -> None:
    told = {
        "déjà dans Plane": AlreadySent("sent", 101, "wi-1"),
        "fonctionnalité": NotABug("reclassified"),
        "aucun besoin": NoNeedToShow(14),
        "a échoué": LLMUnavailable("down"),
    }
    for said, error in told.items():
        assert said in refusal("draft_bug_sheet", {"request": "REQ-14"}, env(Failing(error))), said
