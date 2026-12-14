"""A request (« Demande », table `request`) as its own page reads it (TU.3): `GET /requests/{id}[?lens=]`.

The product reads one chain, Feedback > Theme > Request > Story > Plane. This route answers a request with
every neighbour its page links to, each by id (rule 5):
- what it is: the fields of its row in `GET /requests` (title, description, kind `feature` | `bug`, status,
  evidence count, the run that wrote it as `generated_by`);
- its theme (id, label), or null for a residual need: a single voice no theme gathered (ADR-037);
- its backlog match: the Plane work item the backlog check matched, with its reference and page
  (`app/backlog/work_items.py`), or null for a new need;
- its priority, one of three by kind, never two: a feature in the plan (its item exactly as `GET /prioritize`
  shows it under the same lens), a feature not in the plan and why, or a bug triaged (its severity S1-S3 and
  the facts behind it exactly as `GET /triage` shows them, and its row in the plan's « Bugs » lane as
  Priorisation shows it; a bug is never ranked by RICE, signal #9);
- its stories, newest first, each with its status and, once pushed, its work item;
- its needs (analysis v2, ADR-057): each need of a customer it groups, with its feedback id, kind, statement
  (René's words), quotes, module and what grounding found (`resolution`, the cited wiki sections, the reason:
  ADR-059); empty for a request made before v2. A request groups needs, a feedback may back several requests:
  the needs say which part of a feedback this request answers.

The evidence itself, row by row with its quotes, is `GET /requests/{id}/evidence` (`app/screens/evidence.py`).

The assembly is `build_request_detail`, shared with René's chat (`get_object("request:N")`, TU.4 lane A1), so
the page and the chat read one request the same way; each caller maps an unknown lens its own way (422 here, a
French refusal in the chat).

Every fact comes from the reader or the builder that already serves another screen: the catalog reader
(`/themes`, `/requests`), `prioritization.ranking.plan_view` (`/prioritize`), `screens.triage.build_triage`
(`/triage`), the stories store (`/stories`), the backlog snapshot (`/feed`). One source per fact, so this
page cannot disagree with Insights, Priorisation or Stories. No model is called (rule 1) and no customer text
is returned here.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Annotated, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.analysis.views import NeedView
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import SnapshotCache
from app.backlog.work_items import WorkItemLink, matched_work_item, snapshot_refs, work_item_link
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.domain.vocabulary import WrittenBy
from app.prioritization import ranking as plan_ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.routes import Context, Lens
from app.prioritization.rules.triage import TriageRules
from app.prioritization.views import BugItem, FeatureItem, PlanView
from app.screens.catalog import CatalogReader, Now, RequestRow, RequestView, get_catalog_reader, request_view
from app.screens.feedback import ThemeLink
from app.screens.triage import (
    BugRow,
    TriageReader,
    TriageView,
    build_triage,
    get_triage_reader,
    get_triage_rules,
)
from app.stories.store import SqlStoriesStore, Status, StoryRow

router = APIRouter(tags=["requests"])

# Why a feature is not in the plan: the plan's own reasons (`PlanView.unscored`), plus `no_evidence` for a
# request the plan does not list at all (no need to show).
UnrankedReason = Literal["no_scorable_evidence", "not_judged", "judging_failed", "no_evidence"]


class StoryRows(Protocol):
    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]: ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class RankedPriority(BaseModel):
    state: Literal["ranked"] = "ranked"
    lens: str | None  # the lens it was planned under; None: the plain count
    out_of: int  # features in the plan under that lens
    item: FeatureItem  # as `GET /prioritize` shows it: position, RICE rank, factors, MoSCoW, rationale


class UnrankedPriority(BaseModel):
    state: Literal["unranked"] = "unranked"
    reason: UnrankedReason


class TriagedPriority(BaseModel):
    state: Literal["triaged"] = "triaged"
    triage: TriageView  # as `GET /triage` shows it: severity S1-S3, both criteria, the report ids
    lane: BugItem | None = None  # its row in the plan's « Bugs » lane (TV.1); None: not in the lane


Priority = Annotated[RankedPriority | UnrankedPriority | TriagedPriority, Field(discriminator="state")]


class StoryLink(BaseModel):
    story_id: int
    title: str  # the story's title, as drafted or as the PO approved it
    status: Status
    plane: WorkItemLink | None  # the work item it was pushed as; None: not pushed
    title_by: WrittenBy | None = None  # « po » while the PO's title edit stands (`stories/written_by.py`)


class RequestDetail(RequestView):
    """A request's row in `GET /requests`, with its neighbours in the chain."""

    theme: ThemeLink | None  # None: a residual need, in no theme
    backlog_match: WorkItemLink | None  # the Plane work item the backlog check matched; None: a new need
    priority: Priority
    stories: list[StoryLink]  # newest first
    # The needs it groups (v2), by feedback then position, each with its grounding.
    needs: list[NeedView] = Field(default_factory=list)


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def feature_priority(plan: PlanView, request_id: int) -> RankedPriority | UnrankedPriority:
    """Where a feature stands in this plan: its item, or why it has none."""
    for item in plan.features:
        if item.request_id == request_id:
            return RankedPriority(lens=plan.lens, out_of=len(plan.features), item=item)
    for left in plan.unscored:
        if left.request_id == request_id:
            return UnrankedPriority.model_validate({"reason": left.reason})
    return UnrankedPriority(reason="no_evidence")


def story_links(rows: list[StoryRow], refs: dict[str, str], settings: Settings) -> list[StoryLink]:
    return [
        StoryLink(
            story_id=row.id,
            title=row.title,
            status=row.status,
            title_by=row.title_by,
            plane=None
            if row.plane_issue_id is None
            else work_item_link(row.plane_issue_id, refs.get(row.plane_issue_id), settings),
        )
        for row in rows
    ]


# ── Route ───────────────────────────────────────────────────────────────────────────────────────────


def get_story_rows() -> StoryRows:
    """The stories store alone: listing rows needs neither the graph nor its checkpointer."""
    return SqlStoriesStore(get_sessionmaker())


Catalog = Annotated[CatalogReader, Depends(get_catalog_reader)]
Reports = Annotated[TriageReader, Depends(get_triage_reader)]  # the bug reports triage reads
Thresholds = Annotated[TriageRules, Depends(get_triage_rules)]  # the PO's triage thresholds
Stories = Annotated[StoryRows, Depends(get_story_rows)]
Cache = Annotated[SnapshotCache, Depends(get_snapshot_cache)]
AppSettings = Annotated[Settings, Depends(get_settings)]


# ── Assembly on the readers (shared with the chat) ──────────────────────────────────────────────────


@dataclass(frozen=True)
class RequestSources:
    """What a request's page is read from: the readers of the screens it shares its facts with."""

    catalog: CatalogReader
    plan: Callable[[str | None], Awaitable[PlanView]]  # the plan under a lens; the caller maps a bad lens
    reports: TriageReader
    thresholds: TriageRules
    stories: StoryRows
    cache: SnapshotCache
    settings: Settings


async def _priority(row: RequestRow, sources: RequestSources, lens: str | None, at: datetime) -> Priority:
    """A bug's triage, built from its own reports only, with its row in the plan's bug lane (the lane is the
    same under every lens); a feature's place in the plan under `lens`."""
    if row.kind == "bug":
        mine = [r for r in await sources.reports.reports() if r.request_id == row.id]
        bug = BugRow(id=row.id, title=row.title, theme_id=row.theme_id)
        (view,) = build_triage([bug], mine, sources.thresholds, at)
        lane = next((b for b in (await sources.plan(None)).bugs if b.request_id == row.id), None)
        return TriagedPriority(triage=view, lane=lane)
    return feature_priority(await sources.plan(lens), row.id)


async def build_request_detail(
    sources: RequestSources, request_id: int, lens: str | None, at: datetime
) -> RequestDetail | None:
    """One request with its theme, its backlog match, its rank or its severity, and its stories; None when it
    does not exist. An unknown lens fails as `sources.plan` fails, for a feature only (bugs: no rank)."""
    catalog, settings = sources.catalog, sources.settings
    row = next((f for f in await catalog.requests() if f.id == request_id), None)
    if row is None:
        return None
    theme = next((t for t in await catalog.themes() if t.id == row.theme_id), None)
    priority = await _priority(row, sources, lens, at)
    rows = await sources.stories.list_stories(request_id=row.id)
    refs = await snapshot_refs(sources.cache, {s.plane_issue_id for s in rows if s.plane_issue_id})
    listed = request_view(row, await catalog.runs({row.first_run_id}))
    return RequestDetail(
        **dict(listed),
        theme=None if theme is None else ThemeLink(id=theme.id, label=theme.label),
        backlog_match=matched_work_item(row.backlog_match, settings),
        priority=priority,
        stories=story_links(rows, refs, settings),
        needs=await catalog.needs_of_request(row.id),
    )


async def plan_or_422(context: PrioritizationContext, lens: str | None) -> PlanView:
    """The plan under `lens`; an unknown lens is the caller's mistake (422)."""
    try:
        return await plan_ranking.plan_view(context, lens)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/requests/{request_id}")
async def get_request(
    request_id: int,
    catalog: Catalog,
    context: Context,
    reports: Reports,
    thresholds: Thresholds,
    at: Now,
    stories: Stories,
    cache: Cache,
    settings: AppSettings,
    lens: Lens = None,
) -> RequestDetail:
    """One request with its theme, its backlog match, its rank or its severity, and its stories."""
    readers = RequestSources(
        catalog, partial(plan_or_422, context), reports, thresholds, stories, cache, settings
    )
    detail = await build_request_detail(readers, request_id, lens, at)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"request {request_id} does not exist")
    return detail
