"""Runs `get_activity(since, types)`: what happened in René, in both tool sets (ADR-064, ADR-073).

`since` is either a period, told whole as `resume` (one sentence counted by code) and `faits` (the newest
lines, every kind of fact grouped by code: `types` never filters a period), or `latest`, the newest fact of
each kind in `types`, whatever its date, its run told whole. A period is `last_message` (the default: after
the mark the conversation had before this turn), `last_visit` (since the PO's previous conversation last
moved; none: the last `VISIT_DAYS` days), or a number of days. Every line says when in words against the
database's clock, and the result says the feed is real time: a turn's date is the demo clock, the feed's is
not. Lines name objects by typed key, so the keys they show are citable; no customer text.
"""

from dataclasses import replace
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.activity.log import MAX_LIMIT, ActivityLog, ActivityQuery
from app.assistant.memory.activity import keys_named, runs_named
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.core.llm import ToolSpec
from app.domain.activity import (
    LATEST,
    LATEST_DEFAULT,
    LATEST_KINDS,
    RUN_EVENTS,
    STAGE_NOUNS,
    LatestKind,
    facts,
    line,
    none_yet,
    run_stage,
    window,
)
from app.domain.keys import format_key

WINDOW_EVENTS = MAX_LIMIT  # the newest events of a window `get_activity` sums up; past them, a note says so
MAX_DAYS = 90  # the longest period `since` may name in days
VISIT_DAYS = 7  # « last_visit » when the PO has no earlier conversation (Home's default window too)


CLOCK = (
    "temps réel du serveur, pas la date de démo : « aujourd'hui », « hier » sont dits par rapport "
    "à maintenant"
)
LATEST_SAID = "le dernier de chaque genre demandé, quelle que soit sa date"
WHOLE = " · toutes les étapes"  # the last analysis's line: the whole pipeline ran, not one stage alone
TYPES_IGNORED = "types ne sert qu'avec since=latest : la période est rendue entière, tous genres confondus"
RUN_EVENTS_READ = 50  # the events of one run read to tell it whole (start, what it recorded, end)


class GetActivityArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    since: Literal["last_message", "last_visit", "latest"] | int = Field(
        "last_message",
        description="last_message : depuis le dernier message de la PO (par défaut) ; last_visit : depuis "
        f"sa dernière visite ; un nombre de jours, de 1 à {MAX_DAYS} ; latest : le dernier de chaque genre "
        "de types, quelle que soit sa date (« comment s'est terminée la dernière analyse ? »)",
    )
    types: list[LatestKind] | None = Field(
        None,
        max_length=len(LATEST_KINDS),
        description=f"avec since=latest : {', '.join(LATEST_KINDS)} ; sans : analyse, priorisation et "
        "ingestion. Une période rend toujours tout",
    )


SPEC = ToolSpec(
    "get_activity",
    "Ce qui s'est passé dans René (« quoi de neuf depuis hier ? », « comment s'est terminée la dernière "
    "priorisation ? ») : une période (depuis le dernier message par défaut, la dernière visite, ou N jours), "
    "rendue entière : `resume`, en une phrase comptée par le code, puis `faits` ; ou since=latest, le "
    "dernier fait de chaque genre de types, quelle que soit sa date. Une ligne par fait : un traitement (sa "
    "clé RUN, quand, sa durée, comment il s'est terminé, ce qu'il a produit) ou une action (lot chargé, "
    "classement ajusté, changement, story, réglage).",
    GetActivityArgs,
)


def _days(n: int) -> str:
    """A period of `n` days as the answer says it."""
    return "les dernières 24 heures" if n == 1 else f"les {n} derniers jours"


async def _window(args: GetActivityArgs, env: ToolEnv, activity: ActivityLog) -> tuple[ActivityQuery, str]:
    """The period `since` names, every kind of fact (no type filter: code groups them), and how the answer
    says it."""
    if isinstance(args.since, int):
        if not 1 <= args.since <= MAX_DAYS:
            raise ToolError(f"since en jours va de 1 à {MAX_DAYS} : rappelle get_activity avec un tel nombre")
        return ActivityQuery(since_days=args.since), _days(args.since)
    if args.since == "last_message" and env.activity_from is not None:
        return ActivityQuery(after_id=env.activity_from), "depuis le dernier message de la PO"
    visit = await activity.last_visit(env.thread_id)
    if visit is None:
        return ActivityQuery(since_days=VISIT_DAYS), f"{_days(VISIT_DAYS)} (pas de conversation antérieure)"
    return ActivityQuery(since=visit), "depuis la dernière visite (la conversation précédente)"


async def _period(args: GetActivityArgs, env: ToolEnv, activity: ActivityLog) -> ToolResult:
    """A period told whole: its summary sentence and its newest facts, with a note when the feed holds more
    events than were read."""
    query, said = await _window(args, env, activity)
    events = await activity.query(replace(query, limit=WINDOW_EVENTS))
    told = window(events, await runs_named(activity, events), env.activity_zone, await activity.clock())
    data: dict[str, Any] = {"periode": said, "resume": told.resume, "faits": told.lines, "horloge": CLOCK}
    if len(events) == WINDOW_EVENTS and (total := sum((await activity.counts(query)).values())) > len(events):
        data["note"] = f"résumé et faits couvrent les {len(events)} événements les plus récents sur {total}"
    if args.types:
        data["note"] = f"{data['note']} ; {TYPES_IGNORED}" if "note" in data else TYPES_IGNORED
    return ToolResult(data=data, refs=keys_named(" ".join(told.lines)), count=told.facts)


async def latest_line(activity: ActivityLog, kind: LatestKind, env: ToolEnv, now: datetime) -> str | None:
    """The newest fact of a kind, whatever its date, as one line; None: the feed has none. A run's newest
    event brings its run told whole (its start, what it recorded, its end, its row). The last analysis is
    the newest run of the whole pipeline (`_whole_analysis`)."""
    wanted = LATEST[kind]
    if kind == "analyse":
        return await _whole_analysis(activity, env, now)
    newest = await activity.query(ActivityQuery(types=wanted.types, run_graphs=wanted.graphs, limit=1))
    if not newest:
        return None
    last = newest[0]
    if last.type in RUN_EVENTS and last.run_id is not None:
        return await _run_line(activity, last.run_id, env, now)
    told = facts([last], {})
    return line(told[0], env.activity_zone, now) if told else None


async def _run_line(activity: ActivityLog, run_id: int, env: ToolEnv, now: datetime) -> str | None:
    """A run told whole, as one line: its start, what it recorded, its end, its row."""
    events = await activity.query(ActivityQuery(run_ids=(run_id,), limit=RUN_EVENTS_READ))
    told = [f for f in facts(events, await runs_named(activity, events)) if f.graph is not None]
    return line(told[0], env.activity_zone, now) if told else None


async def _whole_analysis(activity: ActivityLog, env: ToolEnv, now: datetime) -> str | None:
    """« La dernière analyse » (ADR-075): the newest analyze run that ran the whole pipeline, not a stage run
    alone (an analyze run too, which would otherwise stand for it), said so, with the stage runs after it
    named; with no whole run in the events read, the newest stage run, by its stage's noun."""
    newest = await activity.query(ActivityQuery(run_graphs=LATEST["analyse"].graphs, limit=RUN_EVENTS_READ))
    ids = list(dict.fromkeys(e.run_id for e in newest if e.type in RUN_EVENTS and e.run_id is not None))
    if not ids:
        return None
    reports = await activity.runs(ids)
    stage = {i: run_stage(r.graph, r.stats) for i, r in reports.items()}
    whole = next((i for i in ids if stage.get(i) is None), None)
    if whole is None:
        return await _run_line(activity, ids[0], env, now)
    said = await _run_line(activity, whole, env, now)
    if said is None:
        return None
    after = [
        f"{STAGE_NOUNS[s].text} {format_key('run', i)}"
        for i in ids[: ids.index(whole)]
        if (s := stage.get(i))
    ]
    if not after:
        return f"{said}{WHOLE}"
    alone = "une étape seule" if len(after) == 1 else "des étapes seules"
    return f"{said}{WHOLE} ; depuis, {alone} : {', '.join(after)}"


async def _latest(args: GetActivityArgs, env: ToolEnv, activity: ActivityLog) -> ToolResult:
    """The newest fact of each kind asked (the default kinds when none), one line each, whatever its date."""
    now = await activity.clock()
    kinds = list(dict.fromkeys(args.types or LATEST_DEFAULT))
    found = {k: await latest_line(activity, k, env, now) for k in kinds}
    lines = [said if said is not None else none_yet(k) for k, said in found.items()]
    data: dict[str, Any] = {"periode": LATEST_SAID, "faits": lines, "horloge": CLOCK}
    count = sum(1 for said in found.values() if said is not None)
    return ToolResult(data=data, refs=keys_named(" ".join(lines)), count=count)


async def get_activity(args: GetActivityArgs, env: ToolEnv) -> ToolResult:
    """What happened in René over a period, or the latest fact of each kind; refused when no feed is wired."""
    if env.activity is None:
        raise ToolError("l'activité de René n'est pas disponible ici : réponds sans, et dis-le à la PO")
    if args.since == "latest":
        return await _latest(args, env, env.activity)
    return await _period(args, env, env.activity)
