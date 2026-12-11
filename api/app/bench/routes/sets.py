"""The question sets, `/console/question-sets/*` (ADR-120): the core's half; the target adds its own beside.

The sets:

- `GET /sets`: every set file, newest first, with its counts and its folder; a set a newer version of its
  source replaces says `superseded` (the target's lineages, TC.32: the console shows the latest).
- `GET /sets/{set}`: one set, whole (questions, expected facts, how it was made).
- `DELETE /sets/{set}` → 204: the set's file removed; 409 for the lead's sets and for a set a session still
  uses (its sessions go first, in « Edit sessions »).
- `PUT /sets/{set}` (`SetEdit`: title, every question in its order, folder) → the set's summary: « Edit set »
  saved once (`editing.py`), checked by the format and by the target's words (422 with why), written and moved
  in one step.
- `DELETE /sets/{set}/questions/{question}` → 204: a question removed (422 while another follows it, or for
  the last one).
- `PUT /sets/{set}/folder {folder}`: the set moved (null: out of any folder).
- `POST /sets/move {sets, folder}` → the sets' summaries: several sets moved at once (the manager's drag and
  drop, « Move to… » on a selection); `POST /sets/delete {sets}` → 204: several deleted. Both check every set
  first (404 for one unknown, 409 for a lead's set or, on delete, one a session uses) and change none on a
  refusal; 422 for an empty list or a set named twice.
- `PUT /sets/{set}/questions/{question}` (`ThreadNote`): the conversation the PO asked the question in, or
  null to clear it; its form is the target's (422).
- `PUT /sets/{set}/title` (`TitleNote`): the owner's title (one line, at most 80 characters), or null to
  clear it (its id names it again); the set is marked `title_edited`.
- Every edit answers 409 on a read-only set (a golden set or a lead source resolved on the state): the
  lead's sets keep their place and their words.

Drafts (`drafts.py`, owner, round 6: « show the questions first, then Save set »): a generation, a
conversation or a file each make a draft, held in this process, never written until saved:

- `GET /drafts`: the drafts held, newest first; `GET /drafts/{id}`: one, whole (its set, its notes).
- `POST /drafts/import` (`SetImport`: a set file's YAML text, at most 256 KB) → 201: the file as a draft
  (TC.25, ADR-083): a new id, never the file's; `provider: imported`, even for a file saying `golden`; the
  expected facts kept as written; thread notes cleared. 422 with the first errors on a file that is not a
  valid set, by the format or by the target's words (`check_set`); 413 over the size cap.
- `POST /drafts/conversation {thread_id}` → 201: one of the target's threads read as a draft (TC.31, no
  model call); 404 for an unknown thread or a target that records none, 409 while a turn of it runs, 422 for
  a thread with nothing to ask.
- `PUT /drafts/{id}` (`SetEdit`) → 201 with the set's summary: the draft as the PO shaped it, checked like
  « Edit set » (422 with why), written in the folder chosen, and dropped. `DELETE /drafts/{id}` → 204:
  discarded, nothing written. 404 for a draft not held (saved, discarded, or the API restarted).

The folders (one level, `files.py`): `GET /folders` (each with its sets), `POST /folders {name}` → 201,
`PUT /folders/{name} {name}` (renamed, its sets with it), `DELETE /folders/{name}` → 204 (409 unless empty);
422 for a name that is not one, 404 for none, 409 for a name taken.

The generator (404 for a target with none):

- `GET /generator`: what the console offers around the target's own inputs: the models that may write (the
  target's `models()`), the default writer, the parameters the source declares (`ParamSpec`).
- `POST /preview` (`GenerateRequest`) → the calls the set would send, rendered on the state read now, no model
  called (`generate.preview`).
- `POST ""` (`GenerateRequest`: the target's settings, the writer and its parameters, the folder) → 202 with
  the set's id: made in the background by the generator's frame on what the target offers (`subjects()`), held
  as a draft (`origin: generated`), never written before the PO saves it;
  422 for settings, a model or parameters it refuses, 409 while another set is written or while the target's
  state changes (`busy`).
- `GET /job`: the set being made (or the last one): each step's progress, the error if it failed, and
  whether its draft is still held (`draft`).

Sets are files (`files.py`), so a reload keeps them and the eval runner reads them. Nothing here writes to
the target's data, and nothing writes a set the PO has not saved.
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

from app.bench.routes.deps import SetsDir, Store, Target, set_or_404
from app.bench.sets.drafts import Draft, DraftStore, DraftSummary, get_drafts
from app.bench.sets.editing import EditRefused, SetEdit, edited_set, remove_question
from app.bench.sets.files import (
    FolderRefused,
    delete_set,
    folder_name,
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
    draft_set,
    preview,
)
from app.bench.sets.importing import IMPORT_BYTES, SetImportError, import_set
from app.bench.sets.job import JobView, SetJob, get_set_job
from app.bench.sets.model import (
    TITLE_CHARS,
    QuestionSet,
    SetQuestion,
    SetSummary,
    clean_title,
    refusal,
    summary,
)
from app.bench.store import SessionFilter
from app.bench.target import BenchTarget, ModelOption, RecordingRefused
from app.core.llm import LLMError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/console/question-sets", tags=["console"])

JobDep = Annotated[SetJob, Depends(get_set_job)]
DraftsDep = Annotated[DraftStore, Depends(get_drafts)]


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


@router.delete("/sets/{set_id}", status_code=204)
async def delete(set_id: str, directory: SetsDir, store: Store) -> Response:
    """The set's file removed: never the lead's, never while a session uses it (its answers read it)."""
    _writable(directory, set_id)
    if used := await store.sessions(SessionFilter(set_id=set_id)):
        raise HTTPException(
            status_code=409,
            detail=f"{len(used)} session(s) use this set: delete them in « Edit sessions » first",
        )
    delete_set(directory, set_id)
    return Response(status_code=204)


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


BATCH_SETS = 200  # far above any folder's sets: a bound, not a limit the PO meets


class SetBatch(BaseModel):
    sets: list[str] = Field(min_length=1, max_length=BATCH_SETS, description="The sets' ids, each once")

    @field_validator("sets")
    @classmethod
    def _once(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("a set is named twice")
        return value


class BatchMove(SetBatch):
    folder: str | None = Field(description="The folder they go to; null: out of any")


def _writable_all(directory: Path, set_ids: list[str]) -> None:
    """Every set exists (404) and may change (409 names those that may not), before anything is written."""
    locked = [s for s in set_ids if refusal(set_or_404(directory, s)) is not None]
    if locked:
        raise HTTPException(
            status_code=409, detail=f"the lead's sets stay where they are: {', '.join(locked)}"
        )


@router.post("/sets/move")
async def move_many(body: BatchMove, directory: SetsDir) -> list[SetSummary]:
    """Several sets moved to one folder (the manager's drop, « Move to… » on a selection): all or none."""
    _writable_all(directory, body.sets)
    try:
        if body.folder is not None and folder_name(body.folder) not in list_folders(directory):
            raise FolderRefused(404, f"no folder {body.folder!r}")
        for set_id in body.sets:
            move_set(directory, set_id, body.folder)
    except FolderRefused as e:
        raise _folder(e) from e
    return [_summary(directory, set_or_404(directory, s)) for s in body.sets]


@router.post("/sets/delete", status_code=204)
async def delete_many(body: SetBatch, directory: SetsDir, store: Store) -> Response:
    """Several sets deleted (« 3 selected · Delete »): all or none; refused while a session uses one."""
    _writable_all(directory, body.sets)
    used = [s for s in body.sets if await store.sessions(SessionFilter(set_id=s))]
    if used:
        raise HTTPException(
            status_code=409,
            detail=f"sessions use {', '.join(used)}: delete them in « Edit sessions » first",
        )
    for set_id in body.sets:
        delete_set(directory, set_id)
    return Response(status_code=204)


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
    name: str = Field(
        description="Letters of any language, digits, spaces, apostrophes, _ or -; at most 40 characters"
    )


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


async def _run(job: SetJob, settings: GenSettings, ctx: GenContext, drafts: DraftStore) -> None:
    try:
        made = await draft_set(settings, ctx)
        drafts.put(made, "generated", folder=ctx.folder)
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
async def start(
    body: GenerateRequest, directory: SetsDir, job: JobDep, target: Target, drafts: DraftsDep
) -> Started:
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
    set_id = new_set_id(created_at, settings.seed, _taken(directory, drafts))
    params = dict(choice.params) if choice else {}
    ctx = GenContext(
        source=source,
        llm=writer.llm,
        out_dir=None,  # a draft: written once the PO saves it
        set_id=set_id,
        created_at=created_at,
        provider=writer.provider,
        model=writer.model,
        progress=job,
        folder=body.folder,
        params=params,
    )
    job.begin(set_id, settings, (writer.provider, writer.model), params, body.folder)
    job.task = asyncio.create_task(_run(job, settings, ctx, drafts))
    return Started(set=set_id)


@router.get("/job")
async def job_view(job: JobDep, drafts: DraftsDep) -> JobView:
    view = job.view()
    view.draft = view.set is not None and drafts.get(view.set) is not None
    return view


# ── Drafts ──────────────────────────────────────────────────────────────────────────────────────────


def _taken(directory: Path, drafts: DraftStore) -> list[str]:
    """The ids a new set or draft may not take: the sets' and the drafts'."""
    return [*set_ids(directory), *drafts.ids()]


def _draft_or_404(drafts: DraftStore, draft_id: str) -> Draft:
    if (found := drafts.get(draft_id)) is None:
        raise HTTPException(
            status_code=404, detail=f"no draft {draft_id!r}: saved, discarded or lost on a restart"
        )
    return found


@router.get("/drafts")
async def list_drafts(drafts: DraftsDep) -> list[DraftSummary]:
    return drafts.summaries()


@router.get("/drafts/{draft_id}")
async def one_draft(draft_id: str, drafts: DraftsDep) -> Draft:
    return _draft_or_404(drafts, draft_id)


class SetImport(BaseModel):
    text: str = Field(description="A set file's YAML, as `GET /sets/{set}` serves it")


@router.post("/drafts/import", status_code=201)
async def import_draft(body: SetImport, directory: SetsDir, target: Target, drafts: DraftsDep) -> Draft:
    """A set file as a draft: checked, never written until saved."""
    if len(body.text.encode("utf-8")) > IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"the file is over {IMPORT_BYTES // 1024} KB")
    created_at = datetime.now(UTC)
    seed = int(hashlib.sha256(body.text.encode("utf-8")).hexdigest()[:8], 16)
    set_id = new_set_id(created_at, seed, _taken(directory, drafts))
    try:
        qs, notes = import_set(body.text, set_id, created_at, check=target.check_set)
    except SetImportError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return drafts.put(qs, "imported", notes=notes)


class ThreadAsk(BaseModel):
    thread_id: str = Field(
        max_length=100, description="A thread of the system under test, as its chat shows it"
    )


@router.post("/drafts/conversation", status_code=201)
async def conversation_draft(body: ThreadAsk, directory: SetsDir, target: Target, drafts: DraftsDep) -> Draft:
    """One of the target's threads read by code as a draft (no model call), nothing written."""
    recordings = target.recordings()
    if recordings is None:
        raise HTTPException(status_code=404, detail=f"{target.name} records no conversation")
    try:
        qs, notes = await recordings.thread_set(body.thread_id, directory, datetime.now(UTC))
    except RecordingRefused as e:
        raise HTTPException(status_code=e.status, detail=e.detail) from e
    if qs.set in drafts.ids():  # a draft of the same second: a fresh id
        qs.set = new_set_id(qs.created_at, len(drafts.ids()), _taken(directory, drafts))
    return drafts.put(qs, "conversation", notes=notes)


@router.put("/drafts/{draft_id}", status_code=201)
async def save_draft(
    draft_id: str, body: SetEdit, directory: SetsDir, target: Target, drafts: DraftsDep
) -> SetSummary:
    """« Save set »: the draft as the PO shaped it, checked, written in the folder chosen, then dropped."""
    held = _draft_or_404(drafts, draft_id)
    if held.set.set in set_ids(directory):
        raise HTTPException(status_code=409, detail=f"{held.set.set} is saved already")
    try:
        out = edited_set(held.set, body, target.check_set, draft=True)
        write_set(directory, out, body.folder)
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except FolderRefused as e:
        raise _folder(e) from e
    drafts.drop(draft_id)
    return _summary(directory, out)


@router.delete("/drafts/{draft_id}", status_code=204)
async def discard_draft(draft_id: str, drafts: DraftsDep) -> Response:
    _draft_or_404(drafts, draft_id)
    drafts.drop(draft_id)
    return Response(status_code=204)
