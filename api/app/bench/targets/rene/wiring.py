"""René's target built for a request, from the app's own dependencies (FastAPI): his chat's hub and context,
the lab's router (TC.30: a lab job may also choose the lab's models), his threads, the changes service that
takes a thread back (ADR-100), the golden rules' folder, the flagged texts, and what his generated questions
are about (the facts, the console's choice of writer, the pipeline runs a set waits for). Each piece is its
own dependency, so a test overrides the one it fakes (the turns, the tidy-up, the facts, the runs).
"""

from dataclasses import replace
from pathlib import Path
from typing import Annotated

from fastapi import Depends

from app.assistant.checks.oracles import load_facts
from app.assistant.dependencies import Ctx, Threads, live_assistant_data
from app.assistant.hub import Hub
from app.bench.sets.generate import GRAPH_NAME
from app.bench.targets.rene.flagged import FlaggedTexts, SqlFlaggedTexts
from app.bench.targets.rene.generator import FactsReader, ReneSubjects
from app.bench.targets.rene.golden import GOLDEN
from app.bench.targets.rene.recording import ThreadReader
from app.bench.targets.rene.target import ReneRecordings, ReneTarget, Withdraw
from app.bench.targets.rene.turns import LiveThreads, LiveTurns, RunReader, SqlRunReader
from app.changes.service import Changes
from app.changes.store import SqlChangeStore
from app.console.models import AssignmentStore, chosen_model, get_assignment_store
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.platform.llm import get_lab_router
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_reset_runner,
)

LabRouter = Annotated[LLMRouter, Depends(get_lab_router)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_run_reader() -> RunReader:
    return SqlRunReader(get_sessionmaker())


def get_rene_turns(
    hub: Hub, ctx: Ctx, llm: LabRouter, threads: Threads, runs: Annotated[RunReader, Depends(get_run_reader)]
) -> LiveTurns:
    # A lab job (TC.30): its turns run on the lab's router, which may also choose the lab's models
    return LiveTurns(hub=hub, ctx=replace(ctx, router=llm), llm=llm, threads=threads, runs=runs)


def get_withdraw() -> Withdraw:
    """Takes a bench thread back when it ends (ADR-100): its changes undone, proposals closed."""
    return Changes(SqlChangeStore(get_sessionmaker())).withdraw_thread


def get_golden_dir(settings: SettingsDep) -> Path:
    return settings.repo_dir / GOLDEN


def get_flagged_texts() -> FlaggedTexts:
    return SqlFlaggedTexts(get_sessionmaker())


def get_facts_reader() -> FactsReader:
    """The live state, read-only, through the readers René's tools use: what a generated set and a thread
    set are written on."""
    return lambda: load_facts(live_assistant_data())


def get_pipeline_runners() -> list[GraphRunner]:
    """The runs that change the state a set reads: a set waits for them."""
    return [get_ingest_runner(), get_analysis_runner(), get_prioritize_runner(), get_reset_runner()]


def get_rene_subjects(
    llm: LabRouter,  # a lab job (TC.30)
    store: Annotated[AssignmentStore, Depends(get_assignment_store)],
    facts: Annotated[FactsReader, Depends(get_facts_reader)],
    runners: Annotated[list[GraphRunner], Depends(get_pipeline_runners)],
) -> ReneSubjects:
    """What René's generated questions are about; the console's writer choice is read when a set starts."""

    async def chosen() -> str | None:  # Settings → Models, `questiongen` (a Mistral model), or None
        return await chosen_model(store, GRAPH_NAME)

    return ReneSubjects(facts=facts, llm=llm, chosen=chosen, runners=runners)


def get_thread_reader(hub: Hub, ctx: Ctx, threads: Threads) -> ThreadReader:
    return LiveThreads(hub=hub, ctx=ctx, threads=threads, sessions=get_sessionmaker())


def get_rene_target(
    turns: Annotated[LiveTurns, Depends(get_rene_turns)],
    llm: LabRouter,
    withdraw: Annotated[Withdraw, Depends(get_withdraw)],
    golden: Annotated[Path, Depends(get_golden_dir)],
    flagged: Annotated[FlaggedTexts, Depends(get_flagged_texts)],
    threads: Annotated[ThreadReader, Depends(get_thread_reader)],
    facts: Annotated[FactsReader, Depends(get_facts_reader)],
    subjects: Annotated[ReneSubjects, Depends(get_rene_subjects)],
    settings: SettingsDep,
) -> ReneTarget:
    return ReneTarget(
        turns=turns,
        llm=llm,
        withdraw=withdraw,
        golden=golden,
        flagged=flagged,
        recorder=ReneRecordings(threads=threads, facts=facts),
        generator=subjects,
        repo=settings.repo_dir,
        allow_writes=settings.assistant_writes,
    )
