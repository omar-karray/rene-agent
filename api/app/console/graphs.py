"""Developer console, "Graphs & runs" (TC.3): the LangGraph graphs, what their runs did, what the data holds.

Read-only. Three views, for the owner to follow the pipeline while it is being built:
- `/console/graphs`: each compiled graph as LangGraph itself describes it (nodes, edges, Mermaid text), so
  the diagram can never drift from the code;
- `/console/runs`: the `run` table, newest first, with each run's `stats` (counts, and since TC.3 the time
  and model calls per node, recorded by `runtime/recorder.py`);
- `/console/data`: what the pipeline has produced so far: feedback per channel and kind, how much is read
  and embedded, the themes with their sizes;
- `/console/runs/{id}/calls` and `/console/system-prompts/{sha}`: the LLM call log (TC.4), every model call of
  a run as the provider received it and as it answered, with the prompt files it used (TC.8,
  `app/console/prompt_usage.py`), and the instructions text once per rendering. `?seq=83` reads one call by
  its number, the one a line of the live run view names (TC.10, `runtime/trace.py`).

Counts are computed by Postgres (hard rule 1). The call log is the one view that holds customer text (the
prompts as sent): it is read from our own database, by the owner, on a console that only listens on
127.0.0.1; it is never sent anywhere.
"""

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.graphs import pipeline as analysis
from app.analysis.guided import graph as guided
from app.analysis.need_reader import kind_rows
from app.assistant.graph.build import GRAPH as ASSISTANT_GRAPH
from app.bench.sets import generate as questiongen
from app.bugs import graph as bug_sheet
from app.changes import graph as changes
from app.changes.shown import theme_label
from app.console.prompt_usage import prompts_of_call
from app.db.models import Feedback, FeedbackNeed, LlmCall, LlmSystemPrompt, Run, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.ingest import graph as ingest
from app.prioritization.graphs import prioritize
from app.runtime.drawing import drawn
from app.seedgen import graph as seedgen
from app.stories.graphs import batch as story_batch
from app.stories.graphs import story

router = APIRouter(prefix="/console", tags=["console"])

# The graphs the console shows, in pipeline order, with one line on what each is for.
GRAPHS: Mapping[str, tuple[CompiledStateGraph[Any, Any, Any, Any], str]] = {
    "ingest": (
        ingest.GRAPH,
        "Collect the feedback from the four channels into the feedback table. No model call.",
    ),
    "analyze": (
        analysis.GRAPH,
        "Read each new feedback's needs with the model, ground them in the wiki, write them as requests "
        "matched to the backlog, then group the requests into themes the model names (analysis v2).",
    ),
    "prioritize": (
        prioritize.GRAPH,
        "Judge each new or changed feature's Impact with the model, score RICE in code, propose a MoSCoW "
        "ceiling, rank and place by capacity in code, explain the features in the horizon (TV.1).",
    ),
    "stories": (
        story.GRAPH,
        "Draft a user story, pause for the PO's review, and push it to Plane only once approved.",
    ),
    "draft_stories": (
        story_batch.GRAPH,
        "Draft the top N features of the plan, one `stories` thread each, waiting for the PO; code selects "
        "and skips (bug, story, backlog, rejected, in flight). No model call of its own.",
    ),
    "assistant": (
        ASSISTANT_GRAPH,
        "The PO's chat: pick one read tool per round (at most 4), then a streamed answer checked by code.",
    ),
    "changes": (
        changes.GRAPH,
        "A change René proposed in the chat: paused for the PO's decision, applied by code. No model call.",
    ),
    # Not one of René's graphs: the owner's feedback generator (TC.7, ADR-050), listed so its diagram and its
    # prompts show in the console like the others.
    "seedgen": (
        seedgen.GRAPH,
        "Dev tool, outside René: fictional Cadenza feedback drafted from the canon on the cloud model.",
    ),
    # Not one of René's graphs either: questions to evaluate René's chat, grounded in the live state.
    "questiongen": (
        questiongen.GRAPH,
        "Console tool: questions to evaluate René; code picks objects and expected facts, the model words.",
    ),
    # Rev 2 layer 4b (ADR-123): a bug's sheet, the bug's twin of `stories`.
    "bug_sheet": (
        bug_sheet.GRAPH,
        "Draft a bug's sheet from its reporters' exact words, pause for the PO's review, and send it to "
        "Plane only on the PO's click.",
    ),
    # Rev 2 (ADR-113, ADR-127): the PO's guided analysis, one feedback at a time in two steps (its needs,
    # then where each goes), listed so its model steps' prompts are named in the console's call log.
    guided.GRAPH_NAME: (
        guided.GRAPH,
        "The PO's guided analysis: each feedback read and grounded, its needs settled, then a route for each "
        "need chosen by code and explained by René, each step waiting for the PO.",
    ),
}
MAX_RUNS = 200
MAX_CALLS = 100  # per page of the call log


# ── graphs ───────────────────────────────────────────────────────────────────────


class GraphEdge(BaseModel):
    source: str
    target: str
    conditional: bool  # decided at run time by a routing function (dashed in the diagram)


class GraphView(BaseModel):
    name: str
    summary: str
    nodes: list[str]  # without LangGraph's __start__ / __end__ markers
    edges: list[GraphEdge]
    mermaid: str


def graph_view(name: str, graph: CompiledStateGraph[Any, Any, Any, Any], summary: str) -> GraphView:
    """A graph with its stages open (`runtime/drawing.py`): the steps the live trace names."""
    steps, edges, mermaid = drawn(graph)
    return GraphView(
        name=name,
        summary=summary,
        nodes=steps,
        edges=[GraphEdge(source=s, target=t, conditional=c) for s, t, c in sorted(edges)],
        mermaid=mermaid,
    )


@router.get("/graphs")
async def graphs() -> list[GraphView]:
    return [graph_view(name, graph, summary) for name, (graph, summary) in GRAPHS.items()]


# ── runs and data (Postgres, behind a protocol: the tests use a fake) ────────────


class RunView(BaseModel):
    id: int
    graph: str
    provider: str | None
    model: str | None
    started_at: datetime
    finished_at: datetime | None  # None: still running (a dead run is closed as interrupted, ADR-056)
    seconds: float | None
    stats: dict[str, Any]

    @classmethod
    def of(cls, run: Run) -> "RunView":
        """A `run` row as the console shows it: the runs table, and the Knowledge card's last rebuild."""
        seconds = (run.finished_at - run.started_at).total_seconds() if run.finished_at else None
        return cls(
            id=run.id,
            graph=run.graph,
            provider=run.provider,
            model=run.model,
            started_at=run.started_at,
            finished_at=run.finished_at,
            seconds=None if seconds is None else round(seconds, 2),
            stats=run.stats,
        )


class ThemeView(BaseModel):
    id: int
    label: str
    summary: str
    size: int  # feedback linked to the theme


class DataView(BaseModel):
    feedback: int
    processed: int  # read by the model (`processed_at` set)
    embedded: int
    flagged: int  # suspicious_instruction
    by_channel: dict[str, int]
    by_kind: dict[str, int]  # processed feedback, each under every kind it carries (v2: Flux's split)
    in_themes: int  # distinct feedback linked to a theme
    themes: list[ThemeView]  # largest first
    needs: int = 0  # analysis v2: needs read
    needs_by_resolution: dict[str, int] = {}  # what grounding found; "ungrounded": not checked yet


class CallView(BaseModel):
    id: int
    seq: int
    node: str
    model: str | None
    system_sha: str | None  # the instructions as rendered: `/console/system-prompts/{sha}`
    messages: list[dict[str, str]]
    response: str | None
    error: str | None
    input_tokens: int | None
    output_tokens: int | None
    seconds: float
    prompts: list[str] = []  # the prompt files it used (`prompt_usage.prompts_of_call`), set by the route


class CallsPage(BaseModel):
    graph: str | None = None  # the run's graph; None: no such run
    total: int  # calls matching the filter
    calls: list[CallView]  # in call order


class PromptView(BaseModel):
    sha: str
    text: str


class ConsoleReader(Protocol):
    async def runs(self, limit: int) -> list[RunView]: ...
    async def data(self) -> DataView: ...
    async def calls(
        self, run_id: int, node: str | None, seq: int | None, offset: int, limit: int
    ) -> CallsPage: ...
    async def prompt(self, sha: str) -> PromptView | None: ...


def need_counts(rows: Iterable[tuple[Any, int]]) -> dict[str, Any]:
    """The needs counted by grounding's verdict (`(resolution, count)` rows; NULL: `ungrounded`) and their
    total, for `DataView`."""
    found = {"ungrounded" if r is None else str(r): n for r, n in rows}
    return {"needs": sum(found.values()), "needs_by_resolution": dict(sorted(found.items()))}


class SqlConsoleReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def runs(self, limit: int) -> list[RunView]:
        async with self._sessions() as session:
            rows = await session.scalars(select(Run).order_by(Run.id.desc()).limit(limit))
            return [RunView.of(r) for r in rows]

    async def data(self) -> DataView:
        size = func.count(feedback_theme.c.feedback_id)
        async with self._sessions() as session:
            totals = (
                await session.execute(
                    select(
                        func.count(),
                        func.count(Feedback.processed_at),
                        func.count(Feedback.embedding),
                        func.count().filter(Feedback.suspicious_instruction.is_(True)),
                    )
                )
            ).one()
            by_channel = await session.execute(
                select(Feedback.channel, func.count()).group_by(Feedback.channel)
            )
            kinds = kind_rows([Feedback.kind.is_not(None)])  # a mixed feedback in both groups, as Flux
            by_kind = await session.execute(select(kinds.c.kind, func.count()).group_by(kinds.c.kind))
            by_resolution = await session.execute(
                select(FeedbackNeed.resolution, func.count()).group_by(FeedbackNeed.resolution)
            )
            in_themes = await session.scalar(select(func.count(func.distinct(feedback_theme.c.feedback_id))))
            themes = await session.execute(
                select(Theme.id, theme_label(), Theme.summary, size)
                .join(feedback_theme, feedback_theme.c.theme_id == Theme.id)
                .group_by(Theme.id)
                .order_by(size.desc(), Theme.id)
            )
            return DataView(
                feedback=totals[0],
                processed=totals[1],
                embedded=totals[2],
                flagged=totals[3],
                by_channel={str(c): n for c, n in by_channel.tuples()},
                by_kind={str(k): n for k, n in by_kind.tuples() if k is not None},
                in_themes=in_themes or 0,
                themes=[ThemeView(id=i, label=lb, summary=s, size=n) for i, lb, s, n in themes.tuples()],
                **need_counts(by_resolution.tuples()),
            )

    async def calls(
        self, run_id: int, node: str | None, seq: int | None, offset: int, limit: int
    ) -> CallsPage:
        where = [LlmCall.run_id == run_id]
        where += [LlmCall.node == node] if node else []
        where += [LlmCall.seq == seq] if seq is not None else []
        async with self._sessions() as session:
            graph = await session.scalar(select(Run.graph).where(Run.id == run_id))
            total = await session.scalar(select(func.count()).select_from(LlmCall).where(*where))
            rows = await session.scalars(
                select(LlmCall).where(*where).order_by(LlmCall.seq).offset(offset).limit(limit)
            )
            calls = [CallView.model_validate(r, from_attributes=True) for r in rows]
        return CallsPage(graph=graph, total=total or 0, calls=calls)

    async def prompt(self, sha: str) -> PromptView | None:
        async with self._sessions() as session:
            row = await session.get(LlmSystemPrompt, sha)
            return PromptView(sha=row.sha, text=row.text) if row else None


def get_console_reader() -> ConsoleReader:
    return SqlConsoleReader(get_sessionmaker())


Reader = Annotated[ConsoleReader, Depends(get_console_reader)]


@router.get("/runs")
async def runs(reader: Reader, limit: Annotated[int, Query(ge=1, le=MAX_RUNS)] = 30) -> list[RunView]:
    return await reader.runs(limit)


@router.get("/data")
async def data(reader: Reader) -> DataView:
    return await reader.data()


@router.get("/runs/{run_id}/calls")
async def calls(
    run_id: int,
    reader: Reader,
    node: str | None = None,
    seq: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=MAX_CALLS)] = 20,
) -> CallsPage:
    """A run's calls in call order, by node and pages; `seq`: the one call of that number (live run view)."""
    page = await reader.calls(run_id, node, seq, offset, limit)
    for call in page.calls:
        call.prompts = prompts_of_call(page.graph, call.node, call.messages)
    return page


@router.get("/system-prompts/{sha}")
async def system_prompt(sha: str, reader: Reader) -> PromptView:
    if (found := await reader.prompt(sha)) is None:
        raise HTTPException(status_code=404, detail="unknown prompt")
    return found
