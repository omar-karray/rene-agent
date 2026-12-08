"""René knows what happened (René v2 P4, plan §5.7, ADR-064): the digest of each turn, and `get_activity`.

Both are written by code from the feed and the runs it names (`domain.activity`): one line per run with what
it made, totals in items (feedback received, not events), a person only when several acted. The model only
words them (rule 1); every figure it may write is in the data.

**The digest** (`catch_up`, called by `prepare`, code only, no model call): each conversation remembers the
last activity event it has seen (`activity_mark`, in its checkpoint like the focus). Each turn reads the
events after it (one query on the primary key), leaves out those of this very conversation (it knows them),
reads the rows of the runs they name (one query on `run.id`), writes at most five French lines
(`domain.activity.digest`), then moves the mark. The lines reach the model as the `<activite>` block, trusted
data written by code beside the screen and the focus, counted by the context budget. A new conversation
starts at the newest event: no digest of the whole history.

**`get_activity(since, types)`**, the sixth of René v2's read tools (in both tool sets). `since`:
- a **period**, told whole as `resume` (the window in one sentence, counted by code) and `faits` (at most
  `WINDOW_LINES` lines, newest first, then « et N autres faits plus anciens »), every kind of fact grouped by
  code: `types` never filters a period (models dropped the analysis from « les nouveautés de la semaine »),
  and a note says so when it was given:
  - `"last_message"` (default): after the mark the conversation had before this turn, the detail behind the
    digest; on a new conversation, as `"last_visit"`;
  - `"last_visit"`: since the PO's previous conversation last moved (`ActivityLog.last_visit`); none: the last
    `VISIT_DAYS` days;
  - a number of days, 1 to `MAX_DAYS`, on the database's clock (the feed is a log of real time);
- `"latest"`: the newest fact of each kind in `types` (the PO's words, `domain.activity.LATEST`: analyse,
  priorisation, ingestion…; none: the pipeline's three), **whatever its date**, its run told whole (start,
  what it recorded, end): « comment s'est terminée la dernière priorisation ? » (ADR-073). A kind never seen
  says so (« aucune ingestion dans le fil »).

Every line says when in words against the database's clock (« aujourd'hui 21:45 », « hier 09:10 »,
`domain.activity.when`), and the result says the feed is real time (`horloge`): a turn's date is the demo
clock, the feed's is not.

Lines name objects by typed key: the keys they show are citable. No customer text: events and run stats carry
counts, keys and code identifiers only.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.activity.log import MAX_LIMIT, ActivityLog, ActivityQuery
from app.core.llm import ToolSpec
from app.domain.activity import (
    DIGEST_LINES,
    LATEST,
    LATEST_DEFAULT,
    LATEST_KINDS,
    RUN_EVENTS,
    STAGE_NOUNS,
    Event,
    LatestKind,
    RunReport,
    digest,
    facts,
    line,
    none_yet,
    run_stage,
    window,
)
from app.domain.keys import find_keys, format_key
from app.graphs.assistant_base import ToolEnv, ToolError, ToolResult, merge_refs
from app.graphs.assistant_refs import KEYED, Refs

log = logging.getLogger(__name__)

DIGEST_EVENTS = 200  # the newest events after the mark a digest reads; older ones count in « et N autres »
WINDOW_EVENTS = MAX_LIMIT  # the newest events of a window `get_activity` sums up; past them, a note says so
MAX_DAYS = 90
VISIT_DAYS = 7  # « last_visit » when the PO has no earlier conversation (Home's default window too)
EMPTY = "(aucun)"  # no feed in this context (a test without one)
# The two blocks with no line point at `get_activity` only for a question about what happened: on every
# first message the bare pointer sent both models to `get_activity` before a wiki question (golden after,
# runs 1250 and 1309; lane E3a, ADR-075).
NEW_THREAD = (
    "(début de la conversation : rien à signaler ici ; get_activity seulement si la PO demande l'activité de "
    "René, un traitement ou une période)"
)
NOTHING = (
    "(rien de nouveau depuis le dernier message de la PO ; si elle demande une autre période ou le dernier "
    "traitement d'un genre : get_activity)"
)
UNREADABLE = "(activité illisible pour le moment)"
HEADER = "depuis le dernier message de la PO :"
CLOCK = (
    "temps réel du serveur, pas la date de démo : « aujourd'hui », « hier » sont dits par rapport "
    "à maintenant"
)
LATEST_SAID = "le dernier de chaque genre demandé, quelle que soit sa date"
WHOLE = " · toutes les étapes"  # the last analysis's line: the whole pipeline ran, not one stage alone
TYPES_IGNORED = "types ne sert qu'avec since=latest : la période est rendue entière, tous genres confondus"
RUN_EVENTS_READ = 50  # the events of one run read to tell it whole (start, what it recorded, end)


async def runs_named(activity: ActivityLog, events: Sequence[Event]) -> dict[int, RunReport]:
    """The rows of the runs the events name (none: no query)."""
    ids = {e.run_id for e in events if e.type in RUN_EVENTS and e.run_id is not None}
    return await activity.runs(ids) if ids else {}


# ── The digest ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Awareness:
    """What `prepare` learns about the activity: the block, what it names, and where the conversation is."""

    block: str  # the `<activite>` block's text
    refs: Refs  # the objects its lines name by key: an answer may cite them
    mark: int | None  # the newest event the conversation has now seen; None: no feed
    since: int | None  # the mark before this turn (`get_activity`'s « last_message »); None: a new one


def keys_named(text: str) -> Refs:
    """The citable objects a text names by key, a run's key included (ADR-072)."""
    parts: list[Refs] = [{k.type: [k.id]} for _, _, k in find_keys(text) if k.type in KEYED]
    return merge_refs(*parts)  # KEYED ⊂ KeyType: a citable key's type is a RefType


def block_of(lines: Sequence[str]) -> str:
    return "\n".join([HEADER, *(f"- {line}" for line in lines)]) if lines else NOTHING


async def catch_up(
    activity: ActivityLog | None, mark: int | None, thread_id: str | None, *, new_thread: bool
) -> Awareness:
    """The turn's digest and the conversation's new mark. A feed that cannot be read never fails the turn:
    the block says so and the mark stays, so the next turn tells what this one could not."""
    if activity is None:
        return Awareness(EMPTY, {}, mark, mark)
    try:
        if new_thread or mark is None:
            return Awareness(NEW_THREAD, {}, await activity.latest_id(), None)
        events = await activity.after(mark, DIGEST_EVENTS)
        told = [e for e in events if thread_id is None or e.thread_id != thread_id]
        runs = await runs_named(activity, told)
    except Exception as e:  # the database is down: the chat still answers
        log.warning("assistant: activity digest skipped (%s: %s)", type(e).__name__, e)
        return Awareness(UNREADABLE, {}, mark, mark)
    newest = events[0].id if events else mark
    block = block_of(digest(told, runs, DIGEST_LINES))
    return Awareness(block, keys_named(block), newest, mark)


# ── get_activity ────────────────────────────────────────────────────────────────────────────────────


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
    """« La dernière analyse » (lane E3a, ADR-075): the newest analyze run that ran the whole pipeline, not
    a stage run alone (an analyze run too, which stood for it), said so, with the stage runs after it named;
    with no whole run in the events read, the newest stage run, by its stage's noun."""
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
    now = await activity.clock()
    kinds = list(dict.fromkeys(args.types or LATEST_DEFAULT))
    found = {k: await latest_line(activity, k, env, now) for k in kinds}
    lines = [said if said is not None else none_yet(k) for k, said in found.items()]
    data: dict[str, Any] = {"periode": LATEST_SAID, "faits": lines, "horloge": CLOCK}
    count = sum(1 for said in found.values() if said is not None)
    return ToolResult(data=data, refs=keys_named(" ".join(lines)), count=count)


async def get_activity(args: GetActivityArgs, env: ToolEnv) -> ToolResult:
    if env.activity is None:
        raise ToolError("l'activité de René n'est pas disponible ici : réponds sans, et dis-le à la PO")
    if args.since == "latest":
        return await _latest(args, env, env.activity)
    return await _period(args, env, env.activity)
