"""Builds the chat API's live dependencies: the turn's context on the real stack, the run log, the threads.

The tests override `get_assistant_context` with a fake model and in-memory data.
"""

from dataclasses import replace
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import Depends

from app.activity.log import get_activity_log
from app.activity.scope import acting_user
from app.analysis.guided.routes import busy_now, get_analysis_factory, get_guided_context
from app.assistant.cleanup.port import CleanupPort
from app.assistant.graph.state import AssistantContext
from app.assistant.guided.port import SessionPort
from app.assistant.memory.budget import ContextBudget
from app.assistant.threads import SqlThreadStore, ThreadStore
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals, SqlAssistantData, StoriesDrafts
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.registry import TOOLSETS
from app.assistant.tools.writes.bug_sheet import ChatBugSheets
from app.backlog.routes import get_snapshot_cache
from app.bugs.context import BugsContext
from app.bugs.routes import get_bugs_context
from app.changes.graph import ChangesContext
from app.changes.routes import get_changes, get_changes_context
from app.changes.service import Changes
from app.changes.store import SqlChangeStore
from app.cleanup.facts import SqlBacklogReader
from app.cleanup.graph import CleanupContext, session_of
from app.console.assignments import live_router
from app.core.clock import now
from app.core.embeddings import get_embedder
from app.core.llm import LLMRouter
from app.core.settings import get_settings
from app.db.checkpointer import shared_checkpointer
from app.db.runs import finish_run, start_run
from app.db.session import get_sessionmaker
from app.platform.llm import Router
from app.prioritization.context import live_context
from app.prioritization.strategy import get_world
from app.retrieval.feedback_search import SqlFeedbackSearch
from app.retrieval.knowledge_search import RENE_LEAVES_OUT, KnowledgeSearch, SqlChunkQueries
from app.runtime.calls import SqlCallSink
from app.screens.catalog import SqlCatalogReader, get_scoring_rules
from app.screens.feedback import SqlFeedbackReader
from app.screens.requests import get_story_rows
from app.screens.triage import SqlTriageReader, get_triage_rules
from app.stories.context import StoriesContext
from app.stories.routes import get_stories_context


class SqlRuns:
    """The run log in Postgres: one `assistant` run row per turn, its stats written when the turn ends."""

    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        return await start_run(get_sessionmaker(), "assistant", provider, model, {"thread_id": thread_id})

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await finish_run(get_sessionmaker(), run_id, stats)


def turn_context(ctx: AssistantContext, tools: ToolSetName | None) -> AssistantContext:
    """The context a turn runs in: the message's tool set (the workbench's), else the global one; the turn
    writes it, with its revision, into its run row (`stats.toolset`, `stats.toolset_revision`, ADR-084)."""
    return ctx if tools is None else replace(ctx, toolset=TOOLSETS[tools])


def live_assistant_data() -> SqlAssistantData:
    """The tools' reads on the live stack, through the readers the screens use (the eval runner's too)."""
    sessions = get_sessionmaker()
    return SqlAssistantData(
        sessions=sessions,
        searcher=SqlFeedbackSearch(sessions, get_embedder),
        catalog=SqlCatalogReader(sessions),
        world=get_world(),
        # the plan is read by code, no model call: the router is the context's, never called here
        plans=live_context(get_settings(), live_router(), log_call=lambda line: None),
        changes=get_changes(),
        triage_reader=SqlTriageReader(sessions),
        feedback_reader=SqlFeedbackReader(sessions),
        scoring_rules=get_scoring_rules(),
        triage_rules=get_triage_rules(),
        story_rows=get_story_rows(),
        snapshot=get_snapshot_cache(),
        # the docs' legacy pages are left out of René's searches, not out of the index (ADR-073)
        knowledge=KnowledgeSearch(
            SqlChunkQueries(sessions), get_embedder, get_settings(), now, RENE_LEAVES_OUT
        ),
        settings=get_settings(),
        now=now,
    )


async def get_assistant_context(
    llm: Router,
    stories: Annotated[StoriesContext, Depends(get_stories_context)],
    changes: Annotated[ChangesContext, Depends(get_changes_context)],
    bugs: Annotated[BugsContext, Depends(get_bugs_context)],
) -> AssistantContext:
    """The context every turn of this request runs in: the model router, the tools on the live stack, the
    shared checkpointer, the run log, the global tool set and the context budget."""
    settings = get_settings()
    writes = settings.assistant_writes  # D7: René proposes changes only when on (ADR-063)
    return AssistantContext(
        router=llm,
        tools=ToolEnv(
            data=live_assistant_data(),
            drafts=StoriesDrafts(stories),
            changes=ChatProposals(changes) if writes else None,
            activity=get_activity_log(),  # the digest and `get_activity` (ADR-064)
            activity_zone=ZoneInfo(settings.demo_timezone),
            bug_sheets=ChatBugSheets(bugs),  # rev 2 layer 4b (LB.2): a bug's sheet on its card
        ),
        checkpointer=await shared_checkpointer(),
        runs=SqlRuns(),
        demo_now=now(),
        calls=SqlCallSink(get_sessionmaker()),
        writes=writes,
        toolset=TOOLSETS[settings.assistant_tools],  # ADR-068
        intent=settings.assistant_intent,  # René reads the PO's intent first (TC.36, ADR-106)
        # the settings' window: the fallback when the turn's model declares none (ADR-061, `run_turn`)
        budget=ContextBudget(window=settings.context_window),
        guided=live_guided(llm),  # « Analyser les retours » (TC.37): the Flux panel's session
        cleanup=live_cleanup() if writes else None,  # the guided cleanup (LT 5c): its cards are changes
    )


def live_cleanup() -> CleanupPort:
    """The guided cleanup as the chat drives it (LT 5c, rev 2 layer 4b): the signed-in person's own session
    (`acting_user`, carried into a chat turn's task), on the shared checkpointer, under the same rule against
    a step while another run rewrites the analysis."""

    async def opened() -> CleanupContext:
        sessions = get_sessionmaker()
        username = acting_user()
        return CleanupContext(
            changes=Changes(SqlChangeStore(sessions)),
            checkpointer=await shared_checkpointer(),
            backlog=SqlBacklogReader(sessions),
            clock=now,
            username=username,
            session=session_of(username),
        )

    return CleanupPort(opened, busy_now)


def live_guided(llm: LLMRouter) -> SessionPort:
    """The guided analysis as the chat drives it: the Flux routes' own context (built on the first step a turn
    takes, none on most turns) and their rule against a step while another run goes on."""
    return SessionPort(lambda: get_guided_context(llm, get_analysis_factory(get_settings())), busy_now)


Ctx = Annotated[AssistantContext, Depends(get_assistant_context)]


def get_thread_store() -> ThreadStore:
    """The thread list in Postgres (`chat_thread`)."""
    return SqlThreadStore(get_sessionmaker())


Threads = Annotated[ThreadStore, Depends(get_thread_store)]
