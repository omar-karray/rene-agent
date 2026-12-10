"""« Compared with the previous run » (TC.9): a run's outcome summary and the diff of two, as pure code."""

from app.domain.run_outcome import (
    AnalysisOutcome,
    PrioritizeOutcome,
    RankedTitle,
    RunCost,
    compare,
    parse_outcome,
    run_cost,
    title_key,
    top_ranked,
)

STEPS = [
    {"node": "read_feedback", "runs": 2, "seconds": 40.0, "llm_calls": 30, "errors": 0},
    {"node": "name_themes", "runs": 1, "seconds": 9.0, "llm_calls": 4, "errors": 0},
    {"node": "save_themes", "runs": 1, "seconds": 0.1, "llm_calls": 0, "errors": 0},
]


def analysis(**fields: object) -> AnalysisOutcome:
    values: dict[str, object] = {
        "themes": 16,
        "requests": {"feature": 15, "bug": 4},
        "bugs_by_severity": {"S1": 1, "S2": 1, "S3": 2},
        "read": 316,
        "unthemed": 41,
        "cost": RunCost(model_calls=350, retries=6, failed=1, seconds=812.4),
    }
    return AnalysisOutcome.model_validate(values | fields)


def ranked(*titles: tuple[str, float]) -> list[RankedTitle]:
    return [RankedTitle(rank=i + 1, title=t, rice=r, moscow="should") for i, (t, r) in enumerate(titles)]


def prioritization(top: list[RankedTitle], **fields: object) -> PrioritizeOutcome:
    values: dict[str, object] = {
        "lens": None,
        "candidates": 19,
        "ranked": len(top),
        "unscored": 0,
        "set_aside": 4,
        "top": top,
        "cost": RunCost(model_calls=45, retries=1, failed=0, seconds=120.0),
    }
    return PrioritizeOutcome.model_validate(values | fields)


# ── the summary ─────────────────────────────────────────────────────────────────────────────────────


def test_the_cost_sums_the_model_calls_of_every_step() -> None:
    assert run_cost(STEPS, retries=2, failed=1, seconds=49.123) == RunCost(
        model_calls=34, retries=2, failed=1, seconds=49.12
    )


def test_the_top_ten_is_taken_by_rank_whatever_the_order_given() -> None:
    items = [(rank, f"Demande {rank}", 10.0 / rank, "could") for rank in range(12, 0, -1)]
    top = top_ranked(items)
    assert [t.rank for t in top] == list(range(1, 11))
    assert top[0] == RankedTitle(rank=1, title="Demande 1", rice=10.0, moscow="could")
    assert top[2].rice == 3.33  # rounded for display, computed by scoring before


def test_a_summary_round_trips_through_the_run_stats() -> None:
    summary = analysis()
    assert parse_outcome({"outcome": summary.model_dump(mode="json")}) == summary
    top = prioritization(ranked(("Export PDF du Gantt", 12.5)))
    assert parse_outcome({"outcome": top.model_dump(mode="json")}) == top


def test_an_older_run_or_a_broken_summary_reads_as_none() -> None:
    assert parse_outcome({"extracted": 12}) is None
    assert parse_outcome({"outcome": {"graph": "analyze", "themes": "many"}}) is None


# ── the diff ────────────────────────────────────────────────────────────────────────────────────────


def test_titles_match_whatever_their_case_spacing_or_accents_encoding() -> None:
    assert title_key("  Export  PDF du Gantt ") == title_key("export pdf du gantt")
    assert title_key("Écran d'accueil") == title_key("Écran d'accueil")  # NFC and NFD
    assert title_key("Export PDF") != title_key("Export CSV")


def test_analysis_counts_are_compared_key_by_key() -> None:
    before = analysis()
    after = analysis(
        themes=17,
        requests={"feature": 15, "bug": 5},
        bugs_by_severity={"S1": 2, "S3": 2},
        unthemed=30,
        cost=RunCost(model_calls=20, retries=0, failed=0, seconds=60.0),
    )
    changes = {c.name: (c.before, c.after, c.delta) for c in compare(before, after).changes}
    assert changes["themes"] == (16, 17, 1)
    assert changes["requests · bug"] == (4, 5, 1)
    assert changes["requests · feature"] == (15, 15, 0)
    assert changes["bugs · S2"] == (1, None, None)  # gone: no delta to invent
    assert changes["feedback in no theme"] == (41, 30, -11)
    assert changes["model calls"] == (350, 20, -330)
    assert changes["seconds"] == (812.4, 60.0, -752.4)
    assert compare(before, after).ranking == []


def test_the_ranking_is_matched_by_title_and_says_what_entered_left_and_moved() -> None:
    before = prioritization(
        ranked(("Export PDF du Gantt", 12.5), ("SSO SAML", 9.0), ("Intégration Slack", 4.0))
    )
    after = prioritization(
        ranked(("SSO SAML", 11.0), ("export pdf du gantt", 10.0), ("Mode hors ligne", 3.0))
    )
    moves = {m.title: m for m in compare(before, after).ranking}

    assert [m.title for m in compare(before, after).ranking] == [
        "SSO SAML",
        "export pdf du gantt",
        "Mode hors ligne",
        "Intégration Slack",
    ]  # the new top first, in its order, then what left
    sso = moves["SSO SAML"]
    assert (sso.status, sso.rank_before, sso.rank_after, sso.rice_before, sso.rice_after) == (
        "moved", 2, 1, 9.0, 11.0
    )  # fmt: skip
    assert moves["export pdf du gantt"].rank_before == 1  # the same request, its title written again
    assert moves["Mode hors ligne"].status == "new" and moves["Mode hors ligne"].rank_before is None
    assert moves["Intégration Slack"].status == "left" and moves["Intégration Slack"].rank_after is None


def test_an_unchanged_rank_is_same_even_when_the_score_moved() -> None:
    before = prioritization(ranked(("SSO SAML", 9.0)))
    after = prioritization(ranked(("SSO SAML", 9.5)))
    (move,) = compare(before, after).ranking
    assert (move.status, move.rice_before, move.rice_after) == ("same", 9.0, 9.5)


def test_a_lens_change_is_reported_with_the_counts() -> None:
    before = prioritization(ranked(("SSO SAML", 9.0)))
    after = prioritization(ranked(("SSO SAML", 9.0)), lens="enterprise")
    assert compare(before, after).lens_changed is True
    assert compare(before, before).lens_changed is False
