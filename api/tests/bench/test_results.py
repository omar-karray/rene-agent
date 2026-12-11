"""« Results »: one bench pass across sets, model against model (ADR-096, ADR-120).

Pure first (`app/bench/results.py`), on sessions of one model each, scored by the fake target's checker:
answers grouped by the model that answered, a model with no session on a set, latency percentiles from every
session's raw seconds together, « not answered » out of the rates but counted, an incomplete pass, an empty
selection, why it missed, the target's own figures, and the trend over the pass's versions. Then the route on
the store in memory and the fake target: the default selection (on each area's latest set, the latest session
of each model), sessions given by id (any set), 404 for an unknown one, 422 for a list that is not ids.
Offline: no model, no database, no René.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.bench.results import area_of, cause_of, percentile, results, trend
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.client import Bench, bench_client
from tests.bench.support.results import (
    GEMMA,
    GEMMA_KEY,
    MEDIUM,
    MEDIUM_KEY,
    QS,
    SELECTION,
    SUMMARISE,
    figures,
    golden,
    ran,
    row,
    session_input,
    wiki,
)
from tests.bench.support.sets import SET_ID, answer

# ── Grouped by the model that answered ──────────────────────────────────────────────────────────────


def test_answers_are_grouped_by_the_model_that_answered_each_session() -> None:
    found = results([*wiki(1, 100), *figures(3, 200)], SELECTION)
    assert [m.key for m in found.models] == [GEMMA_KEY, MEDIUM_KEY]  # the self-hosted first
    assert found.models[0].name == "gemma-test"
    gemma, medium = found.summary[GEMMA_KEY], found.summary[MEDIUM_KEY]
    assert (gemma.tally.passed, gemma.tally.failed, gemma.asked, gemma.judged) == (5, 1, 6, 6)
    assert (medium.tally.passed, medium.asked) == (6, 6)
    assert gemma.pass_rate == pytest.approx(5 / 6) and medium.pass_rate == 1.0
    assert [(a.area, a.session_id) for a in found.areas] == [
        ("wiki et docs", 1),
        ("wiki et docs", 2),
        ("comptages", 3),
        ("comptages", 4),
    ]
    assert found.areas[3].models[GEMMA_KEY].tally.failed == 1 and list(found.areas[3].models) == [GEMMA_KEY]
    assert found.layers[0].layer == "objects" and found.layers[0].models[GEMMA_KEY].asked == 6
    assert found.coverage[GEMMA_KEY].sessions == [1, 4] and found.coverage[GEMMA_KEY].missing == []
    assert found.complete is True


def test_a_model_with_no_session_on_a_set_is_said_and_the_pass_is_incomplete() -> None:
    alone = session_input(5, [row(300 + i, x.id, GEMMA) for i, x in enumerate(QS)], set_id="qs-alone")
    found = results([*wiki(1, 100), alone], SELECTION)
    assert found.coverage[MEDIUM_KEY].sessions == [2] and found.coverage[MEDIUM_KEY].missing == [5]
    assert found.coverage[GEMMA_KEY].missing == []
    assert list(found.completeness[2].models) == [GEMMA_KEY]  # a session reads its own model
    assert found.completeness[2].models[GEMMA_KEY].complete is True
    assert found.complete is False


def test_a_session_nothing_answered_yet_reads_its_own_model_as_unasked() -> None:
    found = results([session_input(1, [])], SELECTION)
    (cover,) = found.completeness[0].models.values()
    assert (cover.questions, cover.asked, cover.unasked, cover.complete) == (3, 0, 3, False)
    assert found.models == [] and found.complete is False


def test_why_it_missed_counts_failed_checks_with_the_questions_behind_them() -> None:
    found = results(figures(3, 200), SELECTION)
    (cites, figures_) = found.why[GEMMA_KEY]
    assert (cites.check, cites.count) == ("cites", 1)
    assert [(m.session_id, m.question_id, m.verdict) for m in cites.questions] == [(4, "q02", "fail")]
    assert figures_.check == "figures" and found.why[MEDIUM_KEY] == []


def test_the_target_s_figures_are_over_each_model_s_answers_and_each_area_s() -> None:
    found = results([*wiki(1, 100), *figures(3, 200)], SELECTION, SUMMARISE)
    assert found.target == {GEMMA_KEY: {"answers": 6}, MEDIUM_KEY: {"answers": 6}}
    assert found.areas[0].target == {GEMMA_KEY: {"answers": 3}}
    assert results([*wiki(1, 100)], SELECTION).target == {GEMMA_KEY: None, MEDIUM_KEY: None}


# ── Speed and cost ──────────────────────────────────────────────────────────────────────────────────


def test_percentiles_come_from_every_session_s_raw_seconds_together() -> None:
    fast = session_input(1, [row(10 + i, x.id, GEMMA, seconds=1.0) for i, x in enumerate(QS)])
    slow = session_input(2, [row(20 + i, x.id, GEMMA, seconds=10.0 * (i + 1)) for i, x in enumerate(QS)])
    speed = results([fast, slow], SELECTION).speed[GEMMA_KEY]
    assert (speed.p50, speed.p95, speed.answers) == (1.0, 30.0, 6)
    medians = [percentile([1.0, 1.0, 1.0], 0.5), percentile([10.0, 20.0, 30.0], 0.5)]
    assert medians == [1.0, 20.0] and speed.p50 != (1.0 + 20.0) / 2  # never the mean of the medians
    assert speed.mean == round((3 + 60) / 6, 2)
    assert (speed.input_tokens, speed.output_tokens, speed.input_per_answer) == (600, 60, 100.0)


def test_tokens_are_unknown_when_one_answer_did_not_report_them() -> None:
    silent = session_input(1, [row(10, "q01", GEMMA, tokens=None), row(11, "q02", GEMMA)])
    speed = results([silent], SELECTION).speed[GEMMA_KEY]
    assert (speed.input_tokens, speed.input_per_answer) == (None, None)


# ── Not answered ────────────────────────────────────────────────────────────────────────────────────


def test_not_answered_is_out_of_the_rates_but_counted_and_timeouts_beside_speed() -> None:
    answers = [
        row(10, "q01", MEDIUM),
        row(11, "q02", MEDIUM, kind=BenchErrorKind.PROVIDER, seconds=0.2),
        row(12, "q03", MEDIUM, kind=BenchErrorKind.TIMEOUT, seconds=120),
    ]
    found = results([session_input(1, answers)], SELECTION, SUMMARISE)
    medium = found.summary[MEDIUM_KEY]
    assert (medium.asked, medium.answered, medium.judged, medium.pass_rate) == (3, 1, 1, 1.0)
    assert medium.tally.not_answered == {"provider": 1, "timeout": 1} and medium.timeouts == 1
    assert found.speed[MEDIUM_KEY].p95 == 1.0 and found.speed[MEDIUM_KEY].timeouts == 1  # no 120 s, no 0.2 s
    cover = found.completeness[0].models[MEDIUM_KEY]
    assert (cover.asked, cover.answered, cover.not_answered, cover.complete) == (
        3,
        1,
        {"provider": 1, "timeout": 1},
        False,
    )
    assert found.complete is False


def test_the_grades_are_over_the_answered_turns_only() -> None:
    answers = [
        row(10, "q01", MEDIUM).model_copy(update={"grade": 5}),
        row(11, "q02", MEDIUM, "fail:answer").model_copy(update={"grade": 2}),
        row(12, "q03", MEDIUM, kind=BenchErrorKind.PROVIDER).model_copy(update={"grade": 1}),
    ]
    grades = results([session_input(1, answers)], SELECTION).summary[MEDIUM_KEY].grades
    assert (grades.answered, grades.graded, grades.mean, grades.good_share) == (2, 2, 3.5, 0.5)
    assert grades.counts == {1: 0, 2: 1, 3: 0, 4: 0, 5: 1}  # the not-answered turn's grade is not counted


CREDITS = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 402 while fetching"
    ' https://api.example.test/v1/chat/completions: {"message":"Out of credits."}'
)


@pytest.mark.parametrize(
    ("kind", "error", "cause"),
    [
        ("provider", CREDITS, "out of credits (402)"),
        (
            "provider",
            "modèle injoignable : mistral: HTTPStatusError: Error response 503 …",
            "service unavailable (503)",
        ),
        (
            "provider",
            "modèle injoignable : mistral: HTTPStatusError: Error response 429",
            "rate limited (429)",
        ),
        (
            "provider",
            "modèle injoignable : local: ConnectError: [Errno 61] refused",
            "the service failed (ConnectError)",
        ),
        ("provider", "anything else", "the service failed"),
        ("timeout", "modèle injoignable : local: ReadTimeout: 120 s", "timed out"),
        ("stopped", "stopped by the PO", "stopped by you"),
        ("interrupted", None, "the bench lost the turn"),
    ],
)
def test_the_cause_is_read_by_code_from_the_detail(kind: Any, error: str | None, cause: str) -> None:
    assert cause_of(kind, error) == cause


def test_the_turns_to_ask_again_are_grouped_by_model_and_cause() -> None:
    credits_out = [
        row(10 + i, x.id, MEDIUM, kind=BenchErrorKind.PROVIDER).model_copy(update={"error": CREDITS})
        for i, x in enumerate(QS)
    ]
    late = session_input(8, [row(20, "q01", GEMMA, kind=BenchErrorKind.TIMEOUT)], set_id="qs-7")
    (credits, timed_out) = results([session_input(7, credits_out), late], SELECTION).unanswered
    assert (credits.model, credits.kind, credits.cause, credits.count) == (
        MEDIUM_KEY,
        "provider",
        "out of credits (402)",
        3,
    )
    assert [(a.session_id, a.question_id) for a in credits.questions] == [(7, "q01"), (7, "q02"), (7, "q03")]
    assert (timed_out.model, timed_out.cause, timed_out.count) == (GEMMA_KEY, "timed out", 1)


def test_a_running_answer_keeps_the_pass_incomplete() -> None:
    running = answer("", answer_id=10, question_id="q01", status=BenchStatus.RUNNING)
    rows = [running.model_copy(update={"provider": GEMMA[0], "model": GEMMA[1]})]
    rows += [row(11 + i, x.id, GEMMA) for i, x in enumerate(QS[1:])]
    found = results([session_input(1, rows)], SELECTION)
    cover = found.completeness[0].models[GEMMA_KEY]
    assert (cover.running, cover.answered, cover.complete) == (1, 2, False) and not found.complete


def test_an_empty_selection_reads_as_nothing_and_is_not_complete() -> None:
    found = results([], SELECTION)
    assert (found.models, found.areas, found.summary, found.complete) == ([], [], {}, False)


def test_an_area_is_the_set_s_title_after_its_family() -> None:
    assert area_of("Golden · classement et tri des bugs", "qs-1") == "classement et tri des bugs"
    assert (area_of("Mes questions", "qs-1"), area_of(None, "qs-1")) == ("Mes questions", "qs-1")


# ── The trend ───────────────────────────────────────────────────────────────────────────────────────


AREAS = {"golden:knowledge": "wiki et docs", "golden:figures": "comptages"}


def test_the_trend_reads_the_latest_complete_session_per_area_and_version() -> None:
    v1_wiki = wiki(1, 100, gemma_text="fail:answer", version=1)
    v1_figures = figures(3, 200, version=1)
    v2_wiki_old = wiki(5, 300, gemma_text="fail:answer", version=2, minutes=5)
    v2_wiki = wiki(7, 400, version=2, minutes=7, set_id="qs-wiki-5")  # the latest on that set: read
    v2_cut = session_input(
        9, [row(500, "q01", GEMMA)], version=2, minutes=9, set_id="qs-wiki-5"
    )  # incomplete
    every = [*v1_wiki, *v1_figures, *v2_wiki_old, *v2_wiki, v2_cut]
    series = {s.model: s.points for s in trend(every, AREAS)}
    v1, v2 = series[GEMMA_KEY]
    assert (v1.version, v1.passed, v1.judged, v1.sessions, v1.partial) == (1, 2, 6, [1, 4], False)
    assert (v2.version, v2.pass_rate, v2.sessions) == (2, 1.0, [7])
    assert v2.partial is True and v2.missing == ["comptages"]  # no v2 session on that area
    assert [p.pass_rate for p in series[MEDIUM_KEY]] == [1.0, 1.0]


def test_a_session_on_no_area_of_the_pass_is_not_in_the_trend() -> None:
    other = wiki(1, 100, source=None, version=None, title="Mes questions")
    assert trend(other, AREAS) == []


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def test_by_default_on_each_area_s_latest_set_the_latest_session_of_each_model(
    tmp_path: Path, bench: Bench
) -> None:
    wiki_v1 = golden(tmp_path, "qs-20261207-090000-0A01", "wiki et docs", "golden:knowledge")
    wiki_v2 = golden(tmp_path, "qs-20261207-090000-0A02", "wiki et docs", "golden:knowledge", version=2)
    ranking = golden(tmp_path, "qs-20261207-090000-0B01", "classement", "golden:ranking")
    golden(tmp_path, "qs-20261207-090000-0C01", "comptages", "golden:figures")  # never asked
    old = ran(bench, wiki_v1.set)
    first, latest = ran(bench, wiki_v2.set), ran(bench, wiki_v2.set)
    medium = ran(bench, wiki_v2.set, provider="mistral")
    other = ran(bench, ranking.set)
    got = bench.client.get("/console/bench/results")
    assert got.status_code == 200, got.text
    body = got.json()
    selection = body["selection"]
    assert selection["mode"] == "default"
    assert selection["line"] == (
        "golden, latest version of each area (v1 to v2) · latest session of each model on each area"
    )
    assert sorted(s["session_id"] for s in selection["sessions"]) == sorted([latest, medium, other])
    assert {old, first}.isdisjoint(s["session_id"] for s in selection["sessions"])
    assert selection["missing"] == ["comptages"] and body["complete"] is False
    assert {s["version"] for s in selection["sessions"]} == {1, 2}
    assert [m["key"] for m in body["models"]] == ["local:gemma-test", "mistral:mistral-medium-test"]
    assert body["coverage"]["mistral:mistral-medium-test"]["missing"] == [other]
    assert body["summary"]["local:gemma-test"]["tally"]["passed"] == 4  # two areas, two questions each
    assert body["target"]["local:gemma-test"] == {"answers": 4}
    assert body["trend_note"] is not None


def test_sessions_given_by_id_may_be_on_any_set(bench: Bench) -> None:
    sid = ran(bench, SET_ID)
    body = bench.client.get("/console/bench/results", params={"sessions": f"{sid}, {sid}"}).json()
    assert body["selection"]["mode"] == "given" and body["selection"]["line"] == "1 session chosen"
    (only,) = body["selection"]["sessions"]
    assert (only["session_id"], only["set_id"], only["source"], only["version"]) == (sid, SET_ID, None, None)
    assert only["model"] == "local:gemma-test" and only["name"].startswith("gemma-test-")
    assert body["areas"][0]["session_id"] == sid and body["summary"]["local:gemma-test"]["asked"] == 2
    assert body["complete"] is True


def test_the_po_s_grades_reach_the_results(bench: Bench) -> None:
    sid = ran(bench, SET_ID)
    first, _ = bench.store.answers_
    graded = bench.client.put(f"/console/bench/sessions/{sid}/answers/{first}", json={"grade": 4})
    assert graded.status_code == 200, graded.text
    body = bench.client.get("/console/bench/results", params={"sessions": str(sid)}).json()
    grades = body["summary"]["local:gemma-test"]["grades"]
    assert (grades["answered"], grades["graded"], grades["mean"], grades["good_share"]) == (2, 1, 4.0, 1.0)


def test_an_unknown_session_is_404_and_a_list_that_is_not_ids_422(bench: Bench) -> None:
    assert bench.client.get("/console/bench/results", params={"sessions": "999"}).status_code == 404
    assert bench.client.get("/console/bench/results", params={"sessions": "1,two"}).status_code == 422


def test_with_no_golden_set_the_default_selection_is_empty(bench: Bench) -> None:
    body = bench.client.get("/console/bench/results").json()
    assert body["selection"]["sessions"] == [] and body["models"] == [] and body["complete"] is False
    assert body["selection"]["line"] == "no golden set yet"
    assert body["trend"] == []
