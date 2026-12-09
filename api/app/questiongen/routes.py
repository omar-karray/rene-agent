"""Developer console, « René question sets »: the set generator's endpoints, `/console/question-sets/*`.

- `GET /console/question-sets/options`: what the form offers (the layers with their words and their « auto »
  mix, the golden areas as categories with the layers they serve, TC.26, René's tools as his live sets bind
  them with their groups, the skills, the limits)
  and the model that will write (`writer_of`: Mistral when configured, like the feedback generator, with the
  PII masker of the router's cloud client; else the active provider).
- `POST /console/question-sets` (`SetSettings`: layer counts, follow-ups, categories, tools, subjects,
  instruction, seed): starts a set in the background, answers 202 with its id; 422 on an unknown category,
  a layer above 0 that no picked category serves, or « conversation » with no follow-ups.
  409 while another set is written or while a pipeline run (ingest, analysis, prioritize, reset) changes the
  state it would read.
- `GET /console/question-sets/job`: the current (or last) set: each step's progress, the error if it failed.
- `GET /console/question-sets/sets`: every set file, newest first, with its counts; a resolved set a
  newer version of its source replaces says `superseded` (TC.32: the workbench shows the latest).
- `GET /console/question-sets/sets/{set}`: one set, whole (questions, expected facts, the state read).
- `PUT /console/question-sets/sets/{set}/questions/{question}` (`ThreadNote`): the chat thread the PO asked
  the question in (`chat-…`, copied from the chat's header), or null to clear it.
- `PUT /console/question-sets/sets/{set}/title` (`TitleNote`): the owner's title for the set (one line, at
  most 80 characters), or null to clear it (its id names it again); the set is marked `title_edited`.
- Both `PUT` answer 409 on a read-only set (`read_only` in the list): a golden set (the lead's, shipped
  with each release, ADR-074) or a lead source resolved on the state (TC.32); « Duplicate » makes a copy.
- `POST /console/question-sets/sets/import` (`SetImport`: a set file's YAML text, at most 256 KB): writes it
  as a new set (TC.25, ADR-083) and answers 201 with its summary, the file's origin and what the import
  changed. A new id, never the file's (no set is overwritten); `provider: imported`, even for a file saying
  `golden` (golden sets stay the lead's); the expected facts kept as written; thread notes cleared. 422 with
  the first errors on a file that is not a valid set (bad YAML, an alias, a key the model refuses, two
  questions sharing an id, no question, an e-mail address); 413 over the size cap.

Sets are files (`evals/assistant/sets/`, writable in copilot-api), so a reload keeps them and the eval runner
reads them. Nothing here writes to René's database or to Plane.
"""

import asyncio
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.assistant.checks.oracles import Facts, load_facts
from app.assistant.dependencies import live_assistant_data
from app.bench.editing import refusal
from app.bench.resolve import lineages
from app.console.models import AssignmentStore, chosen_model, get_assignment_store
from app.core.instruction import MAX_INSTRUCTION
from app.core.llm import LLMError, LLMRouter
from app.core.settings import Settings, get_settings
from app.platform.llm import get_lab_router
from app.questiongen.graph import STEPS, QuestionGenContext, QuestionLLM, Step, generate_set
from app.questiongen.store import (
    IMPORT_BYTES,
    SETS,
    THREAD_ID,
    TITLE_CHARS,
    ImportedFrom,
    QuestionSet,
    SetImportError,
    SetQuestion,
    SetSummary,
    clean_title,
    import_set,
    list_sets,
    new_set_id,
    read_set,
    summary,
    write_set,
)
from app.questiongen.subjects import (
    ANGLES,
    CATEGORIES,
    CATEGORY_INFO,
    LAYER_INFO,
    LAYER_MIX,
    LAYERS,
    MAX_FOLLOW_UPS,
    MAX_SIZE,
    MAX_SUBJECTS,
    MIN_SIZE,
    SKILL_LABEL,
    TOOL_GROUP,
    TOOL_GROUP_INFO,
    Category,
    Layer,
    SetSettings,
    Skill,
    ToolGroup,
    category_angles,
    dealable,
    layers_of,
    tool_names,
)
from app.runtime.graph_runs import (
    GraphRunner,
    busy_graph,
    get_analysis_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_reset_runner,
)

log = logging.getLogger(__name__)
router = APIRouter(prefix="/console/question-sets", tags=["console"])


# ── The job: one set at a time, in this API process ────────────────────────────────────────────────


class StepView(BaseModel):
    node: Step
    status: Literal["waiting", "running", "done", "skipped"]
    done: int = 0
    total: int = 0
    seconds: float = 0.0  # from the step's start to its last report


class JobView(BaseModel):
    running: bool
    set: str | None  # the set this run writes (or wrote)
    settings: SetSettings | None
    started_at: datetime | None
    seconds: float | None
    steps: list[StepView]
    error: str | None


class SetJob:
    """The set being written (or the last one), as the console polls it. Also its `Progress`."""

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None
        self.set: str | None = None
        self.settings: SetSettings | None = None
        self.started_at: datetime | None = None
        self.error: str | None = None
        self.steps: dict[Step, StepView] = {}
        self._t0 = 0.0
        self._t1: float | None = None
        self._started: dict[Step, float] = {}

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def begin(self, set_id: str, settings: SetSettings) -> None:
        self.set, self.settings, self.error = set_id, settings, None
        self.started_at = datetime.now(UTC)
        self._t0, self._t1 = time.perf_counter(), None
        self.steps = {s: StepView(node=s, status="waiting") for s in STEPS}
        self._started = {}

    def step(self, node: Step, done: int, total: int) -> None:
        view = self.steps[node]
        first = self._started.setdefault(node, time.perf_counter())
        view.seconds = round(time.perf_counter() - first, 1)
        view.status, view.done, view.total = ("done" if done >= total else "running"), done, total

    def end(self, error: str | None) -> None:
        self.error, self._t1 = error, time.perf_counter()

    def view(self) -> JobView:
        seconds = None
        if self.started_at is not None:
            seconds = round((self._t1 or time.perf_counter()) - self._t0, 1)
        return JobView(
            running=self.busy,
            set=self.set,
            settings=self.settings,
            started_at=self.started_at,
            seconds=seconds,
            steps=list(self.steps.values()) or [StepView(node=s, status="waiting") for s in STEPS],
            error=self.error,
        )


@lru_cache
def get_set_job() -> SetJob:
    return SetJob()


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────

FactsReader = Callable[[], Awaitable[Facts]]


def get_sets_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    return settings.repo_dir / SETS


def get_facts_reader() -> FactsReader:
    """The live state, read-only, through the readers René's tools use (as the eval runner reads it)."""
    return lambda: load_facts(live_assistant_data())


def get_pipeline_runners() -> list[GraphRunner]:
    """The runs that change the state a set reads: a set waits for them."""
    return [get_ingest_runner(), get_analysis_runner(), get_prioritize_runner(), get_reset_runner()]


DirDep = Annotated[Path, Depends(get_sets_dir)]
JobDep = Annotated[SetJob, Depends(get_set_job)]
RouterDep = Annotated[LLMRouter, Depends(get_lab_router)]  # a lab job (TC.30)


# ── Options and generation ──────────────────────────────────────────────────────────────────────────


class LayerOption(BaseModel):
    id: Layer
    label: str  # the eval's report names it so
    help: str  # what its questions test, for a PO
    auto: int  # its count in the eval's own mix


class ToolOption(BaseModel):
    name: str
    group: ToolGroup
    sets: list[str]  # the tool sets that bind it: v1 (classic), v2 (the six) or both
    opt_in: bool  # never asked unless ticked (draft_story starts a real draft)


class GroupOption(BaseModel):
    id: ToolGroup
    label: str
    help: str


def tool_options() -> list[ToolOption]:
    """René's tools as his live sets bind them, in his order, each with its group."""
    opt_in = {name for a in ANGLES if a.opt_in for name in a.tool_names}
    return [
        ToolOption(name=name, group=TOOL_GROUP[name], sets=list(sets), opt_in=name in opt_in)
        for name, sets in tool_names().items()
    ]


class CategoryOption(BaseModel):
    """A golden area (TC.26, ADR-085): what its questions ask, where they are dealt, what is left out."""

    id: Category
    label: str
    help: str  # one line: what its questions ask
    layers: list[Layer]  # the layers its own questions are dealt in, in the eval's order
    angles: list[str]  # its angles, as a question's `angle` names them
    follow_ups: bool  # its questions are follow-ups: picked, the set needs follow-ups above 0
    available: bool  # it holds a question code can deal (no tool needs ticking)
    why: str | None  # why not, when unavailable
    golden_only: str | None  # what its golden file asks that the generator does not write


def category_options() -> list[CategoryOption]:
    options = []
    for c in CATEGORIES:
        label, help_, golden_only = CATEGORY_INFO[c]
        angles = category_angles(c)
        served = layers_of([c])
        available = dealable(c)
        options.append(
            CategoryOption(
                id=c,
                label=label,
                help=help_,
                layers=[layer for layer in LAYERS if layer in served],
                angles=[a.key for a in angles],
                follow_ups=any(a.after is not None for a in angles),
                available=available,
                why=None if available else "no angle of the generator asks this yet",
                golden_only=golden_only,
            )
        )
    return options


class Options(BaseModel):
    layers: dict[Layer, int]  # the « auto » mix: the eval's own set
    layer_info: list[LayerOption]  # the same, in order, with their words
    categories: list[CategoryOption]  # the golden areas, as chips above the layers
    tools: list[ToolOption]
    groups: list[GroupOption]
    skills: dict[Skill, str]
    min_size: int
    max_size: int  # questions in all, follow-ups included
    max_follow_ups: int
    max_subjects: int
    max_instruction: int
    defaults: SetSettings
    provider: str
    model: str
    running: bool


@dataclass(frozen=True)
class Writer:
    """Who writes the questions: the Mistral client when it is configured (like the feedback generator; its
    PII masker pseudonymises the `<faits>` and restores the question, ADR-058), else the active provider."""

    llm: QuestionLLM
    provider: str
    model: str


async def get_question_model(
    store: Annotated[AssignmentStore, Depends(get_assignment_store)],
) -> str | None:
    """The Mistral model the console chose for the question writer (Settings → Models, `questiongen`), or
    None."""
    return await chosen_model(store, "questiongen")


QuestionModel = Annotated[str | None, Depends(get_question_model)]


def writer_of(llm: LLMRouter, model: str | None = None) -> Writer:
    """Mistral on the console's model when it is one the lab may run (else Mistral's default); without
    Mistral, the active provider."""
    mistral = llm.configs["mistral"]
    if mistral.configured:
        chosen = model if model in llm.allowed("mistral") else mistral.model
        return Writer(llm.client("mistral", chosen), "mistral", chosen)
    return Writer(llm, llm.active, llm.configs[llm.active].model)


@router.get("/options")
async def options(llm: RouterDep, job: JobDep, model: QuestionModel) -> Options:
    writer = writer_of(llm, model)
    return Options(
        layers=dict(LAYER_MIX),
        layer_info=[
            LayerOption(id=layer, label=label, help=help_, auto=LAYER_MIX[layer])
            for layer, (label, help_) in LAYER_INFO.items()
        ],
        categories=category_options(),
        tools=tool_options(),
        groups=[GroupOption(id=g, label=label, help=help_) for g, (label, help_) in TOOL_GROUP_INFO.items()],
        skills=dict(SKILL_LABEL),
        min_size=MIN_SIZE,
        max_size=MAX_SIZE,
        max_follow_ups=MAX_FOLLOW_UPS,
        max_subjects=MAX_SUBJECTS,
        max_instruction=MAX_INSTRUCTION,
        defaults=SetSettings(),
        provider=writer.provider,
        model=writer.model,
        running=job.busy,
    )


class Started(BaseModel):
    set: str


async def _run(job: SetJob, settings: SetSettings, ctx: QuestionGenContext) -> None:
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
    body: SetSettings,
    directory: DirDep,
    job: JobDep,
    llm: RouterDep,
    read_facts: Annotated[FactsReader, Depends(get_facts_reader)],
    runners: Annotated[list[GraphRunner], Depends(get_pipeline_runners)],
    model: QuestionModel,
) -> Started:
    if job.busy:
        raise HTTPException(status_code=409, detail="a question set is already being written")
    if running := busy_graph(runners):
        raise HTTPException(status_code=409, detail=f"a {running} run changes the state: start after it")
    writer = writer_of(llm, model)
    created_at = datetime.now(UTC)
    taken = [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []
    set_id = new_set_id(created_at, body.seed, taken)
    ctx = QuestionGenContext(
        llm=writer.llm,
        read_facts=read_facts,
        out_dir=directory,
        set_id=set_id,
        created_at=created_at,
        provider=writer.provider,
        model=writer.model,
        progress=job,
    )
    job.begin(set_id, body)
    job.task = asyncio.create_task(_run(job, body, ctx))
    return Started(set=set_id)


@router.get("/job")
async def job_view(job: JobDep) -> JobView:
    return job.view()


# ── Sets and threads ────────────────────────────────────────────────────────────────────────────────


def _read(directory: Path, set_id: str) -> QuestionSet:
    try:
        return read_set(directory, set_id)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=f"no question set {set_id!r}") from e


def _writable(directory: Path, set_id: str) -> QuestionSet:
    """The set, to rewrite: 409 for a read-only set, which the console reads and never edits (ADR-074)."""
    current = _read(directory, set_id)
    if (why := refusal(current)) is not None:
        raise HTTPException(status_code=409, detail=why)
    return current


@router.get("/sets")
async def sets(directory: DirDep, settings: Annotated[Settings, Depends(get_settings)]) -> list[SetSummary]:
    """Every set, newest first; a set a newer version of its source replaces is marked `superseded`."""
    if not directory.is_dir():
        return []
    found = list_sets(directory)
    replaced = lineages(settings.repo_dir, found).superseded()
    return [summary(s, superseded=s.set in replaced) for s in found]


class SetImport(BaseModel):
    text: str = Field(description="A set file's YAML, as `GET /sets/{set}` serves it")


class Imported(BaseModel):
    set: SetSummary
    imported_from: ImportedFrom  # the file's id, writer and date, as it said them
    # What the import changed (a golden provider replaced, thread notes cleared), in short English.
    notes: list[str]


@router.post("/sets/import", status_code=201)
async def import_one(body: SetImport, directory: DirDep) -> Imported:
    if len(body.text.encode("utf-8")) > IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"the file is over {IMPORT_BYTES // 1024} KB")
    created_at = datetime.now(UTC)
    taken = [p.stem for p in directory.glob("qs-*.yaml")] if directory.is_dir() else []
    seed = int(hashlib.sha256(body.text.encode("utf-8")).hexdigest()[:8], 16)
    try:
        qs, notes = import_set(body.text, new_set_id(created_at, seed, taken), created_at)
    except SetImportError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    write_set(directory, qs)
    return Imported(set=summary(qs), imported_from=qs.imported_from or ImportedFrom(), notes=notes)


@router.get("/sets/{set_id}")
async def one_set(set_id: str, directory: DirDep) -> QuestionSet:
    return _read(directory, set_id)


class ThreadNote(BaseModel):
    thread_id: str | None = Field(description="The chat thread the question was asked in; null clears it")

    @field_validator("thread_id")
    @classmethod
    def _thread(cls, value: str | None) -> str | None:
        value = (value or "").strip() or None
        if value is not None and not THREAD_ID.match(value):
            raise ValueError("a chat thread id reads chat- then 32 hex digits (the chat's header shows it)")
        return value


@router.put("/sets/{set_id}/questions/{question_id}")
async def note_thread(set_id: str, question_id: str, body: ThreadNote, directory: DirDep) -> SetQuestion:
    current = _writable(directory, set_id)
    question = current.question(question_id)
    if question is None:
        raise HTTPException(status_code=404, detail=f"no question {question_id!r} in {set_id}")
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
async def rename_set(set_id: str, body: TitleNote, directory: DirDep) -> SetSummary:
    current = _writable(directory, set_id)
    current.title, current.title_edited = body.title, True
    write_set(directory, current)
    return summary(current)
