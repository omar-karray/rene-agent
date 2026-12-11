"""The PO's operations from a page, on the in-memory store: apply, undo, the refusal, the rows as they
are now.

The world is `tests/changes/test_ops_service.store()`: REQ-34 (needs 1, 2) and REQ-35 (need 3) in TH-12,
REQ-36 (need 4) in TH-13, an open need 5; need n reads feedback 100 + n.
"""

import asyncio
from typing import Any

import pytest

from app.changes.ops.base import OperationArgs
from app.changes.service import Changes, ChangeView, UndoRefused
from app.domain.changes import NeedState, OperationRefused, RequestState, ThemeState
from tests.changes.support.fakes import MemoryChangeStore


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def apply(memory: MemoryChangeStore, args: OperationArgs) -> ChangeView:
    return run(Changes(memory).apply_now(args))


def undo(memory: MemoryChangeStore, entry: ChangeView) -> ChangeView:
    return run(Changes(memory).undo(entry.id))


def refused(memory: MemoryChangeStore, args: OperationArgs) -> str:
    """The refusal's reason; nothing is logged."""
    logged = len(memory.entries)
    with pytest.raises(OperationRefused) as raised:
        apply(memory, args)
    assert len(memory.entries) == logged
    return raised.value.reason


def undo_refused(memory: MemoryChangeStore, entry: ChangeView) -> str:
    with pytest.raises(UndoRefused) as raised:
        undo(memory, entry)
    return raised.value.reason


def need(memory: MemoryChangeStore, need_id: int) -> NeedState | None:
    async def read() -> NeedState | None:
        async with memory.transaction() as tx:
            return await tx.need(need_id)

    return run(read())  # type: ignore[no-any-return]


def request(memory: MemoryChangeStore, request_id: int) -> RequestState | None:
    async def read() -> RequestState | None:
        async with memory.transaction() as tx:
            return await tx.request(request_id)

    return run(read())  # type: ignore[no-any-return]


def theme(memory: MemoryChangeStore, theme_id: int) -> ThemeState | None:
    async def read() -> ThemeState | None:
        async with memory.transaction() as tx:
            return await tx.theme(theme_id)

    return run(read())  # type: ignore[no-any-return]
