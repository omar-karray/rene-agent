"""« Results »: one bench pass across sets, model against model (ADR-096).

Pure first (`app/bench/results.py`): answers grouped by the model that answered whatever the chat, a model
missing from a session, latency percentiles from every session's raw seconds together, « not answered » out
of the rates but counted, an incomplete pass, an empty selection, why it missed, and the trend over the golden
source's versions. Then the route on the store in memory: the default selection (the latest session of each
golden area on its latest version), sessions given by id (any set), 404 for an unknown one, 422 for a list
that is not ids. Offline: no model, no database.
"""

from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from app.assistant.checks.oracles import Facts
from app.bench.model import AnswerView, SessionView
from app.bench.resolve import resolve_sources
from app.bench.results import Selection, SessionInput, area_of, cause_of, results, trend
from app.bench.score import percentile, score_session
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
from app.questiongen.store import SetQuestion
from tests.oracle_facts import REPO, facts
from tests.test_bench import SET_ID, T0, Bench
from tests.test_bench_launch import launch, setup
from tests.test_bench_score import answer, q

A, B = BenchSlot.A, BenchSlot.B
GEMMA = ("local", "google/gemma-test")
MEDIUM = ("mistral", "mistral-medium-test")
RIGHT = "rang 3 [REQ-3](REQ-3)"  # figures 1/1, cites 1/1
QS = [q(f"q0{i}", figures=[("rang", "3")], cites=[("request", [3], "demande")]) for i in (1, 2, 3)]
SELECTION = Selection(mode="given", line="test", sessions=[])


def row(
    aid: int,
    qid: str,
    slot: BenchSlot,
    who: tuple[str, str],
    text: str = RIGHT,
    *,
    seconds: float = 1.0,
    tokens: tuple[int, int] | None = (100, 10),
    kind: BenchErrorKind | None = None,
    session: int = 1,
    cited: bool = True,
) -> AnswerView:
    status = BenchStatus.DONE if kind is None else BenchStatus.FAILED
    refs = ["REQ-3"] if cited else []
    made = answer(text, answer_id=aid, slot=slot, question_id=qid, refs=refs, status=status, error="e")
    return made.model_copy(
        update={
            "session_id": session,
            "provider": who[0],
            "model": who[1],
            "seconds": seconds,
            "input_tokens": tokens[0] if tokens else None,
            "output_tokens": tokens[1] if tokens else None,
            "error": None if kind is None else "e",
            "error_kind": kind,
        }
    )


def session_input(
    sid: int,
    answers: Sequence[AnswerView],
    *,
    title: str = "Golden · wiki et docs",
    source: str | None = "golden:knowledge",
    version: int | None = 3,
    questions: Sequence[SetQuestion] = QS,
    minutes: int = 0,
) -> SessionInput:
    rows = [a.model_copy(update={"session_id": sid}) for a in answers]
    at = T0 + timedelta(minutes=minutes or sid)
    return SessionInput(
        session=SessionView(id=sid, set_id=f"qs-{sid}", label="s", created_at=at, updated_at=at),
        set_id=f"qs-{sid}",
        title=title,
        source=source,
        version=version,
        questions=[x.id for x in questions],
        answers=rows,
        score=score_session(sid, f"qs-{sid}", questions, rows, {}, {}),
    )


def gemma_a_medium_b(sid: int, base: int, gemma_text: str = RIGHT, **kw: Any) -> SessionInput:
    """A session where René A is Gemma and René B is Mistral medium, every question answered."""
    answers = []
    for i, x in enumerate(QS):
        answers.append(row(base + 2 * i, x.id, A, GEMMA, gemma_text))
        answers.append(row(base + 2 * i + 1, x.id, B, MEDIUM))
    return session_input(sid, answers, **kw)


def medium_a_gemma_b(sid: int, base: int, **kw: Any) -> SessionInput:
    """The other way round: Mistral medium in René A, Gemma in René B; Gemma misses the second question."""
    answers = []
    for i, x in enumerate(QS):
        answers.append(row(base + 2 * i, x.id, A, MEDIUM))
        miss = x.id == "q02"
        answers.append(row(base + 2 * i + 1, x.id, B, GEMMA, "rien" if miss else RIGHT, cited=not miss))
    return session_input(sid, answers, title="Golden · comptages", source="golden:figures", **kw)


GEMMA_KEY, MEDIUM_KEY = "local:google/gemma-test", "mistral:mistral-medium-test"


# ── Grouped by the model that answered ──────────────────────────────────────────────────────────────


def test_answers_are_grouped_by_the_model_that_answered_whatever_the_chat() -> None:
    found = results([gemma_a_medium_b(1, 100), medium_a_gemma_b(2, 200)], SELECTION)
    assert [m.key for m in found.models] == [GEMMA_KEY, MEDIUM_KEY]  # the self-hosted first
    assert found.models[0].name == "gemma-test"
    gemma, medium = found.summary[GEMMA_KEY], found.summary[MEDIUM_KEY]
    assert (gemma.tally.passed, gemma.tally.failed, gemma.asked, gemma.judged) == (5, 1, 6, 6)
    assert (medium.tally.passed, medium.asked) == (6, 6)
    assert gemma.pass_rate == pytest.approx(5 / 6) and medium.pass_rate == 1.0
    assert [(a.area, a.session_id) for a in found.areas] == [("wiki et docs", 1), ("comptages", 2)]
    assert found.areas[1].models[GEMMA_KEY].tally.failed == 1
    assert found.layers[0].layer == "objects" and found.layers[0].models[GEMMA_KEY].asked == 6
    assert found.complete is True


def test_a_model_missing_from_a_session_is_said_and_the_pass_is_incomplete() -> None:
    alone = session_input(3, [row(300 + i, x.id, A, GEMMA) for i, x in enumerate(QS)], minutes=3)
    found = results([gemma_a_medium_b(1, 100), alone], SELECTION)
    assert found.coverage[MEDIUM_KEY].sessions == [1] and found.coverage[MEDIUM_KEY].missing == [3]
    missing = found.completeness[1].models[MEDIUM_KEY]
    assert (missing.asked, missing.unasked, missing.complete) == (0, 3, False)
    assert MEDIUM_KEY not in found.areas[1].models
    assert found.complete is False


def test_why_it_missed_counts_failed_checks_with_the_questions_behind_them() -> None:
    found = results([medium_a_gemma_b(2, 200)], SELECTION)
    (figures, cites) = sorted(found.why[GEMMA_KEY], key=lambda m: m.check)[:2]
    assert (figures.check, figures.count) == ("cites", 1)
    assert [(m.session_id, m.question_id, m.verdict) for m in figures.questions] == [(2, "q02", "fail")]
    assert cites.check == "figures" and found.why[MEDIUM_KEY] == []


# ── Speed and cost ──────────────────────────────────────────────────────────────────────────────────


def test_percentiles_come_from_every_session_s_raw_seconds_together() -> None:
    fast = session_input(1, [row(10 + i, x.id, A, GEMMA, seconds=1.0) for i, x in enumerate(QS)])
    slow = session_input(2, [row(20 + i, x.id, A, GEMMA, seconds=10.0 * (i + 1)) for i, x in enumerate(QS)])
    speed = results([fast, slow], SELECTION).speed[GEMMA_KEY]
    assert (speed.p50, speed.p95, speed.answers) == (1.0, 30.0, 6)
    medians = [percentile([1.0, 1.0, 1.0], 0.5), percentile([10.0, 20.0, 30.0], 0.5)]
    assert medians == [1.0, 20.0] and speed.p50 != (1.0 + 20.0) / 2  # never the mean of the medians
    assert speed.mean == round((3 + 60) / 6, 2)
    assert (speed.input_tokens, speed.output_tokens, speed.input_per_answer) == (600, 60, 100.0)


def test_tokens_are_unknown_when_one_answer_did_not_report_them() -> None:
    silent = session_input(1, [row(10, "q01", A, GEMMA, tokens=None), row(11, "q02", A, GEMMA)])
    speed = results([silent], SELECTION).speed[GEMMA_KEY]
    assert (speed.input_tokens, speed.input_per_answer) == (None, None)


# ── Not answered ────────────────────────────────────────────────────────────────────────────────────


def test_not_answered_is_out_of_the_rates_but_counted_and_timeouts_beside_speed() -> None:
    answers = [
        row(10, "q01", B, MEDIUM),
        row(11, "q02", B, MEDIUM, kind=BenchErrorKind.PROVIDER, seconds=0.2),
        row(12, "q03", B, MEDIUM, kind=BenchErrorKind.TIMEOUT, seconds=120),
    ]
    found = results([session_input(1, answers)], SELECTION)
    medium = found.summary[MEDIUM_KEY]
    assert (medium.asked, medium.answered, medium.judged, medium.pass_rate) == (3, 1, 1, 1.0)
    assert medium.tally.not_answered == {"provider": 1, "timeout": 1} and medium.timeouts == 1
    assert found.speed[MEDIUM_KEY].p95 == 1.0 and found.speed[MEDIUM_KEY].timeouts == 1  # no 120 s, no 0.2 s
    gates = {g.name: g for g in found.gates[MEDIUM_KEY]}
    assert gates["Fallback rate"].value == "0.0 % (0/1)"  # judged on the answered turn only
    cover = found.completeness[0].models[MEDIUM_KEY]
    assert (cover.asked, cover.answered, cover.not_answered, cover.complete) == (
        3,
        1,
        {"provider": 1, "timeout": 1},
        False,
    )
    assert found.complete is False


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
    answers = [
        row(10 + i, x.id, B, MEDIUM, kind=BenchErrorKind.PROVIDER).model_copy(update={"error": CREDITS})
        for i, x in enumerate(QS)
    ]
    answers.append(row(20, "q01", A, GEMMA, kind=BenchErrorKind.TIMEOUT))
    (credits, late) = results([session_input(7, answers)], SELECTION).unanswered
    assert (credits.model, credits.kind, credits.cause, credits.count) == (
        MEDIUM_KEY,
        "provider",
        "out of credits (402)",
        3,
    )
    assert [(a.session_id, a.question_id) for a in credits.questions] == [(7, "q01"), (7, "q02"), (7, "q03")]
    assert (late.model, late.cause, late.count) == (GEMMA_KEY, "timed out", 1)


def test_a_running_answer_keeps_the_pass_incomplete() -> None:
    running = answer("", answer_id=10, slot=A, question_id="q01", status=BenchStatus.RUNNING)
    rows = [running.model_copy(update={"provider": GEMMA[0], "model": GEMMA[1]})]
    rows += [row(11 + i, x.id, A, GEMMA) for i, x in enumerate(QS[1:])]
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
    v1_wiki = gemma_a_medium_b(1, 100, gemma_text="rien", version=1)
    v1_figures = medium_a_gemma_b(2, 200, version=1)
    v2_wiki_old = gemma_a_medium_b(3, 300, gemma_text="rien", version=2, minutes=3)
    v2_wiki = gemma_a_medium_b(4, 400, version=2, minutes=4)  # the latest: read
    v2_wiki_cut = session_input(5, [row(500, "q01", A, GEMMA)], version=2, minutes=5)  # newer, incomplete
    series = {
        s.model: s.points for s in trend([v1_wiki, v1_figures, v2_wiki_old, v2_wiki, v2_wiki_cut], AREAS)
    }
    v1, v2 = series[GEMMA_KEY]
    assert (v1.version, v1.passed, v1.judged, v1.sessions, v1.partial) == (1, 2, 6, [1, 2], False)
    assert (v2.version, v2.pass_rate, v2.sessions) == (2, 1.0, [4])
    assert v2.partial is True and v2.missing == ["comptages"]  # no v2 session on that area
    assert [p.pass_rate for p in series[MEDIUM_KEY]] == [1.0, 1.0]


def test_a_session_on_no_golden_area_is_not_in_the_trend() -> None:
    other = gemma_a_medium_b(1, 100, source=None, version=None, title="Mes questions")
    assert trend([other], AREAS) == []


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from setup(tmp_path)


def moved() -> Facts:
    """The state after a change: a new ranking (every RICE one higher), so the golden areas resolve anew."""
    state = facts()
    return replace(
        state, requests=tuple(replace(r, rice=None if r.rice is None else r.rice + 1) for r in state.requests)
    )


def resolved(directory: Path, minute: int = 0, state: Facts | None = None) -> dict[str, str]:
    """The golden source resolved once more on `state` (today's facts by default): each area's key → its
    latest set (a resolution that changes nothing keeps the latest version)."""
    resolutions = resolve_sources(REPO, directory, state or facts(), "golden", T0.replace(minute=minute))
    return {r.key: r.qs.set for r in resolutions}


def ran(bench: Bench, set_id: str) -> int:
    made = launch(bench, set_id=set_id, limit=2)
    assert made.status_code == 201, made.text
    sid = int(made.json()["sessions"][0]["id"])
    bench.settle(sid)
    return sid


def test_by_default_the_latest_session_of_each_golden_area_on_its_latest_version(
    tmp_path: Path, bench: Bench
) -> None:
    v1 = resolved(tmp_path)
    old = ran(bench, v1["golden:knowledge"])
    v2 = resolved(tmp_path, minute=5, state=moved())
    first, latest = ran(bench, v2["golden:knowledge"]), ran(bench, v2["golden:knowledge"])
    other = ran(bench, v2["golden:ranking"])
    got = bench.client.get("/console/bench/results")
    assert got.status_code == 200, got.text
    body = got.json()
    selection = body["selection"]
    # the new ranking moved the ranking area to v2; the wiki area resolved the same, so it stays at v1
    assert v2["golden:knowledge"] == v1["golden:knowledge"] and v2["golden:ranking"] != v1["golden:ranking"]
    assert selection["mode"] == "default"
    assert selection["line"] == "golden, latest version of each area (v1 to v2) · latest session of each area"
    assert sorted(s["session_id"] for s in selection["sessions"]) == sorted([latest, other])
    assert old not in {s["session_id"] for s in selection["sessions"]} and first != latest
    assert len(selection["missing"]) == len(v2) - 2 and body["complete"] is False
    assert {s["version"] for s in selection["sessions"]} == {1, 2}
    assert [m["key"] for m in body["models"]] == ["local:local-configured"]
    assert body["trend_note"] is not None


def test_sessions_given_by_id_may_be_on_any_set(bench: Bench) -> None:
    sid = launch(bench).json()["sessions"][0]["id"]
    bench.settle(sid)
    body = bench.client.get("/console/bench/results", params={"sessions": f"{sid}, {sid}"}).json()
    assert body["selection"]["mode"] == "given" and body["selection"]["line"] == "1 session chosen"
    (only,) = body["selection"]["sessions"]
    assert (only["session_id"], only["set_id"], only["source"], only["version"]) == (sid, SET_ID, None, None)
    assert body["areas"][0]["session_id"] == sid and body["summary"]["local:local-configured"]["asked"] == 2


def test_an_unknown_session_is_404_and_a_list_that_is_not_ids_422(bench: Bench) -> None:
    assert bench.client.get("/console/bench/results", params={"sessions": "999"}).status_code == 404
    assert bench.client.get("/console/bench/results", params={"sessions": "1,two"}).status_code == 422


def test_with_no_golden_session_the_default_selection_is_empty(bench: Bench) -> None:
    body = bench.client.get("/console/bench/results").json()
    assert body["selection"]["sessions"] == [] and body["models"] == [] and body["complete"] is False
    assert body["selection"]["line"] in ("no golden set resolved yet", "no session on a golden set yet")
    assert body["trend"] == []
