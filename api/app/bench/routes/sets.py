"""The question sets, `/console/question-sets/*` (ADR-120): the core's half; the target adds its own beside.

The sets:

- `GET /sets`: every set file, newest first, with its counts and its folder; a set a newer version of its
  source replaces says `superseded` (the target's lineages, TC.32: the console shows the latest).
- `GET /sets/{set}`: one set, whole (questions, expected facts, how it was made).
- `POST /sets/import` (`SetImport`: a set file's YAML text, at most 256 KB, and the folder it lands in) → 201:
  written as a new set (TC.25, ADR-083) with its summary, the file's origin and what the import changed. A new
  id, never the file's; `provider: imported`, even for a file saying `golden`; the expected facts kept as
  written; thread notes cleared. 422 with the first errors on a file that is not a valid set, by the format
  or by the target's words (`check_set`); 413 over the size cap.
- `PUT /sets/{set}` (`SetEdit`: title, every question in its order, folder) → the set's summary: « Edit set »
  saved once (`editing.py`), checked by the format and by the target's words (422 with why), written and moved
  in one step.
- `DELETE /sets/{set}/questions/{question}` → 204: a question removed (422 while another follows it, or for
  the last one).
- `PUT /sets/{set}/folder {folder}`: the set moved (null: out of any folder).
- `PUT /sets/{set}/questions/{question}` (`ThreadNote`): the conversation the PO asked the question in, or
  null to clear it; its form is the target's (422).
- `PUT /sets/{set}/title` (`TitleNote`): the owner's title (one line, at most 80 characters), or null to
  clear it (its id names it again); the set is marked `title_edited`.
- Every edit answers 409 on a read-only set (a golden set or a lead source resolved on the state): the
  lead's sets keep their place and their words.

The folders (one level, `files.py`): `GET /folders` (each with its sets), `POST /folders {name}` → 201,
`PUT /folders/{name} {name}` (renamed, its sets with it), `DELETE /folders/{name}` → 204 (409 unless empty);
422 for a name that is not one, 404 for none, 409 for a name taken.

The generator (404 for a target with none):

- `GET /generator`: what the console offers around the target's own inputs: the models that may write (the
  target's `models()`), the default writer, the parameters the source declares (`ParamSpec`).
- `POST /preview` (`GenerateRequest`) → the calls the set would send, rendered on the state read now, no model
  called (`generate.preview`).
- `POST ""` (`GenerateRequest`: the target's settings, the writer and its parameters, the folder) → 202 with
  the set's id: written in the background by the generator's frame on what the target offers (`subjects()`);
  422 for settings, a model or parameters it refuses, 409 while another set is written or while the target's
  state changes (`busy`).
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

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.bench.routes.deps import SetsDir, Target, set_or_404
from app.bench.sets.editing import EditRefused, SetEdit, edited_set, remove_question
from app.bench.sets.files import (
    FolderRefused,
    folder_of,
    list_folders,
    located_sets,
    make_folder,
    move_set,
    new_set_id,
    remove_folder,
    rename_folder,
    save_set,
    set_ids,
    write_set,
)
from app.bench.sets.generate import (
    GenContext,
    GenSettings,
    ParamSpec,
    PromptPreview,
    SubjectSource,
    WriterChoice,
    checked_params,
    generate_set,
    preview,
)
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
from app.bench.target import BenchTarget, ModelOption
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


def _folder(e: FolderRefused) -> HTTPException:
    return HTTPException(status_code=e.status, detail=e.detail)


def _summary(directory: Path, qs: QuestionSet) -> SetSummary:
    return summary(qs, folder=folder_of(directory, qs.set))


# ── Sets ────────────────────────────────────────────────────────────────────────────────────────────


@router.get("/sets")
async def sets(directory: SetsDir, target: Target) -> list[SetSummary]:
    """Every set, newest first, with its folder; a set a newer version of its source replaces is marked
    `superseded`."""
    found = located_sets(directory)
    replaced = target.lineages([qs for qs, _ in found]).superseded()
    return [summary(s, superseded=s.set in replaced, folder=folder) for s, folder in found]


class SetImport(BaseModel):
    text: str = Field(description="A set file's YAML, as `GET /sets/{set}` serves it")
    folder: str | None = Field(default=None, description="The folder it lands in; null: none")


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
        write_set(directory, qs, body.folder)
    except SetImportError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except FolderRefused as e:
        raise _folder(e) from e
    return Imported(
        set=_summary(directory, qs), imported_from=qs.imported_from or ImportedFrom(), notes=notes
    )


@router.get("/sets/{set_id}")
async def one_set(set_id: str, directory: SetsDir) -> QuestionSet:
    return set_or_404(directory, set_id)


@router.put("/sets/{set_id}")
async def save(set_id: str, body: SetEdit, directory: SetsDir, target: Target) -> SetSummary:
    """« Edit set », saved once: the title, the questions in their order, the folder."""
    current = _writable(directory, set_id)
    try:
        out = edited_set(current, body, target.check_set)
        save_set(directory, out, body.folder)
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except FolderRefused as e:
        raise _folder(e) from e
    return _summary(directory, out)


@router.delete("/sets/{set_id}/questions/{question_id}", status_code=204)
async def remove(set_id: str, question_id: str, directory: SetsDir) -> Response:
    current = _writable(directory, set_id)
    try:
        write_set(directory, remove_question(current, question_id))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=f"no question {question_id!r} in {set_id}") from e
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return Response(status_code=204)


class FolderMove(BaseModel):
    folder: str | None = Field(description="The folder it goes to; null: out of any")


@router.put("/sets/{set_id}/folder")
async def move(set_id: str, body: FolderMove, directory: SetsDir) -> SetSummary:
    current = _writable(directory, set_id)
    try:
        move_set(directory, set_id, body.folder)
    except FolderRefused as e:
        raise _folder(e) from e
    return _summary(directory, current)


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
    return _summary(directory, current)


# ── Folders ─────────────────────────────────────────────────────────────────────────────────────────


class FolderView(BaseModel):
    name: str
    sets: int


class FolderName(BaseModel):
    name: str = Field(description="Letters, digits, spaces, _ or -; at most 40 characters")


def _folders(directory: Path) -> list[FolderView]:
    held: dict[str | None, int] = {}
    for _, folder in located_sets(directory):
        held[folder] = held.get(folder, 0) + 1
    return [FolderView(name=f, sets=held.get(f, 0)) for f in list_folders(directory)]


@router.get("/folders")
async def folders(directory: SetsDir) -> list[FolderView]:
    return _folders(directory)


@router.post("/folders", status_code=201)
async def new_folder(body: FolderName, directory: SetsDir) -> FolderView:
    try:
        return FolderView(name=make_folder(directory, body.name), sets=0)
    except FolderRefused as e:
        raise _folder(e) from e


@router.put("/folders/{name}")
async def rename(name: str, body: FolderName, directory: SetsDir) -> FolderView:
    try:
        renamed = rename_folder(directory, name, body.name)
    except FolderRefused as e:
        raise _folder(e) from e
    return next(f for f in _folders(directory) if f.name == renamed)


@router.delete("/folders/{name}", status_code=204)
async def delete_folder(name: str, directory: SetsDir) -> Response:
    try:
        remove_folder(directory, name)
    except FolderRefused as e:
        raise _folder(e) from e
    return Response(status_code=204)


# ── The generator ───────────────────────────────────────────────────────────────────────────────────


def _source(target: BenchTarget) -> SubjectSource[Any, Any, Any]:
    source = target.subjects()
    if source is None:
        raise HTTPException(status_code=404, detail=f"{target.name} offers nothing to generate questions on")
    return source


class GeneratorView(BaseModel):
    models: list[ModelOption]  # what may write, each with why it cannot now
    provider: str  # the default writer
    model: str
    params: list[ParamSpec]
    prompts: dict[str, str]  # the prompts its calls send, name → version
    running: bool


@router.get("/generator")
async def generator(target: Target, job: JobDep) -> GeneratorView:
    source = _source(target)
    writer = await source.writer()
    return GeneratorView(
        models=target.models(),
        provider=writer.provider,
        model=writer.model,
        params=list(source.parameters()),
        prompts=dict(source.prompts),
        running=job.busy,
    )


class GenerateRequest(BaseModel):
    settings: dict[str, Any] = Field(default_factory=dict, description="The target's generator settings")
    writer: WriterChoice | None = Field(default=None, description="The model that writes; null: the default")
    folder: str | None = Field(default=None, description="Where the set lands; null: no folder")


def _settings(source: SubjectSource[Any, Any, Any], data: dict[str, Any]) -> GenSettings:
    try:
        settings: GenSettings = source.settings(data)
    except ValidationError as e:  # as FastAPI says a body it refuses
        errors = [{**err, "loc": ("body", "settings", *err["loc"])} for err in e.errors(include_url=False)]
        raise RequestValidationError(errors) from e
    return settings


def _writer(target: BenchTarget, source: SubjectSource[Any, Any, Any], choice: WriterChoice) -> WriterChoice:
    """The PO's model, one the target offers and may run now, its parameters within the source's bounds."""
    offered = next(
        (m for m in target.models() if (m.provider, m.model) == (choice.provider, choice.model)), None
    )
    if offered is None:
        raise HTTPException(
            status_code=422, detail=f"{choice.provider} · {choice.model} is not a model of the bench"
        )
    if offered.refused is not None:
        raise HTTPException(status_code=422, detail=f"{choice.provider} · {choice.model}: {offered.refused}")
    try:
        params = checked_params(source.parameters(), choice.params)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return choice.model_copy(update={"params": params})


@router.post("/preview")
async def preview_prompt(body: GenerateRequest, target: Target) -> PromptPreview:
    """What the set would send, on the state read now: no model is called, nothing is written."""
    source = _source(target)
    return await preview(source, _settings(source, body.settings))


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


class Started(BaseModel):
    set: str


@router.post("", status_code=202)
async def start(body: GenerateRequest, directory: SetsDir, job: JobDep, target: Target) -> Started:
    source = _source(target)
    settings = _settings(source, body.settings)
    choice = None if body.writer is None else _writer(target, source, body.writer)
    if body.folder is not None and body.folder not in list_folders(directory):
        raise HTTPException(status_code=422, detail=f"no folder {body.folder!r}")
    if job.busy:
        raise HTTPException(status_code=409, detail="a question set is already being written")
    if running := await source.busy():
        raise HTTPException(status_code=409, detail=f"a {running} run changes the state: start after it")
    writer = await source.writer(choice)
    created_at = datetime.now(UTC)
    set_id = new_set_id(created_at, settings.seed, set_ids(directory))
    params = dict(choice.params) if choice else {}
    ctx = GenContext(
        source=source,
        llm=writer.llm,
        out_dir=directory,
        set_id=set_id,
        created_at=created_at,
        provider=writer.provider,
        model=writer.model,
        progress=job,
        folder=body.folder,
        params=params,
    )
    job.begin(set_id, settings, (writer.provider, writer.model), params, body.folder)
    job.task = asyncio.create_task(_run(job, settings, ctx))
    return Started(set=set_id)


@router.get("/job")
async def job_view(job: JobDep) -> JobView:
    return job.view()
