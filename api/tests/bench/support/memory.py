"""The bench's tables in memory, on the same rules as `SqlBenchStore` (the core's `BenchStore` protocol)."""

import itertools
from collections.abc import Collection, Iterable, Sequence
from datetime import datetime, timedelta
from typing import Any

from app.bench.model import (
    AnswerView,
    Grading,
    KeptAnswer,
    NewAnswer,
    NewSession,
    Notes,
    NoteView,
    SessionView,
    edited_text,
)
from app.bench.store import NameTaken, RunCalls, SessionFilter
from app.bench.target import TurnResult
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.sets import T0


class MemoryBench:
    """`runs`: the run log the report quotes (a run missing from it is gone); `stats`: each run row's stats,
    joined to its answers as the SQL store joins them; `known_runs`: the run rows `keep_answers` finds."""

    def __init__(self) -> None:
        self.rows: dict[int, SessionView] = {}
        self.notes_: dict[tuple[int, str], NoteView] = {}
        self.answers_: dict[int, AnswerView] = {}
        self.runs: dict[int, RunCalls] = {}
        self.prompts: dict[str, str] = {}
        self.stats: dict[int, dict[str, Any]] = {}
        self.known_runs: set[int] = set()
        self._ids = itertools.count(1)
        self._ticks = itertools.count(1)

    def _now(self) -> datetime:
        return T0 + timedelta(seconds=next(self._ticks))

    def _touch(self, session_id: int) -> None:
        """As the SQL update does: nothing for a session that does not exist."""
        if session_id in self.rows:
            self.rows[session_id] = self.rows[session_id].model_copy(update={"updated_at": self._now()})

    def _view(self, s: SessionView) -> SessionView:
        return s.model_copy(update={"answers": sum(a.session_id == s.id for a in self.answers_.values())})

    def _joined(self, a: AnswerView) -> AnswerView:
        return a.model_copy(
            update={"run_stats": self.stats.get(a.run_id, {}) if a.run_id is not None else {}}
        )

    async def create_session(self, new: NewSession) -> SessionView:
        if await self.name_taken(new.name):
            raise NameTaken(new.name)
        at = self._now()
        row = SessionView(id=next(self._ids), **new.model_dump(), created_at=at, updated_at=at)
        self.rows[row.id] = row
        return row

    async def name_taken(self, name: str) -> bool:
        return any(s.name == name for s in self.rows.values())

    async def sessions(self, filters: SessionFilter) -> list[SessionView]:
        def kept(s: SessionView) -> bool:
            words = (filters.text or "").lower()
            return (
                (filters.set_id is None or s.set_id == filters.set_id)
                and (filters.provider is None or s.provider == filters.provider)
                and (filters.model is None or s.model == filters.model)
                and (not words or words in s.name.lower() or words in (s.description or "").lower())
            )

        found = [self._view(s) for s in self.rows.values() if kept(s)]
        return sorted(found, key=lambda s: (s.updated_at, s.id), reverse=True)

    async def session(self, session_id: int) -> SessionView | None:
        return self._view(self.rows[session_id]) if session_id in self.rows else None

    async def describe(self, session_id: int, name: str, description: str | None) -> SessionView | None:
        if session_id not in self.rows:
            return None
        if any(s.name == name and s.id != session_id for s in self.rows.values()):
            raise NameTaken(name)
        update = {"name": name, "description": description, "updated_at": self._now()}
        self.rows[session_id] = self.rows[session_id].model_copy(update=update)
        return await self.session(session_id)

    async def delete_session(self, session_id: int) -> bool:
        """As the foreign keys' cascade does: the notes and the answers go with the session."""
        if self.rows.pop(session_id, None) is None:
            return False
        self.notes_ = {k: v for k, v in self.notes_.items() if k[0] != session_id}
        self.answers_ = {k: v for k, v in self.answers_.items() if v.session_id != session_id}
        return True

    async def notes(self, session_id: int) -> list[NoteView]:
        return [n for (s, _), n in self.notes_.items() if s == session_id]

    async def save_notes(self, session_id: int, question_id: str, set_text: str, notes: Notes) -> NoteView:
        note = NoteView(
            question_id=question_id,
            text=edited_text(notes.text, set_text),
            expected=notes.expected,
            observation=notes.observation,
            updated_at=self._now(),
        )
        self.notes_[(session_id, question_id)] = note
        self._touch(session_id)
        return note

    async def answers(self, session_id: int) -> list[AnswerView]:
        mine = (self._joined(a) for a in self.answers_.values() if a.session_id == session_id)
        return sorted(mine, key=lambda a: (a.asked_at, a.id))

    async def answer(self, answer_id: int) -> AnswerView | None:
        found = self.answers_.get(answer_id)
        return None if found is None else self._joined(found)

    async def add_answer(self, new: NewAnswer) -> int:
        answer_id = next(self._ids)
        self.answers_[answer_id] = AnswerView(
            id=answer_id,
            **new.model_dump(),
            answer=None,
            refs=[],
            tools=[],
            seconds=None,
            input_tokens=None,
            output_tokens=None,
            asked_at=self._now(),
        )
        self._touch(new.session_id)
        return answer_id

    async def keep_answers(self, rows: Sequence[KeptAnswer]) -> int:
        """As the SQL store does: whole rows in their order, a run id it does not hold written as none."""
        for row in rows:
            answer_id = next(self._ids)
            values = row.model_dump() | {"run_id": row.run_id if row.run_id in self.known_runs else None}
            self.answers_[answer_id] = AnswerView(id=answer_id, **values, asked_at=self._now())
        if rows:
            self._touch(rows[0].session_id)
        return len(rows)

    async def finish_answer(self, answer_id: int, result: TurnResult) -> None:
        values = result.model_dump(exclude_none=True, exclude={"provider", "model"})
        values |= {k: v for k, v in (("provider", result.provider), ("model", result.model)) if v}
        self.answers_[answer_id] = self.answers_[answer_id].model_copy(update=values)

    async def grade(self, session_id: int, answer_id: int, grading: Grading) -> AnswerView | None:
        found = self.answers_.get(answer_id)
        if found is None or found.session_id != session_id:
            return None
        self.answers_[answer_id] = found.model_copy(update=grading.model_dump())
        self._touch(session_id)
        return await self.answer(answer_id)

    async def settle_orphans(self, session_id: int, pending: Collection[str], error: str) -> int:
        orphans = [
            a
            for a in self.answers_.values()
            if a.session_id == session_id and a.status == BenchStatus.RUNNING and a.question_id not in pending
        ]
        for a in orphans:
            update = {"status": BenchStatus.FAILED, "error": error, "error_kind": BenchErrorKind.INTERRUPTED}
            self.answers_[a.id] = a.model_copy(update=update)
        return len(orphans)

    async def calls(self, run_ids: Iterable[int]) -> tuple[dict[int, RunCalls], dict[str, str]]:
        return {i: self.runs[i] for i in set(run_ids) if i in self.runs}, dict(self.prompts)
