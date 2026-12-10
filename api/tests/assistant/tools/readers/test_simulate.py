"""`simulate_ranking` (ADR-091): a what-if computed by code and never saved, listing only what moves and
the cut line before and after; refused on a bug, a request not ranked or no change."""

from app.assistant.tools.env import ToolEnv
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts


# ── simulate_ranking: a what-if, computed by code, never saved ───────────────────────────────────────
def test_a_what_if_lists_only_what_moves_and_the_cut_line_before_and_after() -> None:
    data = FakeData()
    result = run(
        "simulate_ranking",
        {"changes": [{"request": "REQ-12", "effort_points": 1}]},
        ToolEnv(data, FakeDrafts()),
    )
    moved = result.data["moves"]
    assert [(m["ref"], m["position_avant"], m["position_apres"]) for m in moved] == [
        ("REQ-12", 2, 1),
        ("REQ-11", 1, 2),
    ]
    assert moved[0]["ligne_de_coupe"] == "entre dans le prochain sprint"
    assert (result.data["ligne_de_coupe_avant"], result.data["ligne_de_coupe_apres"]) == (1, 2)
    assert "rien n'est enregistré" in result.data["note"]
    assert result.preview is not None and result.preview["moves"][0]["key"] == "REQ-12"  # the chat's list
    assert data.previews[0].changes[0].effort_points == 1


def test_a_what_if_on_a_bug_a_request_not_ranked_or_with_nothing_changed_is_refused() -> None:
    tool_env = ToolEnv(FakeData(), FakeDrafts())
    assert "bug" in refusal(
        "simulate_ranking", {"changes": [{"request": "REQ-14", "moscow": "must"}]}, tool_env
    )
    assert "plan" in refusal(
        "simulate_ranking", {"changes": [{"request": "REQ-15", "moscow": "must"}]}, tool_env
    )
    assert refusal("simulate_ranking", {"changes": [{"request": "REQ-11"}]}, tool_env)
