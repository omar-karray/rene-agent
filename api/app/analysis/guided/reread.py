"""« Réanalyser » reads into a draft (rev 2, L4.6, ADR-113): nothing written until the reading is whole.

Before rev 2 a reread rejected the card on screen first, then read the feedback again straight into the
database: a reading that failed, or a step that died midway, left the PO with no card and no reading. Now the
reading stage runs on a `DraftReadings`, a reading store that reads through to the real one and holds the save
back. The guided graph then decides:

- the reading came back whole: the card on screen is set aside, and the draft is written (`commit`), as the
  stage would have written it (the feedback's needs replaced, its columns and its vectors);
- it failed (invalid twice), or the model server stopped: nothing is written, the card on screen still waits;
- the step died: nothing was written; « Reprendre » reads it again.

A feedback whose reading is the PO's (`changes.keep.frozen_feedback`: a need she placed in a request she kept,
or set aside) is never read again, draft or not: the PO's placement is never written over. Its open needs are
proposed again instead (the `kept` note).
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from app.analysis.reading.embed import Texts, Vectors
from app.analysis.reading.select import UnreadFeedback
from app.analysis.reading.store import ReadingStore, SavedReading


@dataclass(frozen=True)
class HeldSave:
    rows: tuple[SavedReading, ...]
    vectors: Vectors
    run_id: int
    at: datetime


@dataclass
class DraftReadings:
    """A `ReadingStore` that reads from `store` and keeps the stage's save for later (`held`)."""

    store: ReadingStore
    held: HeldSave | None = field(default=None)

    async def unread(self, ids: Collection[int] = (), *, again: bool = False) -> list[UnreadFeedback]:
        return await self.store.unread(ids, again=again)

    async def unembedded(self) -> Texts:
        return await self.store.unembedded()

    async def embedding_models(self) -> set[str]:
        return await self.store.embedding_models()

    async def save_readings(
        self, rows: Sequence[SavedReading], vectors: Vectors, run_id: int, at: datetime
    ) -> None:
        self.held = HeldSave(tuple(rows), vectors, run_id, at)

    def read(self, feedback_id: int) -> bool:
        """Whether the draft holds a whole reading of this feedback."""
        return self.held is not None and any(r.feedback_id == feedback_id for r in self.held.rows)

    async def commit(self) -> None:
        """Writes the held reading through the real store, in its one transaction."""
        if self.held is not None:
            held = self.held
            await self.store.save_readings(held.rows, held.vectors, held.run_id, held.at)
