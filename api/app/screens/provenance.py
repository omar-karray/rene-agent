"""Who wrote it: the « IA » chip on what the model wrote (themes, requests, scores, stories, extraction).

`GeneratedBy` names the run that produced a text, its provider and model as the run recorded them, when it
ended, and the prompt files that wrote it. It is read from what is stored, never guessed: a row with no run
gets no provenance (`None`), and a prompt is named with its version only where its ref was stored with the
result (the INVEST verdict, the estimate); elsewhere by its file name alone, since the version in use when
the row was written is not kept (today's file may be newer).

The selection rules that are not a plain foreign key are pure functions here, tested offline:
- `drafting_run`: a story's text comes from the last `stories` run that ran the `draft` node for it (the first
  draft or a regenerate); a run that only approved, rejected or pushed it made no text.
- `extraction_provenance`: a feedback row keeps no run id, only `processed_at`, stamped with the demo clock
  (the v1 analysis, deleted in TC.39), while a run's times are the database's real clock (`app/db/runs.py`).
  With the real clock, the run whose window holds `processed_at` is the one; failing that, the last one
  started before. With a frozen `DEMO_NOW`, every row reads the same instant, so time cannot tell runs apart:
  the run is named only when one analysis ever extracted anything, else only the provider and model, when
  every candidate run shares them, else nothing.
"""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Run


class RunRow(BaseModel):
    """A `run` row as provenance reads it."""

    model_config = ConfigDict(frozen=True)

    id: int
    graph: str
    provider: str | None
    model: str | None
    started_at: datetime
    finished_at: datetime | None
    stats: dict[str, Any] = {}


class GeneratedBy(BaseModel):
    provider: str | None  # Run.provider: "local", "mistral", ...
    model: str | None  # Run.model, the full model id as stored
    run_id: int | None
    at: datetime | None  # the run's finished_at, else its started_at
    prompts: list[str]  # "name_themes", or a stored ref such as "invest_critic v2": never a guessed version


def generated_by(run: RunRow | None, prompts: Sequence[str]) -> GeneratedBy | None:
    """The provenance of a text written in `run`; None when there is no run to name."""
    if run is None:
        return None
    return GeneratedBy(
        provider=run.provider,
        model=run.model,
        run_id=run.id,
        at=run.finished_at or run.started_at,
        prompts=list(prompts),
    )


# ── Rules that are not a foreign key (pure) ─────────────────────────────────────────────────────────


def ran_node(run: RunRow, node: str) -> bool:
    """Whether the run's step log (`stats.steps`, `runtime/recorder.py`) shows `node` running at
    least once."""
    steps = run.stats.get("steps") or []
    return any(isinstance(s, dict) and s.get("node") == node and (s.get("runs") or 0) > 0 for s in steps)


def drafting_run(runs: Sequence[RunRow], story_id: int) -> RunRow | None:
    """The last `stories` run that drafted this story's current text (its first draft or a regenerate)."""
    drafts = [
        r
        for r in runs
        if r.graph == "stories" and r.stats.get("story_id") == story_id and ran_node(r, "draft")
    ]
    return max(drafts, key=lambda r: r.id, default=None)


EXTRACT_PROMPTS = ("read_feedback",)


def extraction_provenance(
    processed_at: datetime | None, runs: Sequence[RunRow], demo_now: datetime | None
) -> GeneratedBy | None:
    """The `analyze` run that extracted a feedback processed at `processed_at` (see the module doc)."""
    if processed_at is None:
        return None
    # A run that reports 0 extracted cannot be the one; a crashed run (no count) may have saved a chunk.
    candidates = [r for r in runs if r.graph == "analyze" and r.stats.get("extracted") != 0]
    if demo_now is not None and processed_at == demo_now:  # stamped by the frozen clock: time says nothing
        if len(candidates) == 1:
            return generated_by(candidates[0], EXTRACT_PROMPTS)
        pairs = {(r.provider, r.model) for r in candidates}
        if len(pairs) != 1:
            return None
        provider, model = pairs.pop()
        return GeneratedBy(
            provider=provider, model=model, run_id=None, at=None, prompts=list(EXTRACT_PROMPTS)
        )
    started = [r for r in candidates if r.started_at <= processed_at]
    holding = [r for r in started if r.finished_at is None or processed_at <= r.finished_at]
    run = max(holding or started, key=lambda r: (r.started_at, r.id), default=None)
    return generated_by(run, EXTRACT_PROMPTS)


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


def _row(run: Run) -> RunRow:
    return RunRow(
        id=run.id,
        graph=run.graph,
        provider=run.provider,
        model=run.model,
        started_at=run.started_at,
        finished_at=run.finished_at,
        stats=run.stats or {},
    )


async def select_runs(
    sessions: async_sessionmaker[AsyncSession], *where: ColumnElement[bool]
) -> list[RunRow]:
    """The runs matching every criterion, in id order: one query."""
    async with sessions() as session:
        rows = (await session.execute(select(Run).where(*where).order_by(Run.id))).scalars().all()
    return [_row(r) for r in rows]


async def load_runs(
    sessions: async_sessionmaker[AsyncSession], ids: Collection[int | None]
) -> dict[int, RunRow]:
    """The runs of these ids (None skipped), by id: one query, none when there is no id."""
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return {r.id: r for r in await select_runs(sessions, Run.id.in_(wanted))}
