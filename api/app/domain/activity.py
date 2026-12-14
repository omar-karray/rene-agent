"""What happened, in René's words (René v2 P4, ADR-064 as amended by lane E): the events of `activity_event`
and the runs they name, as French lines written by code.

Pure: no I/O, no model, no clock. Code counts and words (rule 1); the model only repeats. No line holds
customer text: an event's `data` and a run's stats carry counts, keys and code identifiers (a graph's name,
a setting, a reset's scope), never a title or a quote, so nothing here needs defusing (rule 11).

Three rules make the feed read like a PO's log, not a database's:
- **One line per run**, not one per event: a run's start, its end and what it recorded (the feedback an
  ingestion received, the ranking a prioritization wrote, what a reset cleared) are one `Fact`, with what the
  run made from its report (`RunReport`, the `run` row): « analyse RUN-740 · 07/12 20:15 · 31 s · 20 thèmes
  créés, 13 demandes sans thème ». A stage run alone has its own noun (« regroupement en thèmes »); a run
  failed, interrupted, stopped early or still going says so first.
- **Items, not events**: totals count what events carry (14 feedback received, told by 4 events), events
  only where they carry nothing (a setting changed). Runs are counted by kind of run.
- **A person only when it tells something**: named only when the window holds more than one.
- **When, in words, against the database's clock** (`when`): « aujourd'hui 21:45 », « hier 09:10 », « il y a
  3 jours ». The feed is real time while a turn's date is the demo clock (`DEMO_NOW`): a date written as
  « 07/12 » sat in René's future and he said « hier » of tonight (bench, 2026-12-07). The words are relative
  to the database's own `now()`, so they are true whatever the demo clock says.
- **How a run ended** (`run_results`): a prioritization gives its MoSCoW split, the bugs set aside for
  triage, its top requests by key and the capacity it committed; an analysis what it read, made and left,
  then the state after it (its stats' `outcome`, `domain/run_outcome.py`).

- `NewEvent`: an event to write, as the place that records a fact builds it (`app/activity/log.stage`).
- `Event`: an event as read back. `RunReport`: a run the feed names, as its `run` row says.
- `facts(events, runs)`: the window as facts, newest first; `line` (with time and duration, `get_activity`)
  and `short` (the digest) word one.
- `summary(found, events)`: the window in one sentence, every figure computed here (`get_activity`'s
  `resume`).
- `window(events, runs, zone, now)`: `get_activity`'s summary and at most `WINDOW_LINES` lines.
- `LATEST`: the kinds of fact `get_activity(since="latest")` finds the newest of, whatever its date.
- `digest(events, runs)`: what a conversation has not seen yet, in at most `DIGEST_LINES` lines, troubles
  first; past the limit, the summary first and a last line that counts the rest and names `get_activity`.
"""

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.domain.keys import format_key, prefix
from app.domain.vocabulary import CHANNELS, ActivityActor, ActivityType, Channel

DIGEST_LINES = 5
WINDOW_LINES = 12  # the lines `get_activity` shows; its summary covers the whole window
KEYS_SHOWN = 4  # keys listed in one line (« renommages appliqués : REQ-34, TH-3 et 2 autres »)
RUN_ENDS: tuple[ActivityType, ...] = ("run.finished", "run.failed", "run.interrupted")
RUN_EVENTS: tuple[ActivityType, ...] = ("run.started", *RUN_ENDS)
# Chat turns and the guided analysis's steps (one run per click of the PO, P7) write no run event: they would
# flood the feed (ADR-064); what the PO decides there is in the feed already, as `change.applied`. A bug's
# sheet too (one run per decision, rev 2 layer 4b): its `story.*` events of kind `bug` tell it.
QUIET_GRAPHS = frozenset({"assistant", "guided_analysis", "bug_sheet"})
NOTICE_GRAPHS = ("ingest", "analyze", "prioritize")  # the run ends the open chat is told about at once
TOP_SHOWN = 3  # a prioritization's first requests, by key


@dataclass(frozen=True)
class NewEvent:
    """An event to write. `username` None: the acting user; `run_id` None: the task's current run, if any
    (`app/activity/scope.py`); both are read when the event is staged."""

    type: ActivityType
    actor: ActivityActor
    refs: tuple[str, ...] = ()
    data: Mapping[str, Any] = field(default_factory=dict)
    run_id: int | None = None
    thread_id: str | None = None
    username: str | None = None


class Event(BaseModel):
    """An event as read back, newest first wherever a list of them is returned."""

    model_config = ConfigDict(frozen=True)

    id: int
    at: datetime
    type: ActivityType
    actor: ActivityActor
    username: str
    run_id: int | None = None
    thread_id: str | None = None
    refs: tuple[str, ...] = ()
    data: dict[str, Any] = {}


@dataclass(frozen=True)
class RunReport:
    """A run the feed names, as its `run` row says (`ActivityLog.runs`): its graph, its times (the database's
    clock), its stats without their step list. What a run's line tells beyond its events: the stage run
    alone, how long it took, what it made."""

    id: int
    graph: str
    started_at: datetime
    finished_at: datetime | None = None
    stats: Mapping[str, Any] = field(default_factory=dict)


def run_key(run_id: int) -> str:
    return format_key("run", run_id)


# ── Words ───────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Noun:
    text: str
    feminine: bool

    def counted(self, n: int) -> str:
        """« 1 analyse », « 2 regroupements en thèmes »: the first word takes the plural."""
        if n <= 1:
            return f"{n} {self.text}"
        head, _, rest = self.text.partition(" ")
        return f"{n} {head}s" + (f" {rest}" if rest else "")


GRAPH_NOUNS: dict[str, Noun] = {  # in the order the summary counts them
    "analyze": Noun("analyse", True),
    "ingest": Noun("ingestion", True),
    "prioritize": Noun("priorisation", True),
    "stories": Noun("rédaction de story", True),
    "reset": Noun("réinitialisation de l'analyse", True),
    "knowledge": Noun("indexation du wiki et de la documentation", True),
    "embeddings": Noun("recalcul des vecteurs", False),
    "seed": Noun("chargement du jeu de données", False),
}
# An analysis stage run alone (`python -m app.analysis.graphs.<stage>`): the Analyse page's step names.
STAGE_NOUNS: dict[str, Noun] = {
    "read_feedback": Noun("lecture des retours", True),
    "ground_needs": Noun("vérification dans la documentation", True),
    "plan_requests": Noun("rédaction des demandes", True),
    "group_themes": Noun("regroupement en thèmes", False),
}
RunState = Literal["finished", "stopped", "failed", "interrupted", "running", "started"]
END_STATES: dict[ActivityType, RunState] = {
    "run.finished": "finished",
    "run.failed": "failed",
    "run.interrupted": "interrupted",
}
STATE_WORDS: dict[RunState, tuple[str, str]] = {  # masculine, feminine
    "finished": ("terminé", "terminée"),
    "stopped": ("arrêté avant la fin", "arrêtée avant la fin"),
    "failed": ("en échec", "en échec"),
    "interrupted": ("interrompu", "interrompue"),
    "running": ("en cours", "en cours"),
    "started": ("lancé", "lancée"),
}
TROUBLES: tuple[RunState, ...] = ("failed", "interrupted", "stopped")  # told first, counted in the summary
NO_RESULTS: frozenset[RunState] = frozenset({"failed", "interrupted", "running", "started"})
CHANNEL_LABELS: dict[Channel, str] = {
    "email": "e-mail",
    "intake": "intake",
    "comment": "commentaire",
    "inapp": "in-app",
}
OPERATION_LABELS = {"rename": "renommage", "reprioritize": "changement de priorité"}
SCOPE_LABELS = {"grouping": "regroupement", "reading": "lecture et regroupement"}
SETTING_GRAPHS = {  # whose model changed (`PUT /console/models/{graph}`)
    "analyze": "de l'analyse",
    "prioritize": "de la priorisation",
    "stories": "des stories",
    "assistant": "du chat",
}
Counted = tuple[tuple[str, str, str], ...]  # (key, one, many): « 1 thème créé », « 20 thèmes créés »
# What a run made, the few counts a PO cares about, by graph or stage run alone: a list in the stats counts
# its items (`themes`: the ids of the themes created). A zero is not said.
RESULTS: dict[str, Counted] = {
    "analyze": (
        ("extracted", "retour lu", "retours lus"),
        ("extract_failed", "retour non lu (échec)", "retours non lus (échec)"),
        ("requests", "demande créée", "demandes créées"),
        ("themes", "thème créé", "thèmes créés"),
        ("unsupported", "demande sans thème", "demandes sans thème"),
    ),
    "read_feedback": (
        ("extracted", "retour lu", "retours lus"),
        ("extract_failed", "retour non lu (échec)", "retours non lus (échec)"),
    ),
    "ground_needs": (("grounded", "besoin vérifié", "besoins vérifiés"),),
    "plan_requests": (("requests", "demande créée", "demandes créées"),),
    "group_themes": (
        ("themes", "thème créé", "thèmes créés"),
        ("unsupported", "demande sans thème", "demandes sans thème"),
    ),
    "knowledge": (
        ("added", "section ajoutée", "sections ajoutées"),
        ("updated", "section mise à jour", "sections mises à jour"),
        ("removed", "section retirée", "sections retirées"),
    ),
    "embeddings": (
        ("feedback", "retour revectorisé", "retours revectorisés"),
        ("themes", "thème revectorisé", "thèmes revectorisés"),
        ("sections", "section revectorisée", "sections revectorisées"),
    ),
    "seed": (("created", "élément créé", "éléments créés"),),
}
CLEARED: Counted = (  # what a reset cleared, the PO's objects only
    ("requests", "demande effacée", "demandes effacées"),
    ("themes", "thème effacé", "thèmes effacés"),
    ("stories", "story effacée", "stories effacées"),
)
# A backlog diff's counts (`backlog.snapshot.backlog_diff`): « 2 éléments ajoutés, 1 a changé d'état ».
BACKLOG_COUNTS: Counted = (
    ("added", "élément ajouté", "éléments ajoutés"),
    ("removed", "élément retiré", "éléments retirés"),
    ("moved", "élément a changé d'état", "éléments ont changé d'état"),
)
STORY_ACTIONS = {"approve": "validée", "reject": "rejetée", "regenerate": "réécrite"}
MOSCOW_WORDS = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}  # in this order
COMMITTED = ("must", "should", "could")  # the categories that take capacity (`scoring.COMMITTED`)
REQUEST_KINDS = (("feature", "fonctionnalité", "fonctionnalités"), ("bug", "bug", "bugs"))
# A v1 prioritize candidate's id (« fr-<request id> », past runs' stats): a ranked item reads as its key.
CANDIDATE = re.compile(r"fr-(\d+)")
# The events a run's own line tells, by the run's graph: the run said it, not a line of its own.
FOLDED: dict[ActivityType, str] = {
    "feedback.ingested": "ingest",
    "ranking.updated": "prioritize",
    "analysis.reset": "reset",
}


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n <= 1 else many}"


def agreed(word: str, n: int) -> str:
    """A state word for `n` runs: « 2 interrompues »; « en échec », « en cours » do not change."""
    return word if n <= 1 or word.startswith("en ") else f"{word}s"


def graph_noun(graph: str) -> Noun:
    """A graph as the PO reads it; a graph with no French name keeps its code name (never customer text)."""
    return GRAPH_NOUNS.get(graph, Noun(f"traitement {graph}", False))


def run_stage(graph: str, stats: Mapping[str, Any]) -> str | None:
    """The analysis stage a run ran alone (its report's `stages`, `analysis/graphs/runner.py`); None: a whole
    pipeline, or another graph."""
    stages = stats.get("stages")
    if graph != "analyze" or not isinstance(stages, list) or len(stages) != 1:
        return None
    return stages[0] if stages[0] in STAGE_NOUNS else None


def when(at: datetime, now: datetime, zone: tzinfo) -> str:
    """A moment in words against `now` (the database's clock), on the PO's calendar (`zone`): « aujourd'hui
    21:45 », « hier 09:10 », « avant-hier 09:10 », « il y a 3 jours ». A moment a little ahead of `now` (two
    clocks) is today."""
    local = at.astimezone(zone)
    days = (now.astimezone(zone).date() - local.date()).days
    clock = local.strftime("%H:%M")
    if days <= 0:
        return f"aujourd'hui {clock}"
    if days == 1:
        return f"hier {clock}"
    if days == 2:
        return f"avant-hier {clock}"
    return f"il y a {days} jours"


def points(x: float) -> str:
    """Story points as a PO writes them: 40.0 → « 40 », 2.5 → « 2,5 »."""
    return f"{x:g}".replace(".", ",")


def duration(seconds: float) -> str:
    """« moins d'1 s » (no `<`: the chat defuses it), « 31 s », « 24 min », « 1 h 05 »."""
    if seconds < 0.5:
        return "moins d'1 s"
    if seconds < 59.5:
        return f"{round(seconds)} s"
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d}"


def _count(data: Mapping[str, Any], key: str) -> int:
    """A count in an event's data or a run's stats: an int, or the size of a list or a mapping of ids."""
    value = data.get(key, 0)
    if isinstance(value, list | dict):
        return len(value)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _counted(data: Mapping[str, Any], counted: Counted) -> list[str]:
    return [plural(n, one, many) for key, one, many in counted if (n := _count(data, key))]


def _channels(events: Iterable[Event]) -> Counter[str]:
    summed: Counter[str] = Counter()
    for e in events:
        by_channel = e.data.get("by_channel", {})
        if isinstance(by_channel, Mapping):
            summed.update({c: n for c, n in by_channel.items() if isinstance(n, int) and n})
    return summed


def _by_channel(counts: Mapping[str, int]) -> str:
    parts = [f"{CHANNEL_LABELS[c]} {counts[c]}" for c in CHANNELS if counts.get(c)]
    return f" ({', '.join(parts)})" if parts else ""


def _received(events: Sequence[Event]) -> str:
    """The feedback some `feedback.ingested` events received: « 14 retours reçus (e-mail 6, intake 4) »."""
    total = sum(_count(e.data, "total") for e in events)
    return plural(total, "retour reçu", "retours reçus") + _by_channel(_channels(events))


def _keys(refs: Sequence[str]) -> str:
    shown = ", ".join(refs[:KEYS_SHOWN])
    rest = len(refs) - KEYS_SHOWN
    return f"{shown} et {plural(rest, 'autre', 'autres')}" if rest > 0 else shown


def _refs(events: Iterable[Event]) -> list[str]:
    return list(dict.fromkeys(r for e in events for r in e.refs))


def _stories(events: Iterable[Event]) -> list[str]:
    return [r for r in _refs(events) if r.startswith(f"{prefix('story')}-")]


# ── Facts: one per run, one per kind of event ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class Fact:
    """One line of the window. A run: `head` is its noun and key, `state` how it ended when that is news,
    `results` what it made. A kind of event: `head` says it, `results` its keys or counts."""

    newest: int  # the newest event's id: facts are ordered by it
    at: datetime  # a run: when it started; events: the newest one's time
    head: str
    results: tuple[str, ...] = ()
    state: str | None = None
    seconds: float | None = None  # a run's duration, when it ended
    person: str | None = None  # who, when the window names more than one person
    kind: str | None = None  # events: their group's kind (`ranking.po`, a type); a run: None
    graph: str | None = None  # a run's graph, its stage run alone and its state: what the summary counts
    stage: str | None = None
    run_state: RunState | None = None

    @property
    def trouble(self) -> bool:
        return self.run_state in TROUBLES


def _state_of(end: Event | None, report: RunReport | None) -> RunState:
    """How a run stands: its end event says it; else its row (no end yet: still going; an error: failed, or
    interrupted as `db/runs.INTERRUPTED` says); else it was only seen starting. A finished run whose graph
    stopped early (`stopped`) says so."""
    stats = report.stats if report else {}
    error = str(stats.get("error") or "")
    if end is not None:
        state = END_STATES[end.type]
    elif report is None:
        return "started"
    elif report.finished_at is None:
        return "running"
    else:
        state = ("interrupted" if error.startswith("interrupted") else "failed") if error else "finished"
    return "stopped" if state == "finished" and stats.get("stopped") else state


def _seconds(report: RunReport | None, start: Event | None, end: Event | None) -> float | None:
    if report is not None and report.finished_at is not None:
        return (report.finished_at - report.started_at).total_seconds()
    if start is not None and end is not None:
        return (end.at - start.at).total_seconds()
    return None


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def plan_results(stats: Mapping[str, Any]) -> list[str]:
    """How a v2 prioritization ended, from its stats (`prioritization.views.RunSummary`): the features placed
    in the plan and their MoSCoW split under the horizon, the bug lane, the first requests by key, the
    requests left unscored, the capacity committed, and what the run judged against what it reused (review
    §5.4). The same lines as v1's where v1 said the same thing."""
    categories = stats["categories"]
    split = {m: _count(categories, m) for m in MOSCOW_WORDS}
    n = sum(split.values())
    out = [plural(n, "demande classée", "demandes classées")] if n else []
    if n:
        out.append(", ".join(f"{word} {split[m]}" for m, word in MOSCOW_WORDS.items()))
    by_severity = stats.get("bugs")
    bugs = sum(_count(by_severity, s) for s in by_severity) if isinstance(by_severity, Mapping) else 0
    if bugs:
        out.append(plural(bugs, "bug trié par gravité", "bugs triés par gravité"))
    top = stats.get("top")
    keys = [format_key("request", r) for r in top if isinstance(r, int)] if isinstance(top, list) else []
    if keys:
        out.append(f"en tête {', '.join(keys)}")
    if unscored := _count(stats, "unscored"):
        out.append(plural(unscored, "demande sans score", "demandes sans score"))
    capacity, committed = _number(stats.get("capacity")), _number(stats.get("committed"))
    if capacity is not None and committed is not None:
        out.append(f"{points(committed)} points engagés sur {points(capacity)} de capacité")
    judged, reused = _count(stats, "judged"), _count(stats, "reused")
    if judged or reused:
        out.append(
            f"{plural(judged, 'demande évaluée', 'demandes évaluées')}, "
            f"{plural(reused, 'évaluation reprise', 'évaluations reprises')}"
        )
    return out


def ranking_results(stats: Mapping[str, Any], told: Sequence[Event]) -> list[str]:
    """How a prioritization ended, from its stats (`PrioritizeReport.stats`): requests ranked, the MoSCoW
    split, the bugs set aside for triage, the first requests by key, requests left unscored, and the capacity:
    the points committed (Must + Should + Could) out of it when the run kept each item's effort, else the
    capacity alone. Every figure is counted here. A v2 run (its stats carry `categories`) reads
    `plan_results`."""
    if isinstance(stats.get("categories"), Mapping):
        return plan_results(stats)
    rankings = [e for e in told if e.type == "ranking.updated"]
    items = (
        [r for r in stats.get("ranked", ()) if isinstance(r, Mapping)]
        if isinstance(stats.get("ranked"), list)
        else []
    )
    n = _count(rankings[0].data, "ranked") if rankings else _count(stats, "ranked")
    out = [plural(n, "demande classée", "demandes classées")] if n else []
    if items:
        split = Counter(str(r.get("moscow")) for r in items)
        out.append(", ".join(f"{word} {split[m]}" for m, word in MOSCOW_WORDS.items()))
    excluded = stats.get("excluded")
    bugs = sum(1 for why in excluded.values() if why == "bug_triage") if isinstance(excluded, Mapping) else 0
    if bugs:
        out.append(plural(bugs, "bug mis de côté pour le tri", "bugs mis de côté pour le tri"))
    first = sorted(items, key=lambda r: _number(r.get("rank")) or float("inf"))[:TOP_SHOWN]
    keys = [
        format_key("request", int(m.group(1))) for r in first if (m := CANDIDATE.fullmatch(str(r.get("id"))))
    ]
    if keys:
        out.append(f"en tête {', '.join(keys)}")
    if unscored := _count(stats, "unscored"):
        out.append(plural(unscored, "demande sans score", "demandes sans score"))
    capacity = _number(stats.get("capacity"))
    efforts = [_number(r.get("effort")) for r in items if r.get("moscow") in COMMITTED]
    if capacity is not None and items and all(x is not None for x in efforts):
        committed = sum(x for x in efforts if x is not None)
        out.append(f"{points(committed)} points engagés sur {points(capacity)} de capacité")
    elif capacity is not None:
        out.append(f"capacité de {points(capacity)} points")
    return out


def analysis_after(stats: Mapping[str, Any]) -> list[str]:
    """The state after a whole analysis, from its stats' `outcome` (`run_outcome.AnalysisOutcome`): themes,
    requests by kind, feedback with an open need in no theme. None kept: nothing."""
    outcome = stats.get("outcome")
    if not isinstance(outcome, Mapping) or outcome.get("graph") != "analyze":
        return []
    kinds = outcome.get("requests")
    by_kind = kinds if isinstance(kinds, Mapping) else {}
    total = sum(n for n in by_kind.values() if isinstance(n, int))
    split = [plural(n, one, many) for key, one, many in REQUEST_KINDS if (n := _count(by_kind, key))]
    requests = plural(total, "demande", "demandes") + (f" ({', '.join(split)})" if split else "")
    themes = plural(_count(outcome, "themes"), "thème", "thèmes")
    unthemed = plural(_count(outcome, "unthemed"), "retour hors thème", "retours hors thème")
    return [f"après elle : {themes}, {requests}, {unthemed}"]


def run_results(graph: str, stage: str | None, stats: Mapping[str, Any], told: Sequence[Event]) -> list[str]:
    """What a run made, from its stats and the events its line tells (`FOLDED`), in the PO's words."""
    if graph == "ingest":
        if received := [e for e in told if e.type == "feedback.ingested"]:
            return [_received(received)]
        total = stats.get("total")
        new = _count(total, "new") if isinstance(total, Mapping) else None
        return (
            []
            if new is None
            else [plural(new, "retour reçu", "retours reçus") if new else "aucun nouveau retour"]
        )
    if graph == "prioritize":
        return ranking_results(stats, told)
    if graph == "reset":
        cleared = next((e.data for e in told if e.type == "analysis.reset"), stats)
        scope = SCOPE_LABELS.get(str(cleared.get("scope", "")))
        counts = cleared.get("cleared")
        return [
            *([scope] if scope else []),
            *(_counted(counts, CLEARED) if isinstance(counts, Mapping) else []),
        ]
    if graph == "stories":
        story = stats.get("story_id")
        if not isinstance(story, int):
            return []
        done = (
            "rédigée, en attente de validation"
            if stats.get("waiting")
            else STORY_ACTIONS.get(str(stats.get("action")), "rédigée")
        )
        return [f"story {format_key('story', story)} {done}"]
    made = _counted(stats, RESULTS.get(stage or graph, ()))
    return [*made, *analysis_after(stats)] if graph == "analyze" and stage is None else made


def _run_fact(
    run_id: int, own: Sequence[Event], told: Sequence[Event], report: RunReport | None, several: bool
) -> Fact:
    """A run's events (newest first), the events its line tells, its row: one fact."""
    graph = report.graph if report else str(next((e.data["graph"] for e in own if "graph" in e.data), ""))
    stats = report.stats if report else {}
    stage = run_stage(graph, stats)
    noun = STAGE_NOUNS[stage] if stage else graph_noun(graph)
    start = next((e for e in own if e.type == "run.started"), None)
    end = next((e for e in own if e.type in RUN_ENDS), None)
    state = _state_of(end, report)
    results = () if state in NO_RESULTS else tuple(run_results(graph, stage, stats, told))
    said = None if state == "finished" and results else STATE_WORDS[state][noun.feminine]
    newest = max(e.id for e in [*own, *told])
    return Fact(
        newest=newest,
        at=report.started_at if report else (start or own[-1]).at,
        head=f"{noun.text} {run_key(run_id)}" if run_id > 0 else noun.text,
        results=results,
        state=said,
        seconds=None if state in ("running", "started") else _seconds(report, start, end),
        person=(end or own[0]).username if several else None,
        graph=graph,
        stage=stage,
        run_state=state,
    )


def _change_line(events: Sequence[Event]) -> str:
    """Changes of one type (applied or undone): « renommage appliqué (proposé par René) : REQ-34 »; several,
    « 2 changements appliqués : REQ-34, TH-3 »."""
    first = events[0]
    done = "annulé" if first.type == "change.undone" else "appliqué"
    keys = _keys(_refs(events))
    if len(events) > 1:
        return f"{len(events)} changements {done}s : {keys}"
    operation = OPERATION_LABELS.get(str(first.data.get("operation", "")), "changement")
    by = " (proposé par René)" if first.actor == "rene" and first.type == "change.applied" else ""
    return f"{operation} {done}{by} : {keys}"


# What happened to a story, and by whom or where: « rédigée par René », « envoyée dans Plane ».
STORY_DONE: dict[str, tuple[str, str]] = {
    "story.drafted": ("rédigée", "par René"),
    "story.rejected": ("rejetée", "par la PO"),  # before 0038 (ADR-127): its old rows
    "story.set_aside": ("mise de côté", "par la PO"),
    "story.taken_back": ("reprise", "par la PO"),
    "story.approved": ("validée", "par la PO"),
    "story.pushed": ("envoyée", "dans Plane"),
    # rev 2 (ADR-114): its kinds are in the vocabulary from layer 1; the story graph writes them from layer 4b
    "story.edited": ("modifiée", "par la PO"),
    "story.deleted": ("supprimée", "par la PO"),
    "story.push_failed": ("non envoyée", "dans Plane"),  # the send failed
    "story.restored": ("remise", "par la PO"),  # rev 2 layer 2: « Annuler » on its delete
}
# A proposal decided (rev 2, ADR-117 (5)), by its outcome (`data.status`, `ProposalStatus` but `waiting`):
# `done`, the PO made that change on a page and the card closed by itself; `replaced`, René's own card for
# that need closed the guided analysis's (rev 2 layer 4a).
PROPOSAL_DONE = {
    "applied": "appliquée",
    "rejected": "ignorée",
    "stale": "périmée",
    "done": "déjà faite par la PO",
    "replaced": "remplacée",
}


def _proposal_line(events: Sequence[Event]) -> str:
    """« proposition ignorée : REQ-34 »; several, « 2 propositions décidées : REQ-34, TH-3 »."""
    keys = _keys(_refs(events))
    if len(events) > 1:
        return f"{len(events)} propositions décidées : {keys}"
    return f"proposition {PROPOSAL_DONE.get(str(events[0].data.get('status', '')), 'décidée')} : {keys}"


def is_bug_sheet(event: Event) -> bool:
    """A story event told by a bug's sheet (rev 2, LB, `app/bugs/store.py`): `data.kind = bug`, the bug
    request as its only key."""
    return event.data.get("kind") == "bug"


def _story_line(events: Sequence[Event]) -> str:
    """Stories of one type: « story US-7 validée par la PO (REQ-34) », « stories US-7, US-9 envoyées dans
    Plane »; a bug's sheet: « fiche du bug REQ-34 envoyée dans Plane »."""
    done, where = STORY_DONE[events[0].type]
    if all(is_bug_sheet(e) for e in events):
        bugs = _refs(events)
        noun = "fiches des bugs" if len(bugs) > 1 else "fiche du bug"
        return f"{noun} {_keys(bugs)} {done}{'s' if len(bugs) > 1 else ''} {where}"
    stories = _stories(events)
    requests = [r for r in _refs(events) if r not in stories]
    done += "s" if len(stories) > 1 else ""
    noun = "stories" if len(stories) > 1 else "story"
    return f"{noun} {_keys(stories)} {done} {where}" + (f" ({_keys(requests)})" if requests else "")


def _settings_line(event: Event) -> str:
    graph = str(event.data.get("graph", ""))
    if not graph:
        return "réglage changé"
    return f"réglage : modèle {SETTING_GRAPHS.get(graph, f'de {graph}')} changé"


# The provider platform's writes (ADR-121), by type: what the console changed, named by code identifiers (a
# provider's id, a catalog model's id), never a key's value.
PLATFORM_TYPES: tuple[ActivityType, ...] = (
    "provider.added",
    "provider.key_set",
    "model.verified",
    "provider.deleted",
    "model.deleted",
)


def _platform_line(event: Event) -> str:
    """« fournisseur de modèles ajouté : google-ai-studio », « clé du fournisseur google-ai-studio changée »,
    « modèle google-ai-studio/gemma-x vérifié : réussi », « fournisseur de modèles supprimé : google-ai-studio
    (2 modèles retirés du catalogue) »."""
    provider, model = str(event.data.get("provider", "")), str(event.data.get("model", ""))
    if event.type == "provider.added":
        return f"fournisseur de modèles ajouté : {provider}"
    if event.type == "model.deleted":
        return f"modèle retiré du catalogue : {model}"
    if event.type == "provider.deleted":
        count = event.data.get("models")
        if not isinstance(count, int) or count == 0:
            return f"fournisseur de modèles supprimé : {provider}"
        plural = "s" if count > 1 else ""
        gone = f"{count} modèle{plural} retiré{plural} du catalogue"
        return f"fournisseur de modèles supprimé : {provider} ({gone})"
    if event.type == "provider.key_set":
        return f"clé du fournisseur {provider} changée"
    outcome = "réussi" if event.data.get("passed") else "échoué"
    return f"modèle {model} vérifié : {outcome}"


def _reset_line(event: Event) -> tuple[str, tuple[str, ...]]:
    scope = SCOPE_LABELS.get(str(event.data.get("scope", "")))
    counts = event.data.get("cleared")
    cleared = _counted(counts, CLEARED) if isinstance(counts, Mapping) else []
    return "analyse réinitialisée" + (f" ({scope})" if scope else ""), tuple(cleared)


def _overrides(event: Event) -> bool:
    """The PO's own ranking (an override), not a run's."""
    return event.type == "ranking.updated" and event.actor == "po"


def _group(event: Event) -> tuple[str, ...]:
    """The events told in one line together: one kind of PO action, the backlog's diffs, the batches; a
    setting by its name (its latest value is told); the rest one by one."""
    if event.type == "ranking.updated":
        return ("ranking.po",) if _overrides(event) else (event.type, str(event.id))
    if event.type in ("settings.changed", "model.assigned"):
        return ("settings.changed", str(event.data.get("setting", "model")), str(event.data.get("graph", "")))
    if event.type in PLATFORM_TYPES:
        return (event.type, str(event.data.get("provider", "")), str(event.data.get("model", "")))
    if event.type == "analysis.reset":
        return (event.type, str(event.id))
    if event.type in STORY_DONE and is_bug_sheet(event):  # a bug's sheet (rev 2, LB): its own line
        return (event.type, "bug")
    return (event.type,)


def _event_fact(kind: str, events: Sequence[Event], person: str | None) -> Fact:
    """Events of one group (newest first) as one fact."""
    first = events[0]
    results: tuple[str, ...] = ()
    if kind == "feedback.ingested":
        head = _received(events)
    elif kind == "ranking.po":
        head, results = "classement ajusté par la PO", (_keys(_refs(events)),)
    elif kind == "ranking.updated":
        head = "nouveau classement" + (f" ({run_key(first.run_id)})" if first.run_id is not None else "")
        ranked = _count(first.data, "ranked")
        results = (plural(ranked, "demande classée", "demandes classées"),) if ranked else ()
    elif kind in ("change.applied", "change.undone"):
        head = _change_line(events)
    elif kind in STORY_DONE:
        head = _story_line(events)
    elif kind == "proposal.decided":
        head = _proposal_line(events)
    elif kind == "backlog.changed":
        summed = {key: sum(_count(e.data, key) for e in events) for key, _, _ in BACKLOG_COUNTS}
        head, results = "backlog Plane modifié", tuple(_counted(summed, BACKLOG_COUNTS))
    elif kind == "batch.loaded":
        written = sum(_count(e.data, "written") for e in events)
        head = plural(len(events), "lot généré chargé", "lots générés chargés")
        results = (plural(written, "retour déposé", "retours déposés") + _by_channel(_channels(events)),)
    elif kind == "settings.changed":
        head = _settings_line(first)
    elif kind in PLATFORM_TYPES:
        head = _platform_line(first)
    else:  # analysis.reset: every type is covered (`test_every_type_makes_one_fact`)
        head, results = _reset_line(first)
    return Fact(newest=first.id, at=first.at, head=head, results=results, person=person, kind=kind)


def facts(events: Sequence[Event], runs: Mapping[int, RunReport]) -> list[Fact]:
    """The window (`events` newest first; `runs`: the rows of the runs they name) as facts, newest first:
    one per run, its events and the events it recorded together; one per group of other events."""
    several = len({e.username for e in events}) > 1
    own: dict[int, list[Event]] = {}
    for e in events:
        if e.type in RUN_EVENTS:  # a run event always names its run; one that would not stands alone
            own.setdefault(e.run_id if e.run_id is not None else -e.id, []).append(e)
    graphs = {
        run_id: runs[run_id].graph if run_id in runs else str(evs[0].data.get("graph", ""))
        for run_id, evs in own.items()
    }
    told: dict[int, list[Event]] = {}
    groups: dict[tuple[tuple[str, ...], str], list[Event]] = {}
    for e in events:
        if e.type in RUN_EVENTS:
            continue
        run = e.run_id
        if run is not None and run in own and FOLDED.get(e.type) == graphs[run] and not _overrides(e):
            told.setdefault(run, []).append(e)
        else:
            groups.setdefault((_group(e), e.username if several else ""), []).append(e)
    found = [_run_fact(r, evs, told.get(r, []), runs.get(r), several) for r, evs in own.items()]
    found += [_event_fact(kind[0], evs, who or None) for (kind, who), evs in groups.items()]
    return sorted(found, key=lambda f: -f.newest)


RESULTS_SEP = " ; "  # between what a fact made: a result may hold commas (« Must 1, Should 2 »)


def line(fact: Fact, zone: tzinfo, now: datetime) -> str:
    """A fact for `get_activity`: « analyse RUN-740 · hier 20:15 · 31 s · 20 thèmes créés », its moment in
    words against `now`, the database's clock (`when`)."""
    parts = [fact.head, when(fact.at, now, zone)]
    if fact.seconds is not None:
        parts.append(duration(fact.seconds))
    parts += [p for p in (fact.state, RESULTS_SEP.join(fact.results), fact.person) if p]
    return " · ".join(parts)


def short(fact: Fact) -> str:
    """A fact for the digest, no time: « analyse RUN-740 : 20 thèmes créés », « analyse RUN-21 en échec »."""
    text = fact.head + (f" {fact.state}" if fact.state else "")
    text += f" : {RESULTS_SEP.join(fact.results)}" if fact.results else ""
    return text + (f" ({fact.person})" if fact.person else "")


# ── The window in one sentence ──────────────────────────────────────────────────────────────────────


def _runs_part(graph: str, runs: Sequence[Fact], more: int) -> str:
    """« 7 analyses (dont 2 regroupements en thèmes, 1 en échec) »; `more`: resets told without their run."""
    noun = graph_noun(graph)
    stages = Counter(f.stage for f in runs if f.stage)
    states = Counter(f.run_state for f in runs if f.run_state in (*TROUBLES, "running"))
    extras = [STAGE_NOUNS[s].counted(n) for s, n in stages.items()]
    extras += [f"{n} {agreed(STATE_WORDS[s][noun.feminine], n)}" for s, n in states.items() if s]
    return noun.counted(len(runs) + more) + (f" (dont {', '.join(extras)})" if extras else "")


def summary(found: Sequence[Fact], events: Sequence[Event]) -> str:
    """The window (`facts(events, …)`) in one sentence: runs by kind, then what the events carry, in items.
    Every figure is counted here."""
    of: dict[str, list[Event]] = {}
    for e in events:
        of.setdefault("ranking.po" if _overrides(e) else e.type, []).append(e)
    by_graph: dict[str, list[Fact]] = {}
    for f in found:
        if f.graph is not None:
            by_graph.setdefault(f.graph, []).append(f)
    alone = Counter(f.kind for f in found if f.kind)  # events told without their run
    parts: list[str] = []
    for graph in [*GRAPH_NOUNS, *sorted(set(by_graph) - set(GRAPH_NOUNS))]:
        runs = by_graph.get(graph, [])
        more = alone["analysis.reset"] if graph == "reset" else 0
        if runs or more:
            part = _runs_part(graph, runs, more)
            if graph == "ingest" and of.get("feedback.ingested"):
                part += f" : {_received(of['feedback.ingested'])}"
            parts.append(part)
        elif graph == "ingest" and of.get("feedback.ingested"):
            parts.append(_received(of["feedback.ingested"]))
        if graph == "ingest" and (batches := of.get("batch.loaded")):
            written = sum(_count(e.data, "written") for e in batches)
            loaded = plural(len(batches), "lot généré chargé", "lots générés chargés")
            parts.append(f"{loaded} ({plural(written, 'retour déposé', 'retours déposés')})")
    if rankings := alone["ranking.updated"]:
        parts.append(plural(rankings, "nouveau classement", "nouveaux classements"))
    if overrides := of.get("ranking.po"):
        parts.append(plural(len(overrides), "classement ajusté par la PO", "classements ajustés par la PO"))
    if applied := of.get("change.applied"):
        parts.append(plural(len(applied), "changement appliqué", "changements appliqués"))
    if undone := of.get("change.undone"):
        parts.append(plural(len(undone), "changement annulé", "changements annulés"))
    if approved := _stories(of.get("story.approved", [])):
        parts.append(plural(len(approved), "story validée", "stories validées"))
    if pushed := _stories(of.get("story.pushed", [])):
        parts.append(plural(len(pushed), "story envoyée dans Plane", "stories envoyées dans Plane"))
    if backlog := of.get("backlog.changed"):
        summed = {key: sum(_count(e.data, key) for e in backlog) for key, _, _ in BACKLOG_COUNTS}
        changed = _counted(summed, BACKLOG_COUNTS)
        parts.append("backlog Plane modifié" + (f" ({', '.join(changed)})" if changed else ""))
    settings = [e for t in ("settings.changed", "model.assigned", *PLATFORM_TYPES) for e in of.get(t, [])]
    if settings:
        parts.append(plural(len(settings), "réglage modifié", "réglages modifiés"))
    return f"{' ; '.join(parts)}." if parts else "rien sur la période."


# ── get_activity's window, the digest ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Window:
    resume: str
    lines: list[str]  # at most `limit`, newest first, then « et N autres faits plus anciens »
    facts: int  # every fact of the window


def window(
    events: Sequence[Event],
    runs: Mapping[int, RunReport],
    zone: tzinfo,
    now: datetime,
    limit: int = WINDOW_LINES,
) -> Window:
    """`get_activity`'s answer: the summary of the whole window, then its newest facts, one line each."""
    found = facts(events, runs)
    lines = [line(f, zone, now) for f in found[:limit]]
    if (rest := len(found) - limit) > 0:
        lines.append(f"et {plural(rest, 'autre fait plus ancien', 'autres faits plus anciens')}")
    return Window(summary(found, events), lines, len(found))


def digest(events: Sequence[Event], runs: Mapping[int, RunReport], limit: int = DIGEST_LINES) -> list[str]:
    """What happened in `events` (newest first), in at most `limit` lines, troubles first. Past the limit:
    the summary, the first facts, and a last line that counts the facts left out and names `get_activity`."""
    found = facts(events, runs)
    lines = [short(f) for f in sorted(found, key=lambda f: (not f.trouble, -f.newest))]
    if len(lines) <= limit:
        return lines
    kept = limit - 2
    more = f"et {plural(len(lines) - kept, 'autre fait', 'autres faits')} : get_activity pour le détail"
    return [summary(found, events), *lines[:kept], more]


# ── The latest of a kind, whatever its date (`get_activity(since="latest")`) ────────────────────────


LatestKind = Literal[
    "analyse",
    "priorisation",
    "ingestion",
    "story",
    "reinitialisation",
    "lot",
    "changement",
    "backlog",
    "reglage",
]
LATEST_KINDS: tuple[LatestKind, ...] = get_args(LatestKind)


@dataclass(frozen=True)
class Kind:
    """A kind of fact in the PO's word: the runs of these graphs (their start and end events) and these other
    events. Its newest event is found by SQL, then its run is told whole (`facts`)."""

    noun: Noun
    graphs: tuple[str, ...] = ()
    types: tuple[ActivityType, ...] = ()


LATEST: dict[LatestKind, Kind] = {
    "analyse": Kind(Noun("analyse", True), graphs=("analyze",)),
    "priorisation": Kind(Noun("priorisation", True), graphs=("prioritize",)),
    "ingestion": Kind(Noun("ingestion", True), graphs=("ingest",)),
    "story": Kind(Noun("story", True), graphs=("stories",), types=("story.approved", "story.pushed")),
    "reinitialisation": Kind(Noun("réinitialisation", True), graphs=("reset",), types=("analysis.reset",)),
    "lot": Kind(Noun("lot généré", False), types=("batch.loaded",)),
    "changement": Kind(Noun("changement", False), types=("change.applied", "change.undone")),
    "backlog": Kind(Noun("changement du backlog", False), types=("backlog.changed",)),
    "reglage": Kind(Noun("réglage", False), types=("settings.changed", "model.assigned", *PLATFORM_TYPES)),
}
LATEST_DEFAULT: tuple[LatestKind, ...] = ("analyse", "priorisation", "ingestion")  # the pipeline's runs


def none_yet(kind: LatestKind) -> str:
    """« aucune priorisation dans le fil »."""
    noun = LATEST[kind].noun
    return f"{'aucune' if noun.feminine else 'aucun'} {noun.text} dans le fil"
