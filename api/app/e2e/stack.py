"""The e2e run's work inside the stack (G1): guard, snapshot, wipe, drive the chain, collect what happened.

Runs in `copilot-api` (`python -m app.e2e <command>`), where the database, Plane and the API are at hand; the
host script `scripts/e2e.py` sequences the stages, resets the demo state and keeps the JSON. The chain is
driven through the API, as the screens drive it (`POST /ingest/run`, `/analysis/run`, `/prioritize/run`,
`/stories/draft`, `/stories/{id}/resume`): the routes, their conflict guards and the run bookkeeping are part
of what is tested. Nothing here decides a verdict: `checks.py` does, on the facts collected here.
"""

from __future__ import annotations

import asyncio
import sys
import time
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, NamedTuple, cast

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import facts_of, request_needs
from app.connectors.plane import PlaneClient, WorkItem
from app.core.settings import Settings, get_settings
from app.db.models import (
    Account,
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    Run,
    Theme,
    feedback_theme,
)
from app.db.session import get_sessionmaker
from app.domain.needs import FEEDBACK_KIND_OF_NEED, NeedFacts, evidence_kind, open_kinds
from app.domain.vocabulary import FeedbackKind
from app.e2e.facts import (
    DraftFact,
    Facts,
    FeedbackFact,
    RankedFact,
    RequestFact,
    RunFact,
    RunRecord,
    Snapshot,
    StoryFact,
    ThemeFact,
    TriageFact,
)
from app.e2e.labels import dataset_id
from app.seed.load import EXTERNAL_SOURCE as SEED_SOURCE
from app.seed.world import load_world
from app.stories.delivery.plane import EXTERNAL_SOURCE as STORY_SOURCE

API = "http://127.0.0.1:8000"
POLL_S = 2.0
RUN_TIMEOUT_S = 3_600  # an analysis from zero takes ~20 min on the local model
STORY_PREFIX = "story-"

# What a from-zero pipeline holds nothing of: every table the graphs write, LangGraph's checkpoints included
# (never `checkpoint_migrations`: the runtime does not recreate it). `account` is a seed input, kept. One
# statement, because the foreign keys refuse a piecemeal truncate. No RESTART IDENTITY: ids keep counting, so
# a new story never takes the id, hence the Plane external id, of one pushed before the wipe (ADR-038).
PIPELINE_TABLES = (
    "feedback",
    "feedback_theme",
    "theme",
    "request",
    "evidence",
    "score",
    "story",
    "run",
    "llm_call",
    "llm_system_prompt",
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
)


def log(message: str) -> None:
    print(f"  {message}", file=sys.stderr, flush=True)


# ── Guard and snapshot ──────────────────────────────────────────────────────────────────────────────


async def guard(api: httpx.AsyncClient) -> dict[str, Any]:
    """The active provider is `local` and answers: otherwise the wipe would leave nothing to analyse with."""
    health = (await api.get("/health/llm")).json()
    local: dict[str, Any] = next((p for p in health["providers"] if p["provider"] == "local"), {})
    problems = []
    if health["active"] != "local":
        problems.append(f"the active provider is {health['active']}, not local (G1 runs local only)")
    if local.get("status") != "ok":
        problems.append(f"the local model does not answer: {local.get('detail') or local.get('status')}")
    return {"model": local.get("model"), "problems": problems}


async def snapshot(api: httpx.AsyncClient) -> Snapshot:
    themes = (await api.get("/themes")).json()
    requests = (await api.get("/requests")).json()
    ranking = (await api.get("/prioritize")).json()
    triage = (await api.get("/triage")).json()
    return Snapshot(
        themes=len(themes),
        requests=len(requests),
        top5=[x["title"] for x in ranking["items"][:5]],
        triage=[(b["request_id"], b["severity"]) for b in triage],
    )


# ── Wipe ────────────────────────────────────────────────────────────────────────────────────────────


async def _project_id(plane: PlaneClient, identifier: str) -> str:
    return next(p.id for p in await plane.projects() if p.identifier == identifier)


def _our_stories(items: list[WorkItem]) -> list[WorkItem]:
    return [
        w
        for w in items
        if w.external_source == STORY_SOURCE and (w.external_id or "").startswith(STORY_PREFIX)
    ]


async def wipe(settings: Settings, sessions: async_sessionmaker[AsyncSession]) -> dict[str, Any]:
    """Back to "seeded, never analysed": the stories an earlier run pushed leave the backlog (otherwise
    backlog matching would match a need to our own story, and an approval could find an old item), then the
    pipeline tables are emptied."""
    async with PlaneClient.from_settings(settings) as plane:
        project = await _project_id(plane, settings.plane_project)
        ours = _our_stories(await plane.work_items(project))
        deleted = [w.external_id for w in ours if await plane.delete_work_item(project, w.id)]
    async with sessions() as session, session.begin():
        await session.execute(text(f"TRUNCATE {', '.join(PIPELINE_TABLES)}"))
    return {"deleted": deleted}


# ── Run ─────────────────────────────────────────────────────────────────────────────────────────────


async def _db_now(sessions: async_sessionmaker[AsyncSession]) -> datetime:
    async with sessions() as session:
        return (await session.execute(select(func.now()))).scalar_one()


async def _wait(sessions: async_sessionmaker[AsyncSession], run_id: int, what: str) -> dict[str, Any]:
    started = time.monotonic()
    while time.monotonic() - started < RUN_TIMEOUT_S:
        async with sessions() as session:
            row = (await session.execute(select(Run.finished_at, Run.stats).where(Run.id == run_id))).one()
        if row.finished_at is not None:
            log(f"{what} #{run_id} done in {time.monotonic() - started:.0f} s")
            stats: dict[str, Any] = row.stats
            return stats
        await asyncio.sleep(POLL_S)
    raise TimeoutError(f"{what} #{run_id} still running after {RUN_TIMEOUT_S} s")


async def _launch(api: httpx.AsyncClient, path: str) -> int:
    response = await api.post(path)
    if response.status_code != 202:
        raise RuntimeError(f"POST {path}: HTTP {response.status_code} {response.text[:300]}")
    run_id: int = response.json()["run_id"]
    return run_id


def llm_calls(stats: Mapping[str, Any]) -> int:
    return sum(int(s.get("llm_calls", 0)) for s in stats.get("steps", []))


async def drive(
    api: httpx.AsyncClient, settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> RunRecord:
    """The chain, then the idempotency and refusal checks the demo relies on. Stops at the first failure: the
    state stays for the fix (the host script prints how to restore)."""
    started_at = await _db_now(sessions)
    run_ids: list[int] = []

    async def step(path: str, what: str) -> dict[str, Any]:
        run_id = await _launch(api, path)
        run_ids.append(run_id)
        log(f"{what} #{run_id} started")
        return await _wait(sessions, run_id, what)

    await step("/ingest/run", "ingest")
    again = await step("/ingest/run", "ingest again")
    await step("/analysis/run", "analysis")
    analysis_again = await step("/analysis/run", "analysis again")
    await step("/prioritize/run", "prioritize")

    ranking = (await api.get("/prioritize")).json()
    bugs = [b["request_id"] for b in (await api.get("/triage")).json()]
    refused = await api.post("/stories/draft", json={"request_id": bugs[0]}) if bugs else None
    story = await _story(api, settings, ranking["items"][0]["request_id"]) if ranking["items"] else None
    return RunRecord(
        started_at=started_at,
        run_ids=run_ids,
        second_ingest_new=int(again["total"]["new"]),
        second_analyze_calls=llm_calls(analysis_again),
        bug_draft_status=refused.status_code if refused is not None else None,
        story=story,
    )


async def _story(api: httpx.AsyncClient, settings: Settings, request_id: int) -> StoryFact:
    """Draft a story for the top-ranked request, approve it as drafted (rule 4: the interrupt is resumed, by
    the script standing in for the PO), and count the backlog around the push."""
    draft = await api.post("/stories/draft", json={"request_id": request_id})
    if draft.status_code != 201:
        raise RuntimeError(f"draft: HTTP {draft.status_code} {draft.text[:300]}")
    outcome = draft.json()
    story_id = outcome["story_id"]
    external_id = f"{STORY_PREFIX}{story_id}"
    log(f"story #{story_id} drafted for request {request_id}")
    async with PlaneClient.from_settings(settings) as plane:
        project = await _project_id(plane, settings.plane_project)
        absent = await plane.find_work_item(project, STORY_SOURCE, external_id) is None
        before = len(await plane.work_items(project))
        approved = await api.post(f"/stories/{story_id}/resume", json={"action": "approve"})
        after = len(await plane.work_items(project))
        await api.post(f"/stories/{story_id}/resume", json={"action": "approve"})  # refused: already pushed
        after_again = len(await plane.work_items(project))
        found = await plane.find_work_item(project, STORY_SOURCE, external_id) is not None
    body = approved.json() if approved.status_code == 200 else {"status": f"HTTP {approved.status_code}"}
    log(f"story #{story_id}: {body['status']}, backlog {before} → {after} → {after_again}")
    return StoryFact(
        story_id=story_id,
        request_id=request_id,
        status=body["status"],
        evidence_ids=[int(i) for i in outcome["story"]["evidence_ids"]],
        persona_id=outcome["story"]["persona_id"],
        absent_before=absent,
        work_items_before=before,
        work_items_after=after,
        work_items_after_again=after_again,
        found_after=found,
    )


# ── Collect ─────────────────────────────────────────────────────────────────────────────────────────


class PlaneRefs(NamedTuple):
    """What the seed's tags on Plane say: how stored feedback and work items lead back to the dataset."""

    feedback: dict[str, str]  # intake and comment id → dataset id (FB-0001)
    backlog: dict[str, str]  # work item id → backlog id (BL-07)
    under: dict[str, str]  # comment id → the backlog id of the work item it sits under (TR.2's parent)


async def plane_refs(settings: Settings) -> PlaneRefs:
    refs = PlaneRefs({}, {}, {})
    async with PlaneClient.from_settings(settings) as plane:
        project = await _project_id(plane, settings.plane_project)
        for intake in await plane.intake_items(project):
            if intake.issue_detail.external_source == SEED_SOURCE and intake.issue_detail.external_id:
                refs.feedback[intake.id] = intake.issue_detail.external_id
        for item in await plane.work_items(project):
            seeded = item.external_source == SEED_SOURCE and item.external_id
            if seeded:
                refs.backlog[item.id] = str(item.external_id)
            for comment in await plane.comments(project, item.id):
                if comment.external_source == SEED_SOURCE and comment.external_id:
                    refs.feedback[comment.id] = comment.external_id
                    if seeded:
                        refs.under[comment.id] = str(item.external_id)
    return refs


def _shown(match: Mapping[str, Any] | None, backlog: Mapping[str, str]) -> dict[str, list[str]]:
    """A stored backlog check's shortlist, and its hinted part, as backlog ids (the ref if not seeded)."""
    shown = [s for s in (match or {}).get("shortlist", []) if isinstance(s, Mapping)]
    ids = [backlog.get(str(s.get("id")), str(s.get("ref"))) for s in shown]
    return {"shortlist": ids, "hinted": [i for i, s in zip(ids, shown, strict=True) if s.get("under")]}


def draft_facts(runs: Iterable[tuple[str, Mapping[str, Any]]], backlog: Mapping[str, str]) -> list[DraftFact]:
    """Each analysis run's drafts, as the judge decided them (`AnalyzeReport.drafts`), in run order."""
    return [
        DraftFact(
            key=d["key"],
            evidence=[int(f) for f in d["evidence"]],
            matched=backlog.get(str(d["work_item_id"])) if d.get("work_item_id") else None,
            shortlist=[backlog.get(i, i) for i in d.get("shortlist", [])],
            hinted=[backlog.get(i, i) for i in d.get("hinted", [])],
        )
        for graph, stats in runs
        if graph == "analyze"
        for d in stats.get("drafts", [])
    ]


def run_fact(id: int, graph: str, stats: Mapping[str, Any]) -> RunFact:
    channels = stats.get("channels") or {}
    errors = [
        stats.get("stopped"),
        stats.get("error"),
        stats.get("backlog_error"),
        (stats.get("total") or {}).get("error"),
        *(c.get("error") for c in channels.values() if isinstance(c, Mapping)),
    ]
    failures = {k: v for k, v in stats.items() if k.endswith("failed") and isinstance(v, int) and v}
    failures |= {k: len(v) for k, v in stats.items() if k.endswith("failed") and isinstance(v, list) and v}
    step_errors = sum(int(s.get("errors", 0)) for s in stats.get("steps", []))
    if step_errors:
        failures["step_errors"] = step_errors
    return RunFact(
        id=id,
        graph=graph,
        error="; ".join(str(e) for e in errors if e) or None,
        failures=failures,
        llm_calls=llm_calls(stats),
    )


async def collect(
    api: httpx.AsyncClient,
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    record: RunRecord,
    golden: Snapshot | None,
) -> Facts:
    refs, backlog, under = await plane_refs(settings)
    async with sessions() as session:
        feedback = (
            (
                await session.execute(
                    select(
                        Feedback.id,
                        Feedback.channel,
                        Feedback.source_ref,
                        Feedback.account_id,
                        Account.segment,
                        Feedback.internal_author,
                        Feedback.kind,
                        Feedback.suspicious_instruction,
                        Feedback.processed_at,
                    )
                    .outerjoin(Account, Account.id == Feedback.account_id)
                    .order_by(Feedback.id)
                )
            )
            .tuples()
            .all()
        )
        members = (
            await session.execute(select(feedback_theme.c.theme_id, feedback_theme.c.feedback_id))
        ).all()
        themes = (await session.execute(select(Theme.id, Theme.label).order_by(Theme.id))).all()
        requests = (
            await session.execute(
                select(
                    CustomerRequest.id,
                    CustomerRequest.title,
                    CustomerRequest.kind,
                    CustomerRequest.theme_id,
                    CustomerRequest.backlog_match,
                ).order_by(CustomerRequest.id)
            )
        ).all()
        evidence = (await session.execute(select(Evidence.request_id, Evidence.feedback_id))).all()
        placed = await request_needs(session)
        needs_of: dict[int, list[NeedFacts]] = {}
        for fid, need_kind, resolution in (
            await session.execute(
                select(FeedbackNeed.feedback_id, FeedbackNeed.kind, FeedbackNeed.resolution)
            )
        ).tuples():
            needs_of.setdefault(fid, []).append(facts_of(need_kind, resolution))
        runs = (
            await session.execute(
                select(Run.id, Run.graph, Run.stats)
                .where(Run.started_at >= record.started_at)
                .order_by(Run.id)
            )
        ).all()
    spiking = {t["id"] for t in (await api.get("/themes")).json() if t["trend"]["spike"]}
    ranking = (await api.get("/prioritize")).json()
    triage = (await api.get("/triage")).json()
    world = load_world(settings.repo_dir / "seed" / "world")
    moscow = world.strategy.scoring.moscow
    held: dict[int, list[int]] = {}
    for theme_id, feedback_id in members:
        held.setdefault(theme_id, []).append(feedback_id)
    backing: dict[int, list[int]] = {}
    for request_id, feedback_id in evidence:
        backing.setdefault(request_id, []).append(feedback_id)
    own_kind = {i: cast(FeedbackKind | None, kind) for i, _, _, _, _, _, kind, _, _ in feedback}

    def kinds_in(request_id: int) -> dict[int, str]:
        """Each evidence feedback's kind in this request (`needs.evidence_kind`), as Reach and triage read
        it."""
        found = {
            f: evidence_kind(own_kind.get(f), placed.get((request_id, f), ()))
            for f in backing.get(request_id, [])
        }
        return {f: str(k) for f, k in found.items() if k is not None}

    return Facts(
        feedback=[
            FeedbackFact(
                id=i,
                dataset_id=dataset_id(str(channel), ref, refs),
                channel=str(channel),
                account_id=account,
                segment=None if segment is None else str(segment),
                internal_author=internal,
                kind=None if kind is None else str(kind),
                suspicious=bool(flag),
                processed=processed is not None,
                under=under.get(ref) if str(channel) == "comment" else None,
                need_kinds=[FEEDBACK_KIND_OF_NEED[k] for k in open_kinds(needs_of.get(i, ()))],
            )
            for i, channel, ref, account, segment, internal, kind, flag, processed in feedback
        ],
        themes=[
            ThemeFact(id=t, label=label, members=sorted(held.get(t, [])), spike=t in spiking)
            for t, label in themes
        ],
        requests=[
            RequestFact(
                id=r,
                title=title,
                kind=str(kind),
                theme_id=theme,
                evidence=sorted(backing.get(r, [])),
                checked=match is not None,
                matched=backlog.get(str((match or {}).get("work_item_id"))),
                kinds=kinds_in(r),
                **_shown(match, backlog),
            )
            for r, title, kind, theme, match in requests
        ],
        drafts=draft_facts(((graph, stats) for _, graph, stats in runs), backlog),
        triage=[
            TriageFact(
                request_id=b["request_id"],
                severity=b["severity"],
                blocking=b["blocking"]["met"],
            )
            for b in triage
        ],
        ranked=[
            RankedFact(
                request_id=x["request_id"],
                rank=x["rank"],
                title=x["title"],
                rice=x["rice"],
                impact=x["impact"]["level"],
                items=x["confidence"]["items"],
                effort=x["effort"]["points"],
                moscow=x["moscow"]["category"],
                flags=x["flags"],
                suspicious_excluded=[int(i) for i in x["suspicious_excluded"]],
            )
            for x in ranking["items"]
        ],
        not_ranked=[x["request_id"] for x in [*ranking["excluded"], *ranking["unscored"]]],
        capacity=ranking["capacity"],
        moscow_shares={"must": moscow.must, "should": moscow.should, "could": moscow.could},
        personas=[p.id for p in world.personas],
        runs=[run_fact(i, graph, stats) for i, graph, stats in runs],
        record=record,
        golden=golden,
        live=await snapshot(api),
    )


def clients() -> tuple[Settings, async_sessionmaker[AsyncSession], httpx.AsyncClient]:
    settings = get_settings()
    return (
        settings,
        get_sessionmaker(),
        httpx.AsyncClient(base_url=API, timeout=httpx.Timeout(600.0, connect=5.0)),
    )
