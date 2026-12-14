"""The activity feed's words (ADR-064 as amended by lane E, `app/domain/activity.py`): one line per run with
what it made, totals in items, a person only when several acted, at most twelve lines for `get_activity` and
five for the digest. Pure: no database, no model."""

from datetime import UTC, datetime, timedelta
from typing import Any, get_args
from zoneinfo import ZoneInfo

from app.domain.activity import (
    DIGEST_LINES,
    LATEST,
    WINDOW_LINES,
    RunReport,
    digest,
    duration,
    facts,
    line,
    short,
    summary,
    when,
    window,
)
from app.domain.vocabulary import ActivityType
from tests.activity.support.fakes import T0, event
from tests.activity.support.window import EVENTS, RUNS

PARIS = ZoneInfo("Europe/Paris")
NEWEST_FIRST = EVENTS[::-1]
LATER = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)  # the database's clock the morning after the window


def lines_of(*newest_first: object, runs: dict[int, RunReport] | None = None) -> list[str]:
    return [short(f) for f in facts(newest_first, runs or {})]  # type: ignore[arg-type]


# ── One fact per run, one per kind of event ─────────────────────────────────────────────────────────

ONE_OF_EACH = [
    event(1, "feedback.ingested", total=3, by_channel={"email": 2, "inapp": 1}),
    event(2, "run.started", run_id=9, graph="analyze"),
    event(3, "run.finished", run_id=8, graph="analyze"),
    event(4, "run.failed", run_id=10, graph="prioritize", error="ValueError"),
    event(5, "run.interrupted", "system", run_id=11, graph="seed"),
    event(6, "ranking.updated", run_id=12, ranked=40),
    event(7, "change.applied", "rene", refs=("REQ-34",), operation="rename"),
    event(8, "change.undone", "po", refs=("TH-3",), operation="rename"),
    event(9, "story.approved", "po", refs=("US-7", "REQ-34")),
    event(15, "story.drafted", "pipeline", refs=("US-8", "REQ-35")),
    event(16, "story.rejected", "po", refs=("US-8", "REQ-35")),
    event(10, "story.pushed", "po", refs=("US-7", "REQ-34"), plane_issue_id="w-1"),
    event(11, "backlog.changed", "system", added=2, removed=0, moved=1),
    event(12, "settings.changed", "po", setting="model", graph="analyze"),
    event(13, "batch.loaded", "po", written=6, batch="b-1", by_channel={"email": 6}),
    event(14, "analysis.reset", "po", scope="grouping", cleared={"requests": 9, "themes": 3, "needs": 40}),
    event(17, "proposal.decided", "po", refs=("REQ-34",), status="rejected"),
    event(18, "story.edited", "po", refs=("US-8", "REQ-35")),
    event(19, "story.deleted", "po", refs=("US-8", "REQ-35")),
    event(20, "story.push_failed", "po", refs=("US-7", "REQ-34")),
    event(21, "provider.added", "po", provider="google-ai-studio"),
    event(22, "provider.key_set", "po", provider="google-ai-studio"),
    event(
        23, "model.verified", "po", provider="google-ai-studio", model="google-ai-studio/gemma-x", passed=True
    ),
    event(24, "model.assigned", "po", setting="model", graph="stories", provider="mistral", model=None),
    event(25, "story.restored", "po", refs=("US-8", "REQ-35")),
    event(26, "provider.deleted", "po", provider="google-ai-studio", models=2),
    event(27, "model.deleted", "po", provider="google-ai-studio", model="google-ai-studio/gemma-x"),
    event(28, "story.set_aside", "po", refs=("US-8", "REQ-35")),
    event(29, "story.taken_back", "po", refs=("US-8", "REQ-35")),
]


def test_every_type_makes_one_fact() -> None:
    assert {e.type for e in ONE_OF_EACH} == set(get_args(ActivityType))
    assert [lines_of(e) for e in ONE_OF_EACH] == [
        ["3 retours reçus (e-mail 2, in-app 1)"],
        ["analyse RUN-9 lancée"],
        ["analyse RUN-8 terminée"],
        ["priorisation RUN-10 en échec"],
        ["chargement du jeu de données RUN-11 interrompu"],
        ["nouveau classement (RUN-12) : 40 demandes classées"],
        ["renommage appliqué (proposé par René) : REQ-34"],
        ["renommage annulé : TH-3"],
        ["story US-7 validée par la PO (REQ-34)"],
        ["story US-8 rédigée par René (REQ-35)"],
        ["story US-8 rejetée par la PO (REQ-35)"],
        ["story US-7 envoyée dans Plane (REQ-34)"],
        ["backlog Plane modifié : 2 éléments ajoutés ; 1 élément a changé d'état"],
        ["réglage : modèle de l'analyse changé"],
        ["1 lot généré chargé : 6 retours déposés (e-mail 6)"],
        ["analyse réinitialisée (regroupement) : 9 demandes effacées ; 3 thèmes effacés"],
        ["proposition ignorée : REQ-34"],
        ["story US-8 modifiée par la PO (REQ-35)"],
        ["story US-8 supprimée par la PO (REQ-35)"],
        ["story US-7 non envoyée dans Plane (REQ-34)"],
        ["fournisseur de modèles ajouté : google-ai-studio"],
        ["clé du fournisseur google-ai-studio changée"],
        ["modèle google-ai-studio/gemma-x vérifié : réussi"],
        ["réglage : modèle des stories changé"],
        ["story US-8 remise par la PO (REQ-35)"],
        ["fournisseur de modèles supprimé : google-ai-studio (2 modèles retirés du catalogue)"],
        ["modèle retiré du catalogue : google-ai-studio/gemma-x"],
        ["story US-8 mise de côté par la PO (REQ-35)"],
        ["story US-8 reprise par la PO (REQ-35)"],
    ]


def test_a_card_the_po_did_on_a_page_reads_as_done_never_stale() -> None:
    assert lines_of(event(1, "proposal.decided", "po", refs=("REQ-34",), status="done")) == [
        "proposition déjà faite par la PO : REQ-34"
    ]


def test_a_run_is_one_line_with_what_it_made_from_its_report() -> None:
    (fact,) = facts([EVENTS[31], EVENTS[30]], RUNS)  # RUN-740's end, then its start
    assert line(fact, PARIS, LATER) == (
        "regroupement en thèmes RUN-740 · hier 20:15 · 31 s · 20 thèmes créés ; 13 demandes sans thème"
    )
    assert short(fact) == "regroupement en thèmes RUN-740 : 20 thèmes créés ; 13 demandes sans thème"


def test_a_whole_analysis_is_an_analysis_and_a_stage_alone_has_its_own_noun() -> None:
    whole = RunReport(5, "analyze", T0, T0 + timedelta(seconds=90), {"stages": ["analyze"], "extracted": 4})
    reading = RunReport(6, "analyze", T0, T0, {"stages": ["read_feedback"], "extracted": 2})
    assert lines_of(
        event(2, "run.finished", run_id=6, graph="analyze"),
        event(1, "run.finished", run_id=5, graph="analyze"),
        runs={5: whole, 6: reading},
    ) == ["lecture des retours RUN-6 : 2 retours lus", "analyse RUN-5 : 4 retours lus"]


def test_an_ingestion_tells_the_feedback_it_received_and_a_reset_what_it_cleared() -> None:
    assert lines_of(*NEWEST_FIRST[6:9]) == ["ingestion RUN-538 : 2 retours reçus (e-mail 1, intake 1)"]
    assert lines_of(*NEWEST_FIRST[-3:], runs=RUNS) == [
        "réinitialisation de l'analyse RUN-500 : lecture et regroupement ; 54 demandes effacées ; "
        "36 thèmes effacés ; 1 story effacée"
    ]


def test_a_run_in_trouble_or_still_going_says_so_and_nothing_else() -> None:
    going = RunReport(3, "prioritize", T0)
    stopped = RunReport(4, "analyze", T0, T0, {"stopped": "embeddings: down", "extracted": 2})
    assert lines_of(
        event(4, "run.finished", run_id=4, graph="analyze"),
        event(3, "run.started", run_id=3, graph="prioritize"),
        event(2, "run.failed", run_id=2, graph="ingest", error="TimeoutError"),
        runs={3: going, 4: stopped},
    ) == [
        "analyse RUN-4 arrêtée avant la fin : 2 retours lus",  # never its message: it may quote anything
        "priorisation RUN-3 en cours",
        "ingestion RUN-2 en échec",
    ]


def test_a_person_is_named_only_when_several_act() -> None:
    alone = [event(2, "batch.loaded", "po", written=2), event(1, "batch.loaded", "po", written=3)]
    assert lines_of(*alone) == ["2 lots générés chargés : 5 retours déposés"]
    two = [event(2, "batch.loaded", "po", username="alice", written=2), *alone[1:]]
    assert lines_of(*two) == [
        "1 lot généré chargé : 2 retours déposés (alice)",
        "1 lot généré chargé : 3 retours déposés (local)",
    ]


def test_the_pos_actions_are_grouped_and_a_setting_tells_its_latest_value() -> None:
    assert lines_of(
        event(6, "ranking.updated", "po", refs=("REQ-2",), override=["reach"]),
        event(5, "ranking.updated", "po", refs=("REQ-1",), override=["impact"]),
        event(4, "change.applied", "po", refs=("REQ-5",), operation="rename"),
        event(3, "change.applied", "rene", refs=("TH-3",), operation="rename"),
        event(2, "settings.changed", "po", setting="model", graph="analyze", provider="mistral"),
        event(1, "settings.changed", "po", setting="model", graph="analyze", provider="local"),
    ) == [
        "classement ajusté par la PO : REQ-2, REQ-1",
        "2 changements appliqués : REQ-5, TH-3",
        "réglage : modèle de l'analyse changé",
    ]
    assert lines_of(event(1, "settings.changed", "po", setting="other")) == ["réglage changé"]


def test_many_keys_are_cut_after_four() -> None:
    refs = tuple(f"REQ-{n}" for n in range(1, 8))
    assert lines_of(event(1, "ranking.updated", "po", refs=refs)) == [
        "classement ajusté par la PO : REQ-1, REQ-2, REQ-3, REQ-4 et 3 autres"
    ]


def test_durations_read_like_a_clock() -> None:
    assert [duration(s) for s in (0.07, 31, 1428, 3900)] == ["moins d'1 s", "31 s", "24 min", "1 h 05"]


def test_times_are_words_relative_to_the_databases_clock() -> None:
    """Bench sessions 22-27: the turn's date is the demo clock (04/12) and the feed real time (07/12), so René
    said « hier à 21:45 » of tonight. Code writes the moment against the database's own clock instead."""
    now = datetime(2026, 12, 7, 21, 0, tzinfo=UTC)  # 22:00 in Paris
    assert when(datetime(2026, 12, 7, 20, 45, tzinfo=UTC), now, PARIS) == "aujourd'hui 21:45"
    assert when(datetime(2026, 12, 6, 8, 10, tzinfo=UTC), now, PARIS) == "hier 09:10"
    assert when(datetime(2026, 12, 5, 8, 10, tzinfo=UTC), now, PARIS) == "avant-hier 09:10"
    assert when(datetime(2026, 12, 4, 8, 10, tzinfo=UTC), now, PARIS) == "il y a 3 jours"
    assert when(datetime(2026, 11, 7, 8, 10, tzinfo=UTC), now, PARIS) == "il y a 30 jours"
    # the day is the PO's: 23:30 UTC on the 6th is already the 7th in Paris
    assert when(datetime(2026, 12, 6, 23, 30, tzinfo=UTC), now, PARIS) == "aujourd'hui 00:30"
    assert when(now + timedelta(minutes=5), now, PARIS) == "aujourd'hui 22:05"  # a clock a little ahead


# ── How a run ended: a prioritization, an analysis ──────────────────────────────────────────────────


def ranked(rid: int, rank: int, moscow: str, effort: float | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": f"fr-{rid}",
        "rank": rank,
        "rice": 1.0,
        "moscow": moscow,
        "proposed": "must",
    }
    return item if effort is None else {**item, "effort": effort}


def prioritization(*items: dict[str, Any], **more: Any) -> RunReport:
    """A prioritize run's row as `PrioritizeReport.stats` writes it (RUN-746's shape on the live stack)."""
    stats = {
        "saved": len(items),
        "lens": None,
        "capacity": 40.0,
        "candidates": len(items) + 2,
        "ranked": list(items),
        "excluded": {"fr-301": "bug_triage", "fr-302": "bug_triage"},
        "unscored": {},
        "failed": {},
        "explained": len(items),
        "stopped": None,
        "seconds": 465.14,
        **more,
    }
    return RunReport(746, "prioritize", T0, T0 + timedelta(seconds=465), stats)


def test_a_prioritization_says_how_it_ended_moscow_bugs_top_and_capacity() -> None:
    """« Comment s'est terminée la dernière priorisation ? » was answered right in 0 of 10 bench answers: its
    line said only « 55 demandes classées »."""
    report = prioritization(
        ranked(221, 1, "could", 8),
        ranked(244, 2, "wont", 13),
        ranked(226, 3, "wont", 13),
        ranked(12, 4, "must", 5),
        ranked(30, 5, "should", 3),
    )
    (fact,) = facts(
        [
            event(2, "ranking.updated", run_id=746, ranked=5),
            event(1, "run.finished", run_id=746, graph="prioritize"),
        ],
        {746: report},
    )
    assert short(fact) == (
        "priorisation RUN-746 : 5 demandes classées ; Must 1, Should 1, Could 1, Won't 2 ; "
        "2 bugs mis de côté pour le tri ; en tête REQ-221, REQ-244, REQ-226 ; "
        "16 points engagés sur 40 de capacité"
    )


def test_a_prioritization_of_before_the_efforts_were_kept_still_gives_its_capacity() -> None:
    report = prioritization(ranked(221, 1, "could"), ranked(244, 2, "wont"), unscored={"fr-9": "no_evidence"})
    (fact,) = facts([event(1, "run.finished", run_id=746, graph="prioritize")], {746: report})
    assert fact.results == (
        "2 demandes classées",
        "Must 0, Should 0, Could 1, Won't 1",
        "2 bugs mis de côté pour le tri",
        "en tête REQ-221, REQ-244",
        "1 demande sans score",
        "capacité de 40 points",
    )


def test_an_analysis_says_what_it_read_made_and_left_and_the_state_after_it() -> None:
    outcome = {
        "graph": "analyze",
        "version": 1,
        "themes": 25,
        "requests": {"bug": 18, "feature": 55},
        "bugs_by_severity": {"S1": 10, "S2": 2, "S3": 6},
        "read": 552,
        "unthemed": 31,
        "cost": {"model_calls": 1272, "retries": 60, "failed": 3, "seconds": 3691.55},
    }
    stats = {
        "stages": ["analyze"],
        "extracted": 552,
        "extract_failed": 3,
        "requests": list(range(73)),
        "themes": list(range(25)),
        "unsupported": 4,
        "outcome": outcome,
    }
    report = RunReport(744, "analyze", T0, T0 + timedelta(hours=1), stats)
    (fact,) = facts([event(1, "run.finished", run_id=744, graph="analyze")], {744: report})
    assert short(fact) == (
        "analyse RUN-744 : 552 retours lus ; 3 retours non lus (échec) ; 73 demandes créées ; 25 thèmes "
        "créés ; 4 demandes sans thème ; après elle : 25 thèmes, 73 demandes (55 fonctionnalités, 18 bugs), "
        "31 retours hors thème"
    )


def test_the_latest_kinds_name_their_runs_graphs_or_their_events() -> None:
    assert LATEST["priorisation"].graphs == ("prioritize",) and LATEST["analyse"].graphs == ("analyze",)
    assert LATEST["lot"].types == ("batch.loaded",) and not LATEST["lot"].graphs
    named = {t for k in LATEST.values() for t in k.types}
    assert named <= set(get_args(ActivityType)) - {
        "run.started",
        "run.finished",
        "run.failed",
        "run.interrupted",
    }


# ── The summary: runs by kind, items not events ─────────────────────────────────────────────────────


def test_the_summary_counts_runs_by_kind_and_what_the_events_carry() -> None:
    assert summary(facts(NEWEST_FIRST, RUNS), NEWEST_FIRST) == (
        "7 analyses (dont 2 regroupements en thèmes) ; 4 ingestions : 14 retours reçus (e-mail 6, intake 4, "
        "commentaire 2, in-app 2) ; 4 lots générés chargés (14 retours déposés) ; 1 réinitialisation de "
        "l'analyse ; 1 réglage modifié."
    )


def test_the_summary_counts_troubles_and_the_pos_actions() -> None:
    newest_first = [
        event(6, "story.pushed", "po", refs=("US-7", "US-9", "REQ-34")),
        event(5, "change.applied", "rene", refs=("REQ-34",), operation="rename"),
        event(4, "ranking.updated", "po", refs=("REQ-2",)),
        event(3, "run.interrupted", "system", run_id=3, graph="analyze"),
        event(2, "run.failed", run_id=2, graph="analyze", error="TimeoutError"),
        event(1, "run.finished", run_id=1, graph="analyze"),
    ]
    assert summary(facts(newest_first, {}), newest_first) == (
        "3 analyses (dont 1 interrompue, 1 en échec) ; 1 classement ajusté par la PO ; "
        "1 changement appliqué ; 2 stories envoyées dans Plane."
    )
    assert summary([], []) == "rien sur la période."


# ── get_activity's window, the digest ───────────────────────────────────────────────────────────────


def test_the_window_shows_twelve_lines_newest_first_and_counts_the_rest() -> None:
    told = window(NEWEST_FIRST, RUNS, PARIS, LATER)
    assert told.facts == 14 and len(told.lines) == WINDOW_LINES + 1
    assert (
        told.lines[0] == "regroupement en thèmes RUN-741 · hier 20:16 · moins d'1 s · 13 demandes sans thème"
    )
    assert told.lines[4] == (
        "4 lots générés chargés · hier 18:54 · "
        "14 retours déposés (e-mail 6, intake 4, commentaire 2, in-app 2)"
    )
    assert told.lines[-1] == "et 2 autres faits plus anciens"


def test_the_digest_puts_troubles_first() -> None:
    newest_first = [
        event(6, "feedback.ingested", total=4, by_channel={"email": 4}),
        event(5, "run.failed", run_id=21, graph="analyze", error="TimeoutError"),
        event(4, "feedback.ingested", total=1, by_channel={"intake": 1}),
    ]
    assert digest(newest_first, {}) == ["analyse RUN-21 en échec", "5 retours reçus (e-mail 4, intake 1)"]
    assert digest([], {}) == []


def test_past_five_lines_the_digest_sums_up_then_names_the_tool() -> None:
    lines = digest(NEWEST_FIRST, RUNS)
    assert len(lines) == DIGEST_LINES
    assert lines[0].startswith(
        "7 analyses (dont 2 regroupements en thèmes) ; 4 ingestions : 14 retours reçus"
    )
    assert lines[1] == "regroupement en thèmes RUN-741 : 13 demandes sans thème"
    assert lines[-1] == "et 11 autres faits : get_activity pour le détail"
