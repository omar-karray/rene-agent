"""René knows what happened (ADR-064, `app/assistant/memory/activity.py`): the digest each turn reads, the
mark a conversation keeps, and `get_activity`: a summary counted by code, one line per run. Offline, on the
in-memory feed (`tests/activity/support/fakes.py`) and the afternoon of `tests/activity/support/window.py`."""

import asyncio
from dataclasses import replace
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.activity.log import ActivityQuery
from app.assistant.graph.state import AssistantContext
from app.assistant.memory.activity import EMPTY, NEW_THREAD, NOTHING, UNREADABLE, catch_up, changes_in
from app.assistant.memory.budget import estimate_tokens
from app.assistant.refs import ObjectRef
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.activity import (
    CLOCK,
    LATEST_SAID,
    MAX_DAYS,
    TYPES_IGNORED,
    VISIT_DAYS,
    WINDOW_EVENTS,
    GetActivityArgs,
    get_activity,
)
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.tool import render_result
from app.domain.activity import WINDOW_LINES, RunReport
from tests.activity.support.fakes import T0, FakeActivityLog, event
from tests.activity.support.window import EVENTS, RUNS
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.world import env
from tests.support.fakes import answer_json, tool_call

PARIS = ZoneInfo("Europe/Paris")


def feed(*events: object) -> FakeActivityLog:
    return FakeActivityLog(events=list(events))  # type: ignore[arg-type]


def window_log() -> FakeActivityLog:
    """The afternoon of `tests/activity/support/window.py`: 34 events, 12 runs and their rows."""
    return FakeActivityLog(events=list(EVENTS), reports=dict(RUNS))


# ── The digest ──────────────────────────────────────────────────────────────────────────────────────


def test_without_a_feed_the_block_says_so_and_nothing_moves() -> None:
    awareness = asyncio.run(catch_up(None, 4, THREAD, new_thread=False))
    assert (awareness.block, awareness.mark, awareness.since) == (EMPTY, 4, 4)


def test_a_new_conversation_starts_at_the_newest_event_with_no_history() -> None:
    log = feed(event(1, "run.finished", run_id=3, graph="analyze"), event(2, "batch.loaded", "po", written=4))
    awareness = asyncio.run(catch_up(log, None, THREAD, new_thread=True))
    assert (awareness.block, awareness.mark, awareness.since, awareness.refs) == (NEW_THREAD, 2, None, {})


def test_a_turn_tells_what_happened_since_the_mark_then_moves_it() -> None:
    log = feed(
        event(1, "run.finished", run_id=3, graph="analyze"),  # already seen
        event(2, "feedback.ingested", total=5, by_channel={"email": 5}),
        event(3, "story.approved", "po", refs=("US-7", "REQ-34")),
        event(4, "change.applied", "rene", refs=("REQ-9",), thread_id=THREAD, operation="rename"),  # its own
    )
    awareness = asyncio.run(catch_up(log, 1, THREAD, new_thread=False))
    assert awareness.block.splitlines() == [
        "depuis le dernier message de la PO :",
        "- story US-7 validée par la PO (REQ-34)",
        "- 5 retours reçus (e-mail 5)",
    ]
    assert (awareness.mark, awareness.since) == (4, 1)  # its own event is passed too
    assert awareness.refs == {"story": [7], "request": [34]}  # what the lines name is citable
    assert log.runs_read == []  # no run named: no read

    quiet = asyncio.run(catch_up(log, 4, THREAD, new_thread=False))
    assert (quiet.block, quiet.mark) == (NOTHING, 4)


def test_the_next_turn_reads_what_the_po_did_on_the_pages_as_notes() -> None:
    """L7.3 (layer 2): « et maintenant ? » after a push from the Stories page knows the push; a card ignored
    on the Flux panel, one the PO did on a page, a story deleted then put back: each a line, five at most."""
    log = feed(
        event(1, "story.pushed", "po", refs=("US-7", "REQ-34"), plane_ref="CAD-12"),
        event(2, "proposal.decided", "po", refs=("BES-5",), status="rejected", operation="place"),
        event(3, "proposal.decided", "po", refs=("REQ-9",), status="done", operation="rename"),
        event(4, "story.deleted", "po", refs=("US-8", "REQ-35")),
        event(5, "story.restored", "po", refs=("US-8", "REQ-35")),
        event(6, "story.push_failed", "po", refs=("US-9", "REQ-36")),
    )
    awareness = asyncio.run(catch_up(log, 0, THREAD, new_thread=False))
    assert awareness.block.splitlines() == [  # five lines at most (`DIGEST_LINES`), troubles first
        "depuis le dernier message de la PO :",
        "- story US-9 non envoyée dans Plane (REQ-36)",
        "- story US-8 remise par la PO (REQ-35)",
        "- story US-8 supprimée par la PO (REQ-35)",
        "- 2 propositions décidées : REQ-9, BES-5",
        "- story US-7 envoyée dans Plane (REQ-34)",
    ]
    assert awareness.mark == 6


def test_the_digest_reads_the_runs_it_names_and_tells_what_they_made() -> None:
    log = window_log()
    awareness = asyncio.run(catch_up(log, 30, THREAD, new_thread=False))
    assert awareness.block.splitlines() == [
        "depuis le dernier message de la PO :",
        "- regroupement en thèmes RUN-741 : 13 demandes sans thème",
        "- regroupement en thèmes RUN-740 : 20 thèmes créés ; 13 demandes sans thème",
    ]
    assert log.runs_read == [[740, 741]]


def test_nothing_new_says_where_another_period_is_read() -> None:
    """Bench sessions 22-31: « (rien de nouveau depuis le dernier message) » was read as « rien depuis hier »
    and answered with no tool. The block now says it is about the last message only, and names the tool."""
    assert NOTHING.startswith("(rien de nouveau depuis le dernier message de la PO")
    assert "autre période" in NOTHING and "get_activity" in NOTHING
    assert "get_activity" in NEW_THREAD


def test_the_empty_blocks_point_at_get_activity_only_for_a_question_about_what_happened() -> None:
    """Golden after (runs 1250, 1309): « pour ce qui s'est passé avant, get_activity » on every first message
    sent both models to `get_activity` before a question on the product's OKR. The pointer is conditional."""
    assert "get_activity seulement si la PO demande" in NEW_THREAD
    assert "si elle demande une autre période" in NOTHING


def test_a_feed_that_cannot_be_read_never_fails_the_turn_and_keeps_the_mark() -> None:
    log = FakeActivityLog(down=True)
    awareness = asyncio.run(catch_up(log, 9, THREAD, new_thread=False))
    assert (awareness.block, awareness.mark) == (UNREADABLE, 9)


def test_a_runs_key_is_said_and_citable() -> None:
    """A run's key is citable since ADR-072 (lane E2a): the check refused « RUN-746 », the turn fell back."""
    log = feed(event(1, "run.failed", run_id=281, graph="analyze", error="TimeoutError"))
    awareness = asyncio.run(catch_up(log, 0, THREAD, new_thread=False))
    assert "analyse RUN-281 en échec" in awareness.block and awareness.refs == {"run": [281]}


# ── get_activity ────────────────────────────────────────────────────────────────────────────────────


def ask(args: dict[str, object], tool_env: ToolEnv) -> ToolResult:
    return asyncio.run(get_activity(GetActivityArgs.model_validate(args), tool_env))


def test_the_tool_sums_the_window_up_then_shows_one_line_per_run() -> None:
    log = window_log()
    result = ask({"since": 1}, env(activity=log, activity_zone=PARIS))
    assert set(result.data) == {"periode", "resume", "faits", "horloge"}  # no per-type counts, no person
    assert result.data["periode"] == "les dernières 24 heures"
    assert result.data["resume"].startswith("7 analyses (dont 2 regroupements en thèmes) ; 4 ingestions")
    assert result.data["faits"][1] == (
        "regroupement en thèmes RUN-740 · hier 20:15 · 31 s · 20 thèmes créés ; 13 demandes sans thème"
    )
    assert result.data["horloge"] == CLOCK
    assert len(result.data["faits"]) == WINDOW_LINES + 1 and result.count == 14
    assert log.runs_read == [[500, 501, 510, 511, 528, 529, 532, 533, 538, 539, 740, 741]]  # one read
    # what the model reads: 342 tokens here, where a row per event took 716 for 15 of the 34 (lane E); the
    # clock's note adds a few (lane E2b)
    assert estimate_tokens(render_result("get_activity", result.data)) <= 375


def test_since_the_last_message_reads_after_the_mark_the_turn_started_from() -> None:
    log = feed(
        event(1, "run.finished", run_id=3, graph="analyze"),
        event(2, "ranking.updated", "po", refs=("REQ-12",), username="alice", override=["reach"]),
        event(3, "run.finished", run_id=4, graph="prioritize"),
    )
    result = ask({}, env(activity=log, activity_zone=PARIS, activity_from=1))
    assert log.windows[-1].after_id == 1
    assert result.data == {
        "periode": "depuis le dernier message de la PO",
        "resume": "1 priorisation ; 1 classement ajusté par la PO.",
        "faits": [
            "priorisation RUN-4 · hier 10:03 · terminée · local",  # 09:03 UTC, in the PO's time zone
            "classement ajusté par la PO · hier 10:02 · REQ-12 · alice",  # two people: each line names one
        ],
        "horloge": CLOCK,
    }
    assert result.refs == {"run": [4], "request": [12]} and result.count == 2  # a run is citable (ADR-072)


def test_since_the_last_visit_or_a_week_when_there_was_none() -> None:
    log = feed(event(1, "batch.loaded", "po", written=2))
    first = ask({"since": "last_message"}, env(activity=log))  # a new conversation: as the last visit
    assert (
        log.windows[-1].since_days == VISIT_DAYS and "pas de conversation antérieure" in first.data["periode"]
    )
    log.visit = T0
    ask({"since": "last_visit"}, env(activity=log, activity_from=1))
    assert log.windows[-1].since == T0


def test_a_period_is_told_whole_whatever_types_the_model_picks() -> None:
    """Bench sessions 26-27: models filtered `types` themselves and dropped the analysis from « les
    nouveautés de la semaine ». A period is now every kind, grouped by code; `types` only picks the latest."""
    log = feed(event(1, "run.failed", run_id=3, graph="ingest"), event(2, "batch.loaded", "po", written=2))
    result = ask({"since": 3, "types": ["ingestion"]}, env(activity=log))
    assert log.windows[-1] == ActivityQuery(since_days=3, limit=WINDOW_EVENTS)  # no type filter
    assert result.data["faits"] == [
        "1 lot généré chargé · hier 09:02 · 2 retours déposés",
        ("ingestion RUN-3 · hier 09:01 · en échec"),
    ]
    assert result.data["periode"] == "les 3 derniers jours" and result.data["note"] == TYPES_IGNORED
    assert "note" not in ask({"since": 3}, env(activity=log)).data
    for days in (0, MAX_DAYS + 1):
        with pytest.raises(ToolError):
            ask({"since": days}, env(activity=log))


def prioritization_feed() -> FakeActivityLog:
    """An analysis, then a prioritization (RUN-746, its live stats' shape) and a story drafted after it."""
    ranked = [
        {"id": "fr-221", "rank": 1, "rice": 7.2, "moscow": "could", "proposed": "must"},
        {"id": "fr-244", "rank": 2, "rice": 5.0, "moscow": "wont", "proposed": "must"},
        {"id": "fr-226", "rank": 3, "rice": 4.8, "moscow": "wont", "proposed": "must"},
    ]
    stats = {
        "saved": 3,
        "capacity": 40.0,
        "candidates": 5,
        "ranked": ranked,
        "excluded": {"fr-9": "bug_triage"},
    }
    return FakeActivityLog(
        events=[
            event(1, "run.started", run_id=744, graph="analyze"),
            event(2, "run.finished", run_id=744, graph="analyze"),
            event(3, "run.started", run_id=746, graph="prioritize"),
            event(4, "ranking.updated", run_id=746, ranked=3),
            event(5, "run.finished", run_id=746, graph="prioritize"),
            event(6, "run.started", run_id=883, graph="stories"),
            event(7, "run.finished", run_id=883, graph="stories"),
        ],
        reports={
            744: RunReport(
                744, "analyze", T0, T0 + timedelta(minutes=1), {"stages": ["analyze"], "extracted": 4}
            ),
            746: RunReport(746, "prioritize", T0 + timedelta(minutes=3), T0 + timedelta(minutes=11), stats),
            883: RunReport(883, "stories", T0, T0, {"story_id": 10, "waiting": True}),
        },
        now=T0 + timedelta(hours=10),  # the same day, in the evening
    )


def test_the_latest_prioritization_whatever_its_date_tells_how_it_ended() -> None:
    """« Comment s'est terminée la dernière priorisation ? » (0 of 10 bench answers right): models asked
    `since: last_visit` and found nothing. `since="latest"` finds the newest of a kind, whatever its date."""
    log = prioritization_feed()
    result = ask({"since": "latest", "types": ["priorisation"]}, env(activity=log, activity_zone=PARIS))
    assert result.data == {
        "periode": LATEST_SAID,
        "faits": [
            "priorisation RUN-746 · aujourd'hui 10:03 · 8 min · 3 demandes classées ; Must 0, Should 0, "
            "Could 1, Won't 2 ; 1 bug mis de côté pour le tri ; en tête REQ-221, REQ-244, REQ-226 ; "
            "capacité de 40 points"
        ],
        "horloge": CLOCK,
    }
    # the run's key is citable too (ADR-072)
    assert result.refs == {"run": [746], "request": [221, 244, 226]} and result.count == 1
    newest, whole = log.windows[-2:]
    assert (newest.run_graphs, newest.types, newest.limit) == (("prioritize",), (), 1)
    assert whole.run_ids == (746,)  # its run is told whole: start, ranking, end


def test_the_latest_with_no_types_gives_the_pipelines_last_runs_and_says_what_never_ran() -> None:
    result = ask({"since": "latest"}, env(activity=prioritization_feed(), activity_zone=PARIS))
    assert result.data["faits"] == [
        "analyse RUN-744 · aujourd'hui 10:00 · 1 min · 4 retours lus · toutes les étapes",
        result.data["faits"][1],
        "aucune ingestion dans le fil",
    ]
    assert result.data["faits"][1].startswith("priorisation RUN-746") and result.count == 2


def test_the_latest_analysis_is_the_newest_whole_pipeline_and_says_a_stage_ran_alone_since() -> None:
    """« La dernière analyse » (lane E3a): a stage run alone (« regroupement en thèmes ») is an analyze run
    too, and it stood for the last analysis. The newest run of the whole pipeline is told, and the line says
    so and names the stage runs after it."""
    log = prioritization_feed()
    log.events += [
        event(8, "run.started", run_id=900, graph="analyze"),
        event(9, "run.finished", run_id=900, graph="analyze"),
    ]
    log.reports[900] = RunReport(
        900,
        "analyze",
        T0 + timedelta(hours=2),
        T0 + timedelta(hours=2, minutes=1),
        {"stages": ["group_themes"]},
    )
    result = ask({"since": "latest", "types": ["analyse"]}, env(activity=log, activity_zone=PARIS))
    assert result.data["faits"] == [
        "analyse RUN-744 · aujourd'hui 10:00 · 1 min · 4 retours lus · toutes les étapes ; depuis, une étape "
        "seule : regroupement en thèmes RUN-900"
    ]
    assert result.refs == {"run": [744, 900]}


def test_with_only_stage_runs_the_latest_analysis_is_the_newest_of_them() -> None:
    log = feed(
        event(1, "run.started", run_id=900, graph="analyze"),
        event(2, "run.finished", run_id=900, graph="analyze"),
    )
    log.reports[900] = RunReport(900, "analyze", T0, T0 + timedelta(minutes=1), {"stages": ["group_themes"]})
    result = ask({"since": "latest", "types": ["analyse"]}, env(activity=log, activity_zone=PARIS))
    [said] = result.data["faits"]
    assert said.startswith("regroupement en thèmes RUN-900") and "toutes les étapes" not in said


def test_the_latest_of_an_event_kind_is_its_own_line() -> None:
    log = feed(event(1, "batch.loaded", "po", written=2), event(2, "batch.loaded", "po", written=5))
    result = ask({"since": "latest", "types": ["lot"]}, env(activity=log, activity_zone=PARIS))
    assert result.data["faits"] == ["1 lot généré chargé · hier 10:02 · 5 retours déposés"]


def test_past_the_events_it_reads_the_tool_says_how_many_the_window_holds() -> None:
    log = feed(*(event(n, "batch.loaded", "po", at=T0, written=1) for n in range(1, WINDOW_EVENTS + 6)))
    result = ask({"since": 1}, env(activity=log))
    n = WINDOW_EVENTS
    assert result.data["faits"] == [f"{n} lots générés chargés · hier 09:00 · {n} retours déposés"]
    assert result.data["note"] == f"résumé et faits couvrent les {n} événements les plus récents sur {n + 5}"


def test_without_a_feed_the_tool_says_to_answer_without_it() -> None:
    with pytest.raises(ToolError):
        ask({}, env())


# ── In the graph: the block reaches the model, the mark moves across turns ──────────────────────────


class AwareChat(Chat):
    def __init__(self, log: FakeActivityLog, *script: object) -> None:
        super().__init__(*script)
        self.log = log

    def context(self) -> AssistantContext:
        base = super().context()
        return replace(base, tools=replace(base.tools, activity=self.log, activity_zone=PARIS))


def test_the_second_turn_reads_what_happened_since_the_first() -> None:
    log = feed(event(1, "run.finished", run_id=3, graph="analyze"))
    chat = AwareChat(
        log,
        tool_call("get_activity"),
        STOP,
        answer_json("Rien de nouveau pour le moment."),
        tool_call("get_activity"),
        STOP,
        answer_json("5 retours reçus depuis ton dernier message."),
    )
    chat.ask("Bonjour")
    assert chat.block_seen(0, "activite") == NEW_THREAD
    log.events.append(
        event(2, "feedback.ingested", at=T0 + timedelta(hours=2), total=5, by_channel={"email": 5})
    )

    chat.ask("Qu'est-ce qui s'est passé depuis tout à l'heure ?")
    assert "5 retours reçus (e-mail 5)" in chat.block_seen(3, "activite")
    assert "5 retours reçus (e-mail 5)" in chat.block_seen(5, "activite")  # the answer reads it too
    assert log.windows[-1].after_id == 1  # « since my last message »: the mark the turn started from
    (_, second) = chat.answers()
    assert second["fallback"] is False and second["text"].startswith("5 retours")


def test_et_maintenant_after_a_push_from_the_stories_page_knows_the_push() -> None:
    """L7.3 (rev 2 layer 3): the PO sent a story to Plane from the Stories page, the chat open. On their next
    message René's two calls read the push as code's note beside it (`<activite>`), never as words of his,
    and the answer may cite the story."""
    log = feed(event(1, "run.finished", run_id=3, graph="analyze"))
    pushed = "story US-7 envoyée dans Plane (REQ-34)"
    chat = AwareChat(
        log,
        STOP,
        STOP,
        answer_json("Bonjour !"),
        STOP,
        STOP,
        answer_json("[US-7](US-7) est partie dans Plane : la story suivante attend sa rédaction."),
    )
    chat.ask("Bonjour")
    log.events.append(event(2, "story.pushed", "po", refs=("US-7", "REQ-34"), plane_ref="CAD-12"))

    chat.ask("et maintenant ?")

    assert pushed in chat.block_seen(3, "activite") and pushed in chat.block_seen(5, "activite")
    seen = chat.model.seen[3]
    assert any(pushed in str(m.content) for m in seen if isinstance(m, HumanMessage))
    assert not any(pushed in str(m.content) for m in seen if isinstance(m, AIMessage))
    (_, said) = chat.answers()
    assert said["fallback"] is False and {"type": "story", "id": 7} in said["refs"]


def test_the_answer_may_write_the_figures_code_counted() -> None:
    chat = AwareChat(
        window_log(),
        tool_call("get_activity", since=1),
        STOP,
        answer_json(
            "Depuis hier : 7 analyses, dont 2 regroupements en thèmes ; 4 ingestions ont reçu 14 retours "
            "(6 par e-mail). RUN-740 a créé 20 thèmes en 31 s ; 13 demandes restent sans thème."
        ),
    )
    chat.ask("Qu'est-ce qui s'est passé depuis hier ?")
    (said,) = chat.answers()
    assert said["fallback"] is False and said["text"].startswith("Depuis hier : 7 analyses")


def test_what_changed_since_counts_this_conversations_own_changes_and_the_undone_entries() -> None:
    """René logic 1: the focus cards to read again (`prepare.changed_in_focus`) come from every change, this
    conversation's own included; an undo names the entry it undid."""
    events = [
        event(1, "change.applied", "rene", thread_id=THREAD, refs=("TH-1",), operation="rename"),
        event(2, "change.undone", "po", refs=("REQ-34", "TH-2"), undoes_id=7),
        event(3, "story.pushed", "po", refs=("US-7", "REQ-12")),  # not a change of the analysis
        event(4, "change.applied", "po", refs=("FB-12", "wiki:3")),  # a feedback is keyed; a section is not
    ]
    touched, undone = changes_in(events)
    assert touched == {
        ObjectRef("theme", 1),
        ObjectRef("request", 34),
        ObjectRef("theme", 2),
        ObjectRef("feedback", 12),
    }
    assert undone == {7}
