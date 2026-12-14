"""René's context budget (René v2 P1, ADR-061): tokens estimated by a written rule, each call's window read
per model and its room enforced, every block reported. Pure: no model ever counts."""

from typing import Any

import pytest

from app.assistant.memory.budget import (
    BLOCKS,
    CHARS_PER_TOKEN,
    DEFAULT_WINDOW,
    ContextBudget,
    ContextOverflow,
    Window,
    abridge,
    check_room,
    estimate_tokens,
    fit_levels,
    measure,
    resolve_window,
)

# A request as `get_object` renders it (`readers.objects.fetch_request`), cut to what the tests need.
REQUEST: dict[str, Any] = {
    "ref": "REQ-51",
    "type": "request",
    "label": "Exporter le planning en iCalendar pour les équipes terrain du chantier",
    "kind": "feature",
    "status": "matched",
    "description": "Les chefs d'équipe veulent recevoir le planning dans leur agenda. " * 3,
    "evidence_count": 11,
    "accounts": 9,
    "theme": {"ref": "TH-6", "type": "theme", "label": "Agenda"},
    "backlog_match_ref": None,
    "priority": {
        "state": "ranked",
        "rank": 4,
        "rice": 3.75,
        "reach": {"accounts": 9, "by_segment": {"mid": 5, "smb": 4}},
        "impact": {"level": "medium", "value": 1.0, "justification": "Un gain net pour les équipes. " * 6},
        "moscow": {"category": "should", "reason": "within_budget"},
        "rationale": "Il faudrait atteindre au moins 14 comptes pour passer devant la demande suivante. " * 2,
        "cited_feedback_refs": ["FB-71", "FB-72"],
        "flags": [],
    },
    "stories": [{"ref": "US-3", "type": "story", "label": "Abonner son agenda", "status": "draft"}],
    "needs": [
        {"feedback_ref": "FB-71", "kind": "feature", "besoin": "Le planning. " * 8, "section_refs": []},
        {"feedback_ref": "FB-72", "kind": "feature", "besoin": "Un flux. " * 8, "section_refs": ["wiki:3"]},
    ],
    "needs_note": "besoins : un par retour et par chose demandée ; "
    "resolution, ce que la documentation du produit en dit",
    "quotes": [{"ref": "FB-71", "label": "Maçonnerie Andrieu", "texte_client": "On veut le planning. " * 9}],
}


@pytest.mark.parametrize(("text", "tokens"), [("", 0), ("abc", 1), ("abcd", 1), ("abcde", 2), ("é" * 8, 2)])
def test_tokens_are_characters_over_four_rounded_up(text: str, tokens: int) -> None:
    assert CHARS_PER_TOKEN == 4
    assert estimate_tokens(text) == tokens


def test_the_budget_of_the_plan() -> None:
    budget = ContextBudget()
    assert (budget.instructions, budget.focus, budget.history, budget.results, budget.total) == (
        1500,
        400,
        1200,
        4000,
        8000,
    )
    assert budget.window is None and budget.fit is None


# ── The window: the model's, the settings', the default; the room it leaves (ADR-061) ───────────────


def test_the_window_is_the_model_s_then_the_settings_then_the_default() -> None:
    """One stack runs several models: the chosen model's own window wins (its catalog entry), then
    `CONTEXT_WINDOW`, then LM Studio's default loaded context."""
    assert resolve_window(32_768, 16_384, 2000) == Window(32_768, "model", 2000)
    assert resolve_window(None, 16_384, 2000) == Window(16_384, "settings", 2000)
    assert resolve_window(None, None, 2000) == Window(DEFAULT_WINDOW, "default", 2000)
    assert DEFAULT_WINDOW == 8192


def test_the_room_is_the_window_less_the_output_and_a_quarter_of_the_rest() -> None:
    """chars/4 runs about 18 % under Gemma's count (3.28 characters a token, measured): an estimate within a
    room of three quarters of what the output leaves stays within the window down to 3 characters a token."""
    window = Window(8192, "default", 2000)
    assert (window.margin, window.room) == (1548, 4644)
    assert Window(32_768, "model", 2000).room == 23_076
    assert Window(1000, "model", 2000).room == 0  # an output cap over the window leaves no room, never < 0


def test_a_budget_for_its_model_keeps_the_settings_window_as_its_fallback() -> None:
    budget = ContextBudget(window=16_384)
    assert budget.for_model(None, 2000).fit == Window(16_384, "settings", 2000)
    assert budget.for_model(65_536, 1000).fit == Window(65_536, "model", 1000)


def test_a_call_over_its_room_raises_and_says_whether_a_fresh_thread_would_fit() -> None:
    budget = ContextBudget().for_model(8192, 2000)  # room 4,644
    check_room("agent", 4644, 3000, budget)  # exactly the room: it fits
    with pytest.raises(ContextOverflow) as long:
        check_room("agent", 4645, 3000, budget)
    assert not long.value.fresh and long.value.window.room == 4644
    with pytest.raises(ContextOverflow) as small:
        check_room("agent", 5000, 4700, budget)
    assert small.value.fresh  # its instructions, tools and question alone are over
    check_room("agent", 99_999, 99_999, ContextBudget())  # no model resolved: nothing enforced


def test_a_call_s_report_holds_every_block_its_total_and_what_is_over() -> None:
    sizes = {
        "instructions": 600,
        "tools": 1200,
        "history": 300,
        "question": 20,
        "results": 4500,
        "screen": 30,
    }
    report = measure("agent", sizes, cut={"results": 1}, budget=ContextBudget())
    assert list(report["blocks"]) == list(BLOCKS)
    assert report["blocks"]["focus"] == 0  # a block the call did not have
    assert report["total"] == 6650
    assert report["over"] == ["instructions", "results"]  # instructions and tools share their 1,500
    assert report["cut"] == {"results": 1}
    assert report["window"] is None and report["room"] is None and report["window_warning"] is False


def test_a_report_says_the_window_its_source_the_room_and_warns_near_it() -> None:
    budget = ContextBudget().for_model(None, 2000)  # the default 8,192: room 4,644, warned from 3,715
    assert measure("answer", {"results": 3700}, cut={}, budget=budget)["window_warning"] is False
    report = measure("answer", {"results": 3800}, cut={}, budget=budget, kept={"history": 0})
    assert report["window_warning"] is True
    assert (report["window"], report["window_source"], report["output"]) == (8192, "default", 2000)
    assert (report["margin"], report["room"], report["kept"]) == (1548, 4644, {"history": 0})


def test_a_total_over_the_budget_is_reported() -> None:
    report = measure(
        "agent",
        {"tools": 1000, "results": 2900, "history": 1100, "focus": 390, "question": 4000},
        cut={},
        budget=ContextBudget(),
    )
    assert "total" in report["over"]


# ── This turn's results: whole, abridged, or their keys (ADR-072) ───────────────────────────────────


def test_an_abridged_result_keeps_every_figure_and_drops_the_prose() -> None:
    """What a comparison reads stays (the bench: « REQ-221 touche 8 comptes », the 8 borrowed from the other
    request's counterfactual, because the first request had been cut to its ids)."""
    short = abridge(REQUEST)
    assert short["accounts"] == 9 and short["evidence_count"] == 11
    assert (short["ref"], short["label"], short["kind"], short["status"]) == (
        "REQ-51",
        REQUEST["label"],  # a name is kept whatever its length
        "feature",
        "matched",
    )
    priority = short["priority"]
    assert (priority["rank"], priority["rice"], priority["reach"]["accounts"]) == (4, 3.75, 9)
    assert priority["reach"]["by_segment"] == {"mid": 5, "smb": 4}
    assert priority["moscow"] == {"category": "should", "reason": "within_budget"}
    assert short["backlog_match_ref"] is None  # « no match » is a fact
    # the prose goes: the description, the justification, the rationale (its « 14 comptes » with it), the note
    assert "description" not in short and "rationale" not in priority
    assert "justification" not in priority["impact"]
    assert "needs_note" not in short and "14" not in str(short)
    # a list of rows inside the object keeps its rows' keys: no quote, no need's words
    assert short["needs"] == ["FB-71", "FB-72"] and short["quotes"] == ["FB-71"]
    assert short["stories"] == ["US-3"]
    assert "planning" not in str({k: v for k, v in short.items() if k != "label"})
    assert estimate_tokens(str(short)) < estimate_tokens(str(REQUEST)) / 2


def test_a_list_tool_s_rows_keep_their_own_facts() -> None:
    ranking = {
        "total": 2,
        "items": [
            {"rank": 1, "ref": "REQ-51", "label": "iCal", "rice": 3.75, "reach_accounts": 9, "flags": []},
            {"rank": 2, "ref": "REQ-52", "label": "PDF", "rice": 2.5, "reach_accounts": 4, "note": "x" * 200},
        ],
    }
    assert abridge(ranking) == {
        "total": 2,
        "items": [
            {"rank": 1, "ref": "REQ-51", "label": "iCal", "rice": 3.75, "reach_accounts": 9},
            {"rank": 2, "ref": "REQ-52", "label": "PDF", "rice": 2.5, "reach_accounts": 4},
        ],
    }
    assert abridge({"erreur": "x" * 200}) == {"erreur": "x" * 200}  # what failed is never dropped


def test_an_abridged_object_keeps_its_size_line() -> None:
    # Session 110, set 3F23: REQ-208 abridged kept evidence_count 48 and needs_count 52 but lost the size
    # line that tells them apart, and Mistral answered « 52 retours ». The line is code's (ADR-086).
    taille = "48 retours de 24 comptes, 8 montrés ; 3 citations montrées ; 52 besoins lus dans ces retours"
    data = {"items": [{"ref": "REQ-208", "evidence_count": 48, "needs_count": 52, "taille": taille}]}
    assert abridge(data)["items"][0]["taille"] == taille


def test_results_are_sent_whole_then_abridged_then_as_keys_from_the_newest() -> None:
    # (whole, abridged, keys) per result, oldest first
    assert fit_levels([(1500, 300, 20), (1700, 320, 20)], 4000) == ["whole", "whole"]
    assert fit_levels([(1500, 300, 20), (1700, 320, 20), (1600, 300, 20)], 4000) == [
        "abridged",
        "whole",
        "whole",
    ]
    assert fit_levels([(900, 300, 20)] * 2 + [(3900, 900, 20)], 4000) == ["keys", "keys", "whole"]
    assert fit_levels([(5000, 900, 20)], 4000) == ["whole"]  # whole past the budget: the call is about it
    assert fit_levels([], 4000) == []


def test_only_the_window_shortens_the_newest_result_once_every_older_one_is_down_to_its_keys() -> None:
    # A model loaded with an 8k window: a `get_items` result past what it leaves failed the turn (14 Dec).
    # The window's room (`ceiling`) is hard, the results budget is not for the newest (ADR-072).
    assert fit_levels([(5000, 900, 20)], 4000, ceiling=6000) == ["whole"]
    assert fit_levels([(900, 300, 20), (5000, 900, 20)], 4000, ceiling=5100) == ["keys", "whole"]
    assert fit_levels([(900, 300, 20), (5000, 900, 20)], 4000, ceiling=2000) == ["keys", "abridged"]
    assert fit_levels([(900, 300, 20), (5000, 900, 20)], 4000, ceiling=500) == ["keys", "keys"]
    assert fit_levels([(5000, 900, 20)], 4000, ceiling=None) == ["whole"]  # no window known: as before


def test_every_result_keeps_its_figures_before_an_older_one_is_sent_whole() -> None:
    # Bench session 108, set 3F23 (« REQ-221, REQ-208 ou REQ-247 : laquelle a le plus de retours ? »):
    # three whole requests read one by one. Filling from the newest, REQ-208 went whole and REQ-221 fell
    # to its keys, so its 22 feedback were « pas disponible ». Abridged first for all, then whole while it
    # fits: every count stays (ADR-086).
    sizes = [(2179, 420, 25), (2069, 390, 25), (1564, 400, 25)]  # measured: whole, abridged + note, keys
    assert fit_levels(sizes, 4000) == ["abridged", "abridged", "whole"]
    # Room left after every result is abridged goes to the newest older ones first.
    sizes = [(1500, 300, 20), (1200, 300, 20), (1500, 300, 20)]
    assert fit_levels(sizes, 4000) == ["abridged", "whole", "whole"]
