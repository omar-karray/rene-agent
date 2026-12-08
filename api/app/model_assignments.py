"""The model chosen per graph in the console (René v2 P2, ADR-062): the `model_assignment` table.

One row per graph the admin set; a graph without one uses the environment default (`LLM_PROVIDER`). A row
names a provider and, optionally, one of its allowed models (TC.14: `mistral-small-…`); `model` NULL is the
model the environment configures for that provider, so a row written before TC.14 reads as before. The router
reads a graph's row when that graph's run starts (`LLMRouter.for_graph`), so a change applies to the next run;
the console writes it (`console_models.py`). `live_router` is the router of every process that runs graphs on
the live data: the API, and the `python -m` entry points `make` runs in copilot-api.

A choice stages `settings.changed` in its transaction (ADR-064): who changed which graph's model, to what.
"""

from collections.abc import Callable

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql import func

from app.activity.log import stage
from app.core.llm import LLMRouter, ModelChoice
from app.db.models import AssignedProvider, ModelAssignment
from app.db.session import get_sessionmaker
from app.domain.activity import NewEvent


class SqlAssignments:
    """`model_assignment` in Postgres. The sessions are taken at the first read, not when the router is built:
    an API whose database is not configured still starts (and its checks say so)."""

    def __init__(self, sessions: Callable[[], async_sessionmaker[AsyncSession]] = get_sessionmaker) -> None:
        self._sessions = sessions

    async def choice_of(self, graph: str) -> ModelChoice | None:
        async with self._sessions()() as session:
            row = await session.get(ModelAssignment, graph)
        return None if row is None else ModelChoice(row.provider.value, row.model)

    async def all(self) -> dict[str, ModelChoice]:
        async with self._sessions()() as session:
            rows = (await session.scalars(select(ModelAssignment))).all()
        return {row.graph: ModelChoice(row.provider.value, row.model) for row in rows}

    async def assign(self, graph: str, choice: ModelChoice | None) -> None:
        """Set `graph`'s provider and model (None: the provider's default); `choice` None puts the graph back
        on the environment default (the row is deleted). The caller checked the model against the list."""
        async with self._sessions()() as session, session.begin():
            await stage(session, model_event(graph, choice))
            if choice is None:
                await session.execute(delete(ModelAssignment).where(ModelAssignment.graph == graph))
                return
            row = insert(ModelAssignment).values(
                graph=graph, provider=AssignedProvider(choice.provider), model=choice.model
            )
            await session.execute(
                row.on_conflict_do_update(
                    index_elements=[ModelAssignment.graph],
                    set_={
                        "provider": row.excluded.provider,
                        "model": row.excluded.model,
                        "updated_at": func.now(),
                    },
                )
            )


def model_event(graph: str, choice: ModelChoice | None) -> NewEvent:
    """`settings.changed` for a graph's model; `provider` None: back to the environment default."""
    data = {
        "setting": "model",
        "graph": graph,
        "provider": None if choice is None else choice.provider,
        "model": None if choice is None else choice.model,
    }
    return NewEvent("settings.changed", "po", data=data)


def live_router() -> LLMRouter:
    """The router of a process that runs graphs on the live data: environment providers, console choices."""
    return LLMRouter(assignments=SqlAssignments())
