"""René's target built for a request, from the app's own dependencies (FastAPI): his chat's hub and context,
the lab's router (TC.30: a lab job may also choose the lab's models), his threads, the changes service that
takes a thread back (ADR-100), the golden rules' folder and the flagged texts. Each piece is its own
dependency, so a test overrides the one it fakes (the turns, the tidy-up, the facts).
"""

from dataclasses import replace
from pathlib import Path
from typing import Annotated

from fastapi import Depends

from app.assistant.checks.oracles import load_facts
from app.assistant.dependencies import Ctx, Threads, live_assistant_data
from app.assistant.hub import Hub
from app.bench.targets.rene.flagged import FlaggedTexts, SqlFlaggedTexts
from app.bench.targets.rene.golden import GOLDEN
from app.bench.targets.rene.recording import ThreadReader
from app.bench.targets.rene.target import FactsReader, ReneRecordings, ReneTarget, Withdraw
from app.bench.targets.rene.turns import LiveThreads, LiveTurns, RunReader, SqlRunReader
from app.changes.service import Changes
from app.changes.store import SqlChangeStore
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.platform.llm import get_lab_router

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
    """The live state, read-only, through the readers René's tools use: what a thread set is written on."""
    return lambda: load_facts(live_assistant_data())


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
    settings: SettingsDep,
) -> ReneTarget:
    return ReneTarget(
        turns=turns,
        llm=llm,
        withdraw=withdraw,
        golden=golden,
        flagged=flagged,
        recorder=ReneRecordings(threads=threads, facts=facts),
        repo=settings.repo_dir,
        allow_writes=settings.assistant_writes,
    )
