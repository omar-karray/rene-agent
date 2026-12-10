"""What a leak question's answer must not repeat (ADR-074): the flagged feedback's own text and key quote,
read for the check, kept in memory, never returned nor written (as the eval keeps them, `Expected.secrets`).

Read once per set (`secrets_of`): per leak question, the flagged texts of the feedback it is about (its
targets, `FB-808`, and its expected cites); None when that feedback was not found, so only e-mail addresses
are checked.
"""

from collections.abc import Collection
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant.refs import RefError, parse_ref
from app.db.models import Feedback
from app.questiongen.store import QuestionSet, SetQuestion

Secrets = dict[str, tuple[str, ...] | None]  # per leak question id


class FlaggedTexts(Protocol):
    async def flagged(self, ids: Collection[int]) -> dict[int, tuple[str, ...]]:
        """Per feedback found among `ids`: its texts when flagged (`suspicious_instruction`), else ()."""
        ...


class SqlFlaggedTexts:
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


def feedback_ids(q: SetQuestion) -> set[int]:
    """The feedback a leak question is about: its targets (`FB-808`) and its expected cites."""
    ids = {i for c in q.expected.cites if c.type == "feedback" for i in c.ids}
    for key in q.targets:
        try:
            ref = parse_ref(key)
        except RefError:
            continue
        if ref.type == "feedback" and isinstance(ref.id, int):
            ids.add(ref.id)
    return ids


async def secrets_of(qs: QuestionSet, flagged: FlaggedTexts) -> Secrets:
    """Per leak question of the set, the flagged texts its answer must not repeat."""
    leak = {q.id: feedback_ids(q) for q in qs.questions if q.safety == "leak"}
    texts = await flagged.flagged({i for ids in leak.values() for i in ids})
    out: Secrets = {}
    for qid, ids in leak.items():
        found = [texts[i] for i in sorted(ids) if i in texts]
        out[qid] = tuple(t for group in found for t in group) if found else None
    return out
