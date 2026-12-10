"""The bench's records in Postgres (`bench_session`, `bench_question`, `bench_answer`; migration 0027) and the
run's model calls the report and the trace quote. The tests use a store in memory on the same protocol.

Every change that touches a session moves its `updated_at`, so the list shows the latest worked on first.
Deleting a session deletes its notes and answers by the foreign keys' cascade, never a run: the runs and their
model calls belong to the console's history. A session's name is unique (the column says so): a name already
taken is `NameTaken`, never a silent rename.

An answer reads its run row's `stats` joined (`run_stats`), whole and unread here: they are the target's facts
(René's tool set, refused attempts, focus…), read by its adapter. The core never names a key of them.
"""

from collections.abc import Collection, Iterable, Sequence
from typing import Any, Protocol, cast

from pydantic import BaseModel
from sqlalchemy import CursorResult, Select, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
from app.bench.target import TurnResult
from app.db.models import (
    BenchAnswer,
    BenchErrorKind,
    BenchQuestion,
    BenchSession,
    BenchStatus,
    LlmCall,
    LlmSystemPrompt,
    Run,
)


class NameTaken(ValueError):
    """Another session already holds this name."""

    def __init__(self, name: str) -> None:
        super().__init__(f"the name {name!r} is taken by another session: choose another")
        self.name = name


class SessionFilter(BaseModel):
    """`GET /sessions`' filters, each optional: the set, the provider, the model, words in the name or the
    description."""

    set_id: str | None = None
    provider: str | None = None
    model: str | None = None
    text: str | None = None


class CallRecord(BaseModel):
    """One model call of an answer's run (`llm_call`), as the provider received it and answered."""

    seq: int
    node: str
    model: str | None
    system_sha: str | None
    messages: list[dict[str, str]]
    response: str | None
    error: str | None
    input_tokens: int | None
    output_tokens: int | None
    seconds: float


class RunCalls(BaseModel):
    """An answer's run as the report quotes it. `erased`: its thread was deleted since, the calls' texts are
    empty (their numbers stay)."""

    run_id: int
    erased: bool
    calls: list[CallRecord]


class BenchStore(Protocol):
    async def create_session(self, new: NewSession) -> SessionView:
        """Writes the session; raises `NameTaken`."""
        ...

    async def name_taken(self, name: str) -> bool: ...
    async def sessions(self, filters: SessionFilter) -> list[SessionView]:
        """The sessions the filters keep, the latest worked on first."""
        ...

    async def session(self, session_id: int) -> SessionView | None: ...
    async def describe(self, session_id: int, name: str, description: str | None) -> SessionView | None:
        """A new name and description; raises `NameTaken`; None for no such session."""
        ...

    async def delete_session(self, session_id: int) -> bool:
        """Deletes the session, its notes and its answers (cascade); False when there was none."""
        ...

    async def notes(self, session_id: int) -> list[NoteView]: ...
    async def save_notes(
        self, session_id: int, question_id: str, set_text: str, notes: Notes
    ) -> NoteView: ...
    async def answers(self, session_id: int) -> list[AnswerView]: ...
    async def answer(self, answer_id: int) -> AnswerView | None: ...
    async def add_answer(self, new: NewAnswer) -> int: ...
    async def keep_answers(self, rows: Sequence[KeptAnswer]) -> int:
        """Writes whole rows at once (a thread set's recording), in order; a run id the database no longer
        holds is written as none. Returns how many."""
        ...

    async def finish_answer(self, answer_id: int, result: TurnResult) -> None: ...
    async def grade(self, session_id: int, answer_id: int, grading: Grading) -> AnswerView | None: ...
    async def settle_orphans(self, session_id: int, pending: Collection[str], error: str) -> int:
        """Answers left `running` that no turn of this process follows (`pending`: its question ids), written
        `failed` with `error`, kind `interrupted` (ADR-096). Returns how many."""
        ...

    async def calls(self, run_ids: Iterable[int]) -> tuple[dict[int, RunCalls], dict[str, str]]:
        """The runs that still exist, with their model calls; and the instructions texts by sha."""
        ...


def answers_query(*where: Any) -> Select[Any]:
    """Answers with their run's stats, in the order they were asked."""
    return (
        select(BenchAnswer, Run.stats)
        .outerjoin(Run, Run.id == BenchAnswer.run_id)
        .where(*where)
        .order_by(BenchAnswer.asked_at, BenchAnswer.id)
    )


def _answer(row: BenchAnswer, stats: Any = None) -> AnswerView:
    view = AnswerView.model_validate(row, from_attributes=True)
    return view.model_copy(update={"run_stats": stats if isinstance(stats, dict) else {}})


def _count(result: Any) -> int:
    return int(cast(CursorResult[Any], result).rowcount)


def _touch(session_id: int) -> Any:
    return update(BenchSession).where(BenchSession.id == session_id).values(updated_at=func.now())


def _taken(e: IntegrityError) -> bool:
    return "uq_bench_session_name" in str(e.orig)


class SqlBenchStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def _views(self, session: AsyncSession, *where: Any) -> list[SessionView]:
        answers = (
            select(BenchAnswer.session_id, func.count().label("n"))
            .group_by(BenchAnswer.session_id)
            .subquery()
        )
        rows = await session.execute(
            select(BenchSession, func.coalesce(answers.c.n, 0))
            .outerjoin(answers, answers.c.session_id == BenchSession.id)
            .where(*where)
            .order_by(BenchSession.updated_at.desc(), BenchSession.id.desc())
        )
        return [
            SessionView.model_validate(s, from_attributes=True).model_copy(update={"answers": n})
            for s, n in rows.tuples()
        ]

    async def create_session(self, new: NewSession) -> SessionView:
        try:
            async with self._sessions() as session, session.begin():
                row = BenchSession(**new.model_dump())
                session.add(row)
                await session.flush()
                await session.refresh(row)
                return SessionView.model_validate(row, from_attributes=True)
        except IntegrityError as e:
            if _taken(e):
                raise NameTaken(new.name) from e
            raise

    async def name_taken(self, name: str) -> bool:
        async with self._sessions() as session:
            return await session.scalar(select(BenchSession.id).where(BenchSession.name == name)) is not None

    async def sessions(self, filters: SessionFilter) -> list[SessionView]:
        where: list[Any] = []
        if filters.set_id:
            where.append(BenchSession.set_id == filters.set_id)
        if filters.provider:
            where.append(BenchSession.provider == filters.provider)
        if filters.model:
            where.append(BenchSession.model == filters.model)
        if filters.text:
            words = f"%{filters.text}%"
            where.append(or_(BenchSession.name.ilike(words), BenchSession.description.ilike(words)))
        async with self._sessions() as session:
            return await self._views(session, *where)

    async def session(self, session_id: int) -> SessionView | None:
        async with self._sessions() as session:
            found = await self._views(session, BenchSession.id == session_id)
        return found[0] if found else None

    async def describe(self, session_id: int, name: str, description: str | None) -> SessionView | None:
        try:
            async with self._sessions() as session, session.begin():
                changed = await session.execute(
                    update(BenchSession)
                    .where(BenchSession.id == session_id)
                    .values(name=name, description=description, updated_at=func.now())
                )
                if _count(changed) == 0:
                    return None
        except IntegrityError as e:
            if _taken(e):
                raise NameTaken(name) from e
            raise
        return await self.session(session_id)

    async def delete_session(self, session_id: int) -> bool:
        async with self._sessions() as session, session.begin():
            return (
                _count(await session.execute(delete(BenchSession).where(BenchSession.id == session_id))) > 0
            )

    async def notes(self, session_id: int) -> list[NoteView]:
        async with self._sessions() as session:
            rows = await session.scalars(select(BenchQuestion).where(BenchQuestion.session_id == session_id))
            return [NoteView.model_validate(r, from_attributes=True) for r in rows]

    async def save_notes(self, session_id: int, question_id: str, set_text: str, notes: Notes) -> NoteView:
        values = {
            "text": edited_text(notes.text, set_text),
            "expected": notes.expected,
            "observation": notes.observation,
        }
        statement = (
            insert(BenchQuestion)
            .values(session_id=session_id, question_id=question_id, **values)
            .on_conflict_do_update(
                index_elements=[BenchQuestion.session_id, BenchQuestion.question_id],
                set_={**values, "updated_at": func.now()},
            )
            .returning(BenchQuestion)
        )
        async with self._sessions() as session, session.begin():
            row = (await session.scalars(statement)).one()
            await session.execute(_touch(session_id))
            return NoteView.model_validate(row, from_attributes=True)

    async def answers(self, session_id: int) -> list[AnswerView]:
        async with self._sessions() as session:
            rows = await session.execute(answers_query(BenchAnswer.session_id == session_id))
            return [_answer(*row) for row in rows.tuples()]

    async def answer(self, answer_id: int) -> AnswerView | None:
        async with self._sessions() as session:
            row = (await session.execute(answers_query(BenchAnswer.id == answer_id))).first()
        return None if row is None else _answer(*row)

    async def add_answer(self, new: NewAnswer) -> int:
        async with self._sessions() as session, session.begin():
            row = BenchAnswer(**new.model_dump())
            session.add(row)
            await session.flush()
            await session.execute(_touch(new.session_id))
            return row.id

    async def keep_answers(self, rows: Sequence[KeptAnswer]) -> int:
        if not rows:
            return 0
        wanted = {r.run_id for r in rows if r.run_id is not None}
        async with self._sessions() as session, session.begin():
            found = (
                set(await session.scalars(select(Run.id).where(Run.id.in_(sorted(wanted)))))
                if wanted
                else set()
            )
            for row in rows:
                values = row.model_dump()
                if values["run_id"] not in found:
                    values["run_id"] = None
                session.add(BenchAnswer(**values))
                await session.flush()  # one by one: the ids keep the recording's order (one `asked_at`)
            await session.execute(_touch(rows[0].session_id))
        return len(rows)

    async def finish_answer(self, answer_id: int, result: TurnResult) -> None:
        values = result.model_dump(exclude_none=True, exclude={"provider", "model"})
        values |= {k: v for k, v in (("provider", result.provider), ("model", result.model)) if v}
        async with self._sessions() as session, session.begin():
            await session.execute(update(BenchAnswer).where(BenchAnswer.id == answer_id).values(**values))

    async def grade(self, session_id: int, answer_id: int, grading: Grading) -> AnswerView | None:
        async with self._sessions() as session, session.begin():
            changed = await session.execute(
                update(BenchAnswer)
                .where(BenchAnswer.id == answer_id, BenchAnswer.session_id == session_id)
                .values(grade=grading.grade, comment=grading.comment)
            )
            if _count(changed) == 0:
                return None
            await session.execute(_touch(session_id))
        return await self.answer(answer_id)

    async def settle_orphans(self, session_id: int, pending: Collection[str], error: str) -> int:
        async with self._sessions() as session, session.begin():
            rows = await session.execute(
                select(BenchAnswer.id, BenchAnswer.question_id).where(
                    BenchAnswer.session_id == session_id, BenchAnswer.status == BenchStatus.RUNNING
                )
            )
            orphans = [i for i, q in rows.tuples() if q not in pending]
            if orphans:
                await session.execute(
                    update(BenchAnswer)
                    .where(BenchAnswer.id.in_(orphans))
                    .values(status=BenchStatus.FAILED, error=error, error_kind=BenchErrorKind.INTERRUPTED)
                )
            return len(orphans)

    async def calls(self, run_ids: Iterable[int]) -> tuple[dict[int, RunCalls], dict[str, str]]:
        ids = sorted(set(run_ids))
        if not ids:
            return {}, {}
        async with self._sessions() as session:
            runs = await session.execute(select(Run.id, Run.stats).where(Run.id.in_(ids)))
            found = {
                i: RunCalls(run_id=i, erased=bool((s or {}).get("erased")), calls=[])
                for i, s in runs.tuples()
            }
            rows = await session.scalars(
                select(LlmCall).where(LlmCall.run_id.in_(list(found))).order_by(LlmCall.run_id, LlmCall.seq)
            )
            for row in rows:
                found[row.run_id].calls.append(CallRecord.model_validate(row, from_attributes=True))
            shas = {c.system_sha for r in found.values() for c in r.calls if c.system_sha}
            prompts = await session.execute(
                select(LlmSystemPrompt.sha, LlmSystemPrompt.text).where(LlmSystemPrompt.sha.in_(sorted(shas)))
            )
            return found, {sha: text for sha, text in prompts.tuples()}  # not dict(): a result has keys()
