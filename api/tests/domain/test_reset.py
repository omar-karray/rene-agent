"""Reset analysis (TC.9): what each scope clears and keeps, as pure code."""

import pytest

from app.domain.reset import (
    CLEARED_ALWAYS,
    KEPT_ALWAYS,
    PO_DECISIONS,
    READING,
    SCOPES,
    ResetPlan,
    plan,
    preview,
)


def test_grouping_clears_what_rene_grouped_and_keeps_his_readings() -> None:
    grouping = plan("grouping")
    assert grouping.clears == CLEARED_ALWAYS
    assert not grouping.readings
    assert set(READING).isdisjoint(grouping.clears)
    assert grouping.keeps == (*PO_DECISIONS, *KEPT_ALWAYS, *READING)  # what the PO shaped is kept too


def test_reading_also_clears_the_readings_and_their_vectors() -> None:
    reading = plan("reading")
    assert reading.readings
    assert reading.clears == (*CLEARED_ALWAYS, *READING)
    assert reading.keeps == (*PO_DECISIONS, *KEPT_ALWAYS)


@pytest.mark.parametrize("scope", SCOPES)
def test_a_scope_never_clears_the_dataset_or_the_history(scope: str) -> None:
    chosen = plan(scope)  # type: ignore[arg-type]
    assert {"feedback", "accounts", "runs", "model calls", "chat threads"} <= set(chosen.keeps)
    assert set(chosen.clears).isdisjoint(chosen.keeps)
    # Rene's own Plane items always leave: a pass must never match a need to a story an earlier pass pushed.
    assert chosen.clears[0] == "plane work items"


def test_an_unknown_scope_is_refused() -> None:
    with pytest.raises(ValueError, match="scope"):
        plan("everything")  # type: ignore[arg-type]


def test_the_preview_lists_counts_in_plan_order_and_says_what_the_next_analysis_costs() -> None:
    counts = {
        "plane work items": 2,
        "scores": 40,
        "stories": 3,
        "evidence": 250,
        "need links": 300,
        "requests": 19,
        "theme links": 270,
        "themes": 16,
        "needs": 380,
        "readings": 316,
        "embeddings": 316,
        "feedback": 316,
        "accounts": 30,
        "runs": 61,
        "model calls": 2400,
        "chat threads": 4,
    }
    grouping = preview(plan("grouping"), counts, plane_error=None)
    assert [(line.what, line.count) for line in grouping.clears] == [
        ("plane work items", 2),
        ("scores", 40),
        ("stories", 3),
        ("evidence", 250),
        ("need links", 300),
        ("requests", 19),
        ("theme links", 270),
        ("themes", 16),
    ]
    assert [line.what for line in grouping.keeps][-2:] == ["readings", "embeddings"]
    assert "no reading call" in grouping.next_analysis

    reading = preview(plan("reading"), counts, plane_error=None)
    assert [(line.what, line.count) for line in reading.clears][-3:] == [
        ("needs", 380),
        ("readings", 316),
        ("embeddings", 316),
    ]
    assert "316" in reading.next_analysis  # one call per feedback, counted by code


def test_a_plane_it_cannot_read_leaves_the_count_unknown_and_says_why() -> None:
    shown = preview(plan("grouping"), {"scores": 1}, plane_error="PlaneError: GET /projects/: ConnectError")
    plane = shown.clears[0]
    assert (plane.what, plane.count) == ("plane work items", None)
    assert shown.plane_error is not None and shown.plane_error.startswith("PlaneError")
    assert shown.clears[2].count == 0  # a count the store did not give is zero rows, not unknown


def test_a_plan_is_a_value() -> None:
    assert plan("grouping") == ResetPlan(
        scope="grouping",
        clears=CLEARED_ALWAYS,
        keeps=(*PO_DECISIONS, *KEPT_ALWAYS, *READING),
        readings=False,
    )


@pytest.mark.parametrize("scope", SCOPES)
def test_forgetting_the_pos_decisions_clears_them_first(scope: str) -> None:
    """ADR-065: the dialog's checkbox, off by default. Ticked, the four facts are cleared before anything
    else, then every row as before P6a."""
    kept, forgotten = plan(scope), plan(scope, forget_po=True)  # type: ignore[arg-type]
    assert not kept.forget_po and set(PO_DECISIONS) <= set(kept.keeps)
    assert forgotten.forget_po and forgotten.clears == (*PO_DECISIONS, *kept.clears)
    assert set(PO_DECISIONS).isdisjoint(forgotten.keeps)
    assert set(forgotten.keeps) == set(kept.keeps) - set(PO_DECISIONS)


def test_the_preview_says_what_a_kept_decision_means_for_the_next_analysis() -> None:
    counts = {"feedback": 316, "frozen readings": 16}
    kept = preview(plan("reading"), counts, plane_error=None)
    assert "300" in kept.next_analysis and "PO shaped" in kept.next_analysis
    assert [line.what for line in kept.keeps][: len(PO_DECISIONS)] == list(PO_DECISIONS)
    forgotten = preview(plan("reading", forget_po=True), counts, plane_error=None)
    assert forgotten.forget_po and "316" in forgotten.next_analysis
    assert "PO shaped" not in forgotten.next_analysis


def test_grouping_reopens_the_needs_and_reading_deletes_them() -> None:
    """ADR-057: the needs are the reading's; their links to requests are the grouping's."""
    assert "need links" in plan("grouping").clears and "needs" in plan("grouping").keeps
    assert {"need links", "needs"} <= set(plan("reading").clears)
    clears = plan("grouping").clears
    assert clears.index("evidence") < clears.index("need links") < clears.index("requests")
