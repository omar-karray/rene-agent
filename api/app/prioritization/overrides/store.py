"""What the plan reads of the PO's overrides in Postgres (V3), behind a Protocol the tests fake
(`tests/prioritization/support/fakes.py`).

Read only. The overrides are **written** by one path, the change log's `reprioritize` operation
(`app/changes/ops/reprioritize.py`, through `changes.service.Changes`): the PO row and its `change_log` entry
in one transaction, with `change.applied` (or `change.undone`) staged in it (ADR-064). The screen
(`POST /changes`), René's accepted proposals (`Changes.decide`) and undo (`POST /changes/{id}/undo`) all go
through it, so there is no second write path to keep in step.

- `current`: a request's override is its latest PO `score` row (`source = po`), as in v1; an empty one (every
  field None: an undo back to « nothing overridden ») is left out.
- `waiting`: the reprioritize proposals René made that wait for the PO, newest per request (the violet dot).
"""

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ChangeOperation, ChangeProposal, ProposalStatus, Score, ScoreSource
from app.domain.keys import parse_key
from app.prioritization.overrides.model import Override


class OverrideStore(Protocol):
    async def current(self) -> dict[int, Override]:
        """Every request's current override (its latest PO row), empty ones left out."""
        ...

    async def waiting(self) -> dict[int, int]:
        """Per request, the newest `reprioritize` proposal still waiting for the PO."""
        ...


def waiting_of(rows: list[tuple[int, list[str]]]) -> dict[int, int]:
    """(proposal id, targets) rows → request id → its newest waiting proposal. Pure."""
    found: dict[int, int] = {}
    for proposal_id, targets in sorted(rows):
        for target in targets:
            parsed = parse_key(target)
            if parsed is not None and parsed.type == "request":
                found[parsed.id] = proposal_id  # ascending ids: the newest wins
    return dict(sorted(found.items()))


class SqlOverrideStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def current(self) -> dict[int, Override]:
        query = (
            select(Score.request_id, Score.details)
            .where(Score.source == ScoreSource.PO)
            .order_by(Score.request_id, Score.created_at.desc(), Score.id.desc())
            .distinct(Score.request_id)  # Postgres DISTINCT ON: the latest PO row per request
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        overrides = {request_id: Override.model_validate(details or {}) for request_id, details in rows}
        return {request_id: o for request_id, o in overrides.items() if not o.empty}

    async def waiting(self) -> dict[int, int]:
        query = select(ChangeProposal.id, ChangeProposal.targets).where(
            ChangeProposal.operation == ChangeOperation.REPRIORITIZE,
            ChangeProposal.status == ProposalStatus.WAITING,
        )
        async with self._sessions() as session:
            rows = [(i, list(targets)) for i, targets in (await session.execute(query)).tuples().all()]
        return waiting_of(rows)
