"""Drafts: a set made but not written yet (owner, 2026-12-11, round 6: « generate or paste a conversation →
show the questions first, the PO edits or removes them, then Save set; never create a set directly »).

A generation, a conversation or an imported file each give a draft: the set as it would be written, its id
already new, held in this API process until the PO saves it (`PUT /drafts/{id}`: checked like « Edit set »,
then written in the folder chosen) or discards it. Nothing reaches the sets directory before the save, so a
draft never shows in the sets' list, in a session or in the eval runner. Held in memory: an API restart drops
the drafts (a generation is run again), which keeps the demo's state the files' alone.
"""

from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field

from app.bench.sets.model import QuestionSet

Origin = Literal["generated", "conversation", "imported"]
KEPT = 20  # the drafts held at most; the oldest goes first


class Draft(BaseModel):
    id: str  # the set's id, new: the set keeps it when saved
    origin: Origin
    folder: str | None = None  # where the PO meant it to land (the generator's choice); the save says last
    notes: list[str] = Field(default_factory=list)  # what was changed on the way (an import, a conversation)
    created_at: datetime
    set: QuestionSet


class DraftSummary(BaseModel):
    id: str
    origin: Origin
    title: str | None
    questions: int
    folder: str | None
    created_at: datetime


class DraftStore:
    """The drafts of this API process, newest last."""

    def __init__(self) -> None:
        self._drafts: dict[str, Draft] = {}

    def put(
        self, qs: QuestionSet, origin: Origin, folder: str | None = None, notes: list[str] | None = None
    ) -> Draft:
        draft = Draft(
            id=qs.set,
            origin=origin,
            folder=folder,
            notes=list(notes or []),
            created_at=datetime.now(UTC),
            set=qs,
        )
        self._drafts[draft.id] = draft
        while len(self._drafts) > KEPT:
            del self._drafts[next(iter(self._drafts))]
        return draft

    def get(self, draft_id: str) -> Draft | None:
        return self._drafts.get(draft_id)

    def drop(self, draft_id: str) -> bool:
        return self._drafts.pop(draft_id, None) is not None

    def ids(self) -> set[str]:
        return set(self._drafts)

    def summaries(self) -> list[DraftSummary]:
        return [
            DraftSummary(
                id=d.id,
                origin=d.origin,
                title=d.set.title,
                questions=len(d.set.questions),
                folder=d.folder,
                created_at=d.created_at,
            )
            for d in reversed(self._drafts.values())
        ]


@lru_cache
def get_drafts() -> DraftStore:
    return DraftStore()
