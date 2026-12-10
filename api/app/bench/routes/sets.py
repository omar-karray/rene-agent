"""The question sets, `/console/question-sets/*` (ADR-120): the core's half; the target adds its own beside.

- `GET /sets`: every set file, newest first, with its counts; a set a newer version of its source replaces
  says `superseded` (the target's lineages, TC.32: the console shows the latest).
- `GET /sets/{set}`: one set, whole (questions, expected facts, how it was made).
- `POST /sets/import` (`SetImport`: a set file's YAML text, at most 256 KB) → 201: written as a new set
  (TC.25, ADR-083) with its summary, the file's origin and what the import changed. A new id, never the
  file's; `provider: imported`, even for a file saying `golden`; the expected facts kept as written; thread
  notes cleared. 422 with the first errors on a file that is not a valid set, by the format or by the
  target's words (`check_set`); 413 over the size cap.
- `PUT /sets/{set}/questions/{question}` (`ThreadNote`): the conversation the PO asked the question in, or
  null to clear it; its form is the target's (422).
- `PUT /sets/{set}/title` (`TitleNote`): the owner's title (one line, at most 80 characters), or null to
  clear it (its id names it again); the set is marked `title_edited`.
- Both `PUT` answer 409 on a read-only set (a golden set or a lead source resolved on the state).
- `POST ""` (the target's generator settings) → 202 with the set's id: a set written in the background by
  the generator's frame on what the target offers (`subjects()`); 422 for settings it refuses, 409 while
  another set is written or while the target's state changes (`busy`), 404 for a target with no generator.
- `GET /job`: the set being written (or the last one): each step's progress, the error if it failed.

Sets are files (`files.py`), so a reload keeps them and the eval runner reads them. Nothing here writes to
the target's data.
"""

import asyncio
import hashlib
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.bench.routes.deps import SetsDir, Target, set_or_404
from app.bench.sets.files import list_sets, new_set_id, set_ids, write_set
from app.bench.sets.generate import GenContext, GenSettings, generate_set
from app.bench.sets.importing import IMPORT_BYTES, SetImportError, import_set
from app.bench.sets.job import JobView, SetJob, get_set_job
from app.bench.sets.model import (
    TITLE_CHARS,
    ImportedFrom,
    QuestionSet,
    SetQuestion,
    SetSummary,
    clean_title,
    refusal,
    summary,
)
from app.core.llm import LLMError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/console/question-sets", tags=["console"])

JobDep = Annotated[SetJob, Depends(get_set_job)]


def _writable(directory: Path, set_id: str) -> QuestionSet:
    """The set, to rewrite: 409 for a read-only set, which the console reads and never edits (ADR-074)."""
    current = set_or_404(directory, set_id)
    if (why := refusal(current)) is not None:
        raise HTTPException(status_code=409, detail=why)
    return current


# ── Sets ────────────────────────────────────────────────────────────────────────────────────────────


@router.get("/sets")
async def sets(directory: SetsDir, target: Target) -> list[SetSummary]:
    """Every set, newest first; a set a newer version of its source replaces is marked `superseded`."""
    if not directory.is_dir():
        return []
    found = list_sets(directory)
    replaced = target.lineages(found).superseded()
    return [summary(s, superseded=s.set in replaced) for s in found]


class SetImport(BaseModel):
    text: str = Field(description="A set file's YAML, as `GET /sets/{set}` serves it")


class Imported(BaseModel):
    set: SetSummary
    imported_from: ImportedFrom  # the file's id, writer and date, as it said them
    # What the import changed (a golden provider replaced, thread notes cleared), in short English.
    notes: list[str]


@router.post("/sets/import", status_code=201)
async def import_one(body: SetImport, directory: SetsDir, target: Target) -> Imported:
    if len(body.text.encode("utf-8")) > IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"the file is over {IMPORT_BYTES // 1024} KB")
    created_at = datetime.now(UTC)
    seed = int(hashlib.sha256(body.text.encode("utf-8")).hexdigest()[:8], 16)
    set_id = new_set_id(created_at, seed, set_ids(directory))
    try:
        qs, notes = import_set(body.text, set_id, created_at, check=target.check_set)
    except SetImportError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    write_set(directory, qs)
    return Imported(set=summary(qs), imported_from=qs.imported_from or ImportedFrom(), notes=notes)


@router.get("/sets/{set_id}")
async def one_set(set_id: str, directory: SetsDir) -> QuestionSet:
    return set_or_404(directory, set_id)


class ThreadNote(BaseModel):
    thread_id: str | None = Field(description="The conversation the question was asked in; null clears it")

    @field_validator("thread_id")
    @classmethod
    def _trimmed(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


@router.put("/sets/{set_id}/questions/{question_id}")
async def note_thread(
    set_id: str, question_id: str, body: ThreadNote, directory: SetsDir, target: Target
) -> SetQuestion:
    current = _writable(directory, set_id)
    question = current.question(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"no question {question_id!r} in {set_id}")
    noted = question.model_copy(update={"thread_id": body.thread_id})
    if problems := target.check_set({"questions": [noted.model_dump(mode="json")]}):
        raise HTTPException(status_code=422, detail="; ".join(problems))
    question.thread_id = body.thread_id
    write_set(directory, current)
    return question


class TitleNote(BaseModel):
    title: str | None = Field(description="The set's title, on one line; null clears it")

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        value = clean_title(value)
        if value is not None and len(value) > TITLE_CHARS:
            raise ValueError(f"a set's title holds at most {TITLE_CHARS} characters")
        return value


@router.put("/sets/{set_id}/title")
async def rename_set(set_id: str, body: TitleNote, directory: SetsDir) -> SetSummary:
    current = _writable(directory, set_id)
    current.title, current.title_edited = body.title, True
    write_set(directory, current)
    return summary(current)


# ── The generator ───────────────────────────────────────────────────────────────────────────────────


class Started(BaseModel):
    set: str


async def _run(job: SetJob, settings: GenSettings, ctx: GenContext) -> None:
    try:
        await generate_set(settings, ctx)
    except (LLMError, OSError) as e:
        job.end(f"{type(e).__name__}: {e}"[:500])
    except Exception as e:  # a bug, or the state unreadable: shown to the owner, logged with its trace
        log.exception("question set failed")
        job.end(f"{type(e).__name__}: {e}"[:500])
    else:
        job.end(None)


@router.post("", status_code=202)
async def start(
    body: Annotated[dict[str, Any], Body(description="The target's generator settings")],
    directory: SetsDir,
    job: JobDep,
    target: Target,
) -> Started:
    source = target.subjects()
    if source is None:
        raise HTTPException(status_code=404, detail=f"{target.name} offers nothing to generate questions on")
    try:
        settings = source.settings(body)
    except ValidationError as e:  # as FastAPI says a body it refuses
        errors = [{**err, "loc": ("body", *err["loc"])} for err in e.errors(include_url=False)]
        raise RequestValidationError(errors) from e
    if job.busy:
        raise HTTPException(status_code=409, detail="a question set is already being written")
    if running := await source.busy():
        raise HTTPException(status_code=409, detail=f"a {running} run changes the state: start after it")
    writer = await source.writer()
    created_at = datetime.now(UTC)
    set_id = new_set_id(created_at, settings.seed, set_ids(directory))
    ctx = GenContext(
        source=source,
        llm=writer.llm,
        out_dir=directory,
        set_id=set_id,
        created_at=created_at,
        provider=writer.provider,
        model=writer.model,
        progress=job,
    )
    job.begin(set_id, settings)
    job.task = asyncio.create_task(_run(job, settings, ctx))
    return Started(set=set_id)


@router.get("/job")
async def job_view(job: JobDep) -> JobView:
    return job.view()
