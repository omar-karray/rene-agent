"""What the bench's routes share: their dependencies (the tests override them), and the reads every route
starts with (a set, a session, a question: 404 when there is none).
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException

from app.bench.model import INTERRUPTED, SessionView
from app.bench.runner import BenchRunner
from app.bench.store import BenchStore, SqlBenchStore
from app.bench.target import BenchTarget
from app.bench.targets.plug import get_target
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.questiongen.store import SETS, QuestionSet, SetQuestion, read_set


def get_sets_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    """Where the question sets live (`evals/assistant/sets`): files, shared with the generator."""
    return settings.repo_dir / SETS


@lru_cache
def get_bench_runner() -> BenchRunner:
    return BenchRunner()


def get_bench_store() -> BenchStore:
    return SqlBenchStore(get_sessionmaker())


Store = Annotated[BenchStore, Depends(get_bench_store)]
Runner = Annotated[BenchRunner, Depends(get_bench_runner)]
SetsDir = Annotated[Path, Depends(get_sets_dir)]
Target = Annotated[BenchTarget, Depends(get_target)]


def set_or_404(directory: Path, set_id: str) -> QuestionSet:
    try:
        return read_set(directory, set_id)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=f"no question set {set_id!r}") from e


async def session_or_404(store: BenchStore, session_id: int) -> SessionView:
    if (found := await store.session(session_id)) is None:
        raise HTTPException(status_code=404, detail=f"no bench session {session_id}")
    return found


def question_or_404(qs: QuestionSet, question_id: str) -> SetQuestion:
    if (q := qs.question(question_id)) is None:
        raise HTTPException(status_code=404, detail=f"no question {question_id!r} in {qs.set}")
    return q


async def settled(store: BenchStore, runner: BenchRunner, session_id: int) -> None:
    """Rows a stopped API left `running` (no turn of this process follows them) written `failed`,
    `interrupted` (ADR-096), before a read."""
    await store.settle_orphans(session_id, runner.pending(session_id), INTERRUPTED)
