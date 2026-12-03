"""Developer console, "Graphs & runs" (TC.3): the LangGraph graphs, what their runs did, what the data holds.

Read-only. Three views, for the owner to follow the pipeline while it is being built:
- `/console/graphs`: each compiled graph as LangGraph itself describes it (nodes, edges, Mermaid text), so
  the diagram can never drift from the code;
- `/console/runs`: the `run` table, newest first, with each run's `stats` (counts, and since TC.3 the time
  and model calls per node, recorded by `graphs/recorder.py`);
- `/console/data`: what the pipeline has produced so far: feedback per channel and kind, how much is read
  and embedded, the themes with their sizes.

Counts are computed by Postgres (hard rule 1). No customer text is returned: theme labels and summaries
are the model's own wording, never a quote.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, Query
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Feedback, Run, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.graphs import analyze, ingest

router = APIRouter(prefix="/console", tags=["console"])

# The graphs the console shows, in pipeline order, with one line on what each is for.
GRAPHS: Mapping[str, tuple[CompiledStateGraph[Any, Any, Any, Any], str]] = {
    "ingest": (
        ingest.GRAPH,
        "Collect the feedback from the four channels into the feedback table. No model call.",
    ),
    "analyze": (
        analyze.GRAPH,
        "Read each new feedback with the model, embed it, group the unthemed ones and name the groups.",
    ),
}
MAX_RUNS = 200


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
    drawable = graph.get_graph()
    return GraphView(
        name=name,
        summary=summary,
        nodes=[n for n in drawable.nodes if not n.startswith("__")],
        edges=[
            GraphEdge(source=e.source, target=e.target, conditional=e.conditional) for e in drawable.edges
        ],
        mermaid=drawable.draw_mermaid(),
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
    finished_at: datetime | None  # None: still running, or the process died mid-run
    seconds: float | None
    stats: dict[str, Any]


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
    by_kind: dict[str, int]  # processed feedback only
    in_themes: int  # distinct feedback linked to a theme
    themes: list[ThemeView]  # largest first


class ConsoleReader(Protocol):
    async def runs(self, limit: int) -> list[RunView]: ...
    async def data(self) -> DataView: ...


class SqlConsoleReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def runs(self, limit: int) -> list[RunView]:
        async with self._sessions() as session:
            rows = await session.scalars(select(Run).order_by(Run.id.desc()).limit(limit))
            return [
                RunView(
                    id=r.id,
                    graph=r.graph,
                    provider=r.provider,
                    model=r.model,
                    started_at=r.started_at,
                    finished_at=r.finished_at,
                    seconds=round((r.finished_at - r.started_at).total_seconds(), 2)
                    if r.finished_at
                    else None,
                    stats=r.stats,
                )
                for r in rows
            ]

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
            by_kind = await session.execute(
                select(Feedback.kind, func.count()).where(Feedback.kind.is_not(None)).group_by(Feedback.kind)
            )
            in_themes = await session.scalar(select(func.count(func.distinct(feedback_theme.c.feedback_id))))
            themes = await session.execute(
                select(Theme.id, Theme.label, Theme.summary, size)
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
                by_kind={str(k): n for k, n in by_kind.tuples()},
                in_themes=in_themes or 0,
                themes=[ThemeView(id=i, label=lb, summary=s, size=n) for i, lb, s, n in themes.tuples()],
            )


def get_console_reader() -> ConsoleReader:
    return SqlConsoleReader(get_sessionmaker())


Reader = Annotated[ConsoleReader, Depends(get_console_reader)]


@router.get("/runs")
async def runs(reader: Reader, limit: Annotated[int, Query(ge=1, le=MAX_RUNS)] = 30) -> list[RunView]:
    return await reader.runs(limit)


@router.get("/data")
async def data(reader: Reader) -> DataView:
    return await reader.data()
