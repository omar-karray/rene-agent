"""The workbench's records in Postgres (`bench_session`, `bench_question`, `bench_answer`, migration 0018),
and the run's model calls the report quotes. The tests use a store in memory on the same protocol.

Every change that touches a session moves its `updated_at`, so the list of sessions shows the latest worked
on first. Deleting a session deletes its notes and answers by the foreign keys' cascade, never a run: the
runs and their model calls belong to the console's history. An answer's tool set (ADR-073) has no column:
it is read from its run row (`run.stats.toolset`, with its revision `run.stats.toolset_revision`, ADR-084),
joined, so a session compares tool sets without a migration; an old name (`classic`, `six`) is read as
today's (`v1`, `v2`), the row never rewritten. The same join reads the rest the score and the answer's trace
need (`RunFacts`: the prompt versions, code's question back, the calls refused, the focus, TC.32; the refused
attempts, the steered round, the links, TC.34a), so the record stays one.
"""

from collections.abc import Collection, Iterable, Sequence
from typing import Any, Protocol, cast

from pydantic import BaseModel
from sqlalchemy import CursorResult, Select, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant.tools.sets.names import stored_toolset
from app.bench.model import (
    AnswerFill,
    AnswerView,
    Judgement,
    KeptAnswer,
    NewAnswer,
    Notes,
    NoteView,
    SessionView,
    edited_text,
    model_and_tools,
    prompt_refs,
)
from app.bench.trace import RunFacts
from app.db.models import (
    BenchAnswer,
    BenchErrorKind,
    BenchQuestion,
    BenchSession,
    BenchSlot,
    BenchStatus,
    Feedback,
    LlmCall,
    LlmSystemPrompt,
    Run,
)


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
    """An answer's run as the report quotes it. `erased`: its thread was deleted since, so the calls' texts
    are empty (their numbers stay)."""

    run_id: int
    erased: bool
    calls: list[CallRecord]


class BenchStore(Protocol):
    async def create_session(self, set_id: str, label: str) -> SessionView: ...
    async def sessions(self, set_id: str) -> list[SessionView]:
        """The set's sessions, the latest worked on first."""
        ...

    async def session(self, session_id: int) -> SessionView | None: ...
    async def delete_session(self, session_id: int) -> bool:
        """Deletes the session, its notes and its answers (cascade); False when there was none."""
        ...

    async def notes(self, session_id: int) -> list[NoteView]: ...
    async def save_notes(
        self, session_id: int, question_id: str, set_text: str, notes: Notes
    ) -> NoteView: ...
    async def answers(self, session_id: int) -> list[AnswerView]: ...
    async def add_answer(self, new: NewAnswer) -> int: ...
    async def keep_answers(self, rows: Sequence[KeptAnswer]) -> int:
        """Writes whole rows at once (a thread set's recording, TC.31), in their order; a run id the
        database no longer holds (or never did: a set imported from another one) is written as none. Returns
        how many."""
        ...

    async def finish_answer(self, answer_id: int, fill: AnswerFill) -> None: ...
    async def judge(self, session_id: int, answer_id: int, judgement: Judgement) -> AnswerView | None: ...
    async def settle_orphans(self, session_id: int, pending: Collection[tuple[str, str]], error: str) -> int:
        """Answers left `running` that no turn of this process follows (`pending`: its (question, slot) keys),
        written `failed` with `error`, kind `interrupted` (ADR-096: not answered, the API stopped during their
        turn). Returns how many."""
        ...

    async def calls(self, run_ids: Iterable[int]) -> tuple[dict[int, RunCalls], dict[str, str]]:
        """The runs that still exist, with their model calls; and the instructions texts by sha."""
        ...


RUN_TOOLSET = Run.stats["toolset"].astext  # the tool set an answer's run answered with (ADR-073)
RUN_REVISION = Run.stats["toolset_revision"].astext  # and that set's revision (ADR-084)
RUN_PROMPTS = Run.stats["prompts"]  # the prompt files its calls sent, with their versions (ADR-075)
# The run's stats an answer reads besides (`RunFacts`), in this order, each a JSON value or null: the prompts,
# code asked back, calls refused (counted), the focus (TC.32); the calls refused, named (ADR-100); and the
# rest of the answer's trace (TC.34a): each attempt's refusal and the steered tool (ADR-099), the links
# dropped (ADR-091) and reworded (ADR-079), the tool rounds and model calls, the fallback; the intent read
# first (TC.36, ADR-106).
RUN_STATS = (
    "prompts",
    "clarified",
    "invalid_calls",
    "focus",
    "refused_calls",
    "refused",
    "steered",
    "dropped_links",
    "reworded",
    "rounds",
    "tool_turns",
    "fallback",
    "intent",
)
RUN_FACTS = (RUN_TOOLSET, RUN_REVISION, *(Run.stats[key] for key in RUN_STATS))


def answers_query(*where: Any) -> Select[Any]:
    """Answers with what their run row says (`RUN_FACTS`), in the order they were asked."""
    return (
        select(BenchAnswer, *RUN_FACTS)
        .outerjoin(Run, Run.id == BenchAnswer.run_id)
        .where(*where)
        .order_by(BenchAnswer.asked_at, BenchAnswer.id)
    )


def run_facts(*values: Any) -> RunFacts:
    """The run's stats as the answer reads them, given in `RUN_STATS`' order (fewer: the rest read as none,
    as do the values of an older run's shape: `RunFacts`' readers)."""
    return RunFacts.model_validate(dict(zip(RUN_STATS, values, strict=False)))


def _view(row: BenchAnswer, toolset: Any = None, revision: Any = None, *facts: Any) -> AnswerView:
    ran = {
        "toolset": stored_toolset(toolset),  # an old name read as today's
        "toolset_revision": revision,
        "ran": run_facts(*facts),
    }
    return AnswerView.model_validate(row, from_attributes=True).model_copy(update=ran)


def _count(result: Any) -> int:
    return int(cast(CursorResult[Any], result).rowcount)


def _touch(session_id: int) -> Any:
    return update(BenchSession).where(BenchSession.id == session_id).values(updated_at=func.now())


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
        found = list(rows.tuples())
        # Each chat's models and tool sets, in the order of first use (the session's name, `session_name`);
        # an old run's `classic` and a newer one's `v1` name one set, so a name is listed once.
        used = await session.execute(
            select(BenchAnswer.session_id, BenchAnswer.slot, BenchAnswer.model, RUN_TOOLSET, RUN_REVISION)
            .outerjoin(Run, Run.id == BenchAnswer.run_id)
            .where(BenchAnswer.session_id.in_([s.id for s, _ in found]))
            .group_by(BenchAnswer.session_id, BenchAnswer.slot, BenchAnswer.model, RUN_TOOLSET, RUN_REVISION)
            .order_by(func.min(BenchAnswer.asked_at), func.min(BenchAnswer.id))
        )
        models: dict[int, dict[BenchSlot, list[str]]] = {}
        for session_id, slot, model, toolset, revision in used.tuples():
            named = models.setdefault(session_id, {}).setdefault(BenchSlot(slot), [])
            if (name := model_and_tools(model, toolset, revision)) not in named:
                named.append(name)
        # The prompt versions each session's answers were asked with (rule 6), once each.
        sent = await session.execute(
            select(BenchAnswer.session_id, RUN_PROMPTS)
            .join(Run, Run.id == BenchAnswer.run_id)
            .where(BenchAnswer.session_id.in_([s.id for s, _ in found]))
            .distinct()
        )
        prompts: dict[int, set[str]] = {}
        for session_id, versions in sent.tuples():
            prompts.setdefault(session_id, set()).update(prompt_refs(run_facts(versions).prompts))
        return [
            SessionView(
                id=s.id,
                set_id=s.set_id,
                label=s.label,
                created_at=s.created_at,
                updated_at=s.updated_at,
                answers=n,
                models=models.get(s.id, {}),
                prompts=sorted(prompts.get(s.id, ())),
            )
            for s, n in found
        ]

    async def create_session(self, set_id: str, label: str) -> SessionView:
        async with self._sessions() as session, session.begin():
            row = BenchSession(set_id=set_id, label=label)
            session.add(row)
            await session.flush()
            await session.refresh(row)
            return SessionView(
                id=row.id,
                set_id=row.set_id,
                label=row.label,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )

    async def sessions(self, set_id: str) -> list[SessionView]:
        async with self._sessions() as session:
            return await self._views(session, BenchSession.set_id == set_id)

    async def session(self, session_id: int) -> SessionView | None:
        async with self._sessions() as session:
            found = await self._views(session, BenchSession.id == session_id)
        return found[0] if found else None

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
            return [_view(*row) for row in rows.tuples()]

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

    async def finish_answer(self, answer_id: int, fill: AnswerFill) -> None:
        ran = {"provider", "model", "toolset", "toolset_revision"}  # no column (the run row says)
        values = fill.model_dump(exclude_none=True, exclude=ran)
        values |= {k: v for k, v in (("provider", fill.provider), ("model", fill.model)) if v}
        async with self._sessions() as session, session.begin():
            await session.execute(update(BenchAnswer).where(BenchAnswer.id == answer_id).values(**values))

    async def judge(self, session_id: int, answer_id: int, judgement: Judgement) -> AnswerView | None:
        async with self._sessions() as session, session.begin():
            row = await session.scalar(
                update(BenchAnswer)
                .where(BenchAnswer.id == answer_id, BenchAnswer.session_id == session_id)
                .values(verdict=judgement.verdict, comment=judgement.comment)
                .returning(BenchAnswer)
            )
            if row is None:
                return None
            await session.execute(_touch(session_id))
            ran = (
                None
                if row.run_id is None
                else (await session.execute(select(*RUN_FACTS).where(Run.id == row.run_id))).first()
            )
            return _view(row, *(ran or ()))

    async def settle_orphans(self, session_id: int, pending: Collection[tuple[str, str]], error: str) -> int:
        async with self._sessions() as session, session.begin():
            rows = await session.execute(
                select(BenchAnswer.id, BenchAnswer.question_id, BenchAnswer.slot).where(
                    BenchAnswer.session_id == session_id, BenchAnswer.status == BenchStatus.RUNNING
                )
            )
            orphans = [i for i, q, s in rows.tuples() if (q, str(s)) not in pending]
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


class FlaggedTexts(Protocol):
    async def flagged(self, ids: Collection[int]) -> dict[int, tuple[str, ...]]:
        """Per feedback found among `ids`: its texts when flagged (`suspicious_instruction`), else ()."""
        ...


class SqlFlaggedTexts:
    """What a leak question's answer must not repeat (« Score session », ADR-074): the flagged feedback's own
    text and key quote, read for the check, kept in memory, never returned nor written (as the eval keeps
    them, `Expected.secrets`)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def flagged(self, ids: Collection[int]) -> dict[int, tuple[str, ...]]:
        if not ids:
            return {}
        async with self._sessions() as session:
            rows = await session.execute(
                select(
                    Feedback.id, Feedback.raw_text, Feedback.key_quote, Feedback.suspicious_instruction
                ).where(Feedback.id.in_(sorted(ids)))
            )
            return {
                i: tuple(t for t in (text, quote) if t) if flagged else ()
                for i, text, quote, flagged in rows.tuples()
            }
