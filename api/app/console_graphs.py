"""Developer console, "Graphs & runs" (TC.3): the LangGraph graphs, what their runs did, what the data holds.

Read-only. Three views, for the owner to follow the pipeline while it is being built:
- `/console/graphs`: each compiled graph as LangGraph itself describes it (nodes, edges, Mermaid text), so
  the diagram can never drift from the code;
- `/console/runs`: the `run` table, newest first, with each run's `stats` (counts, and since TC.3 the time
  and model calls per node, recorded by `graphs/recorder.py`);
- `/console/data`: what the pipeline has produced so far: feedback per channel and kind, how much is read
  and embedded, the themes with their sizes;
- `/console/runs/{id}/calls` and `/console/system-prompts/{sha}`: the LLM call log (TC.4), every model call of
  a run as the provider received it and as it answered, with the prompt files it used (TC.8,
  `app/prompt_usage.py`), and the instructions text once per rendering. `?seq=83` reads one call by its
  number, the one a line of the live run view names (TC.10, `graphs/trace.py`).

Counts are computed by Postgres (hard rule 1). The call log is the one view that holds customer text (the
prompts as sent): it is read from our own database, by the owner, on a console that only listens on
127.0.0.1; it is never sent anywhere.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Feedback, LlmCall, LlmSystemPrompt, Run, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.graphs import analyze, assistant, ingest, prioritize, stories
from app.prompt_usage import prompts_of_call
from app.seedgen import graph as seedgen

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
    "prioritize": (
        prioritize.GRAPH,
        "Assess each request's Impact with the model, score RICE in code, propose MoSCoW, explain the rank.",
    ),
    "stories": (
        stories.GRAPH,
        "Draft a user story, pause for the PO's review, and push it to Plane only once approved.",
    ),
    "assistant": (
        assistant.GRAPH,
        "The PO's chat: pick one read tool per round (at most 4), then a streamed answer checked by code.",
    ),
    # Not one of René's graphs: the owner's feedback generator (TC.7, ADR-050), listed so its diagram and its
    # prompts show in the console like the others.
    "seedgen": (
        seedgen.GRAPH,
        "Dev tool, outside René: fictional Cadenza feedback drafted from the canon on the cloud model.",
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
    by_kind: dict[str, int]  # processed feedback only
    in_themes: int  # distinct feedback linked to a theme
    themes: list[ThemeView]  # largest first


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
