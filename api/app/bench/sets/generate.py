"""The question generator's frame (`questiongen`): a set written by a model about what the target offers.

    read_state → pick_subjects → write_questions → name_set → save_set

What the questions are about is the target's (`BenchTarget.subjects()`, a `SubjectSource`); how they are
written is the frame's, the same for any target:

- `read_state` (the source, I/O): the state the questions are about, read once.
- `pick_subjects` (the source, code): one subject per question, seeded (the same state, settings and seed
  give the same subjects, rule 13), and the layers it could not fill.
- `write_questions` (the model, one structured call per subject, in parallel behind the client's gate): the
  source says what to send and how to check the answer (`Call`); the client gives one retry with the error
  fed back (rule 2); a second failure drops the question and the set says why.
- `name_set` (the model, one structured call once the questions exist): the set's title, checked the same
  way; refused twice, or the provider lost, the set keeps no title (its id names it) and its questions.
- `save_set` (the source computes, the frame writes): each written question with what a right answer holds
  on the state read (code's, never the model's, rule 1), the file written; for the console, not written:
  the set is a draft the PO shapes and saves (`draft_set`, `drafts.py`). A follow-up whose lead the checks
  dropped is dropped too: it would follow nothing.

Linear on purpose: the only loop a call needs (one retry with the error) lives in `LLMClient`. A graph still,
so the console shows it with the others and each step reports its progress (`Progress`) for the live view.
The set file is the record.

Before it runs, the console shows the PO what will be sent (`preview`): the state read, the subjects picked,
each call's messages rendered exactly as the source words them, with no model called (the title's call with
placeholders where the questions will be, since it reads them once written). The PO also picks the model that
writes (one of the target's `models()`) and its parameters, as the source declares them (`ParamSpec`:
temperature, max tokens…); the set records both.
"""

import asyncio
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, ConfigDict, Field

from app.bench.sets.files import write_set
from app.bench.sets.model import Dropped, QuestionSet, SetQuestion, Shortfall, Usage
from app.core.llm import Check, LLMError, LLMOutputError, Structured

log = logging.getLogger(__name__)

GRAPH_NAME = "questiongen"  # as the console lists it and the model settings name its writer
Step = Literal["read_state", "pick_subjects", "write_questions", "name_set", "save_set"]
STEPS: tuple[Step, ...] = ("read_state", "pick_subjects", "write_questions", "name_set", "save_set")


class GenSettings(BaseModel):
    """What any generator's settings hold: the seed. A target's settings add their own (René: the layers,
    the categories, the tools, the PO's instruction)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    seed: int = Field(default=1, ge=0, le=2**31 - 1)


class Subject(BaseModel):
    """One question to write, as the frame reads it: its number in the set, its angle and layer (a dropped
    question says them), and the subject it follows (its index), for a follow-up. A target's subjects add
    what its prompt needs."""

    model_config = ConfigDict(frozen=True)

    index: int  # 1-based, the question's number in the set
    angle: str
    layer: str
    follows: int | None = None


@dataclass(frozen=True)
class Picked[S: Subject]:
    subjects: Sequence[S]
    shortfall: Sequence[Shortfall]


@dataclass(frozen=True)
class Call[T: BaseModel]:
    """One structured call: the schema, the messages, code's check (one retry with its error), and the
    text read off the answer."""

    schema: type[T]
    messages: Sequence[BaseMessage]
    check: Check[T] | None
    text: Callable[[T], str]


class StructuredLLM(Protocol):
    """What the writer needs: `LLMRouter.structured`, on the provider that writes (a fake in the tests)."""

    async def structured[T: BaseModel](
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> Structured[T]: ...


class ParamSpec(BaseModel):
    """A parameter of the writer's model the source lets the PO set: its bounds, its step, its default."""

    model_config = ConfigDict(frozen=True)

    name: str  # as the source reads it (`temperature`, `max_tokens`)
    label: str
    help: str
    min: float
    max: float
    step: float
    default: float
    integer: bool = False


class WriterChoice(BaseModel):
    """The model that writes a set, as the PO picked it, and its parameters (by `ParamSpec.name`)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str
    model: str
    params: dict[str, float] = Field(default_factory=dict)


def checked_params(specs: Sequence[ParamSpec], given: Mapping[str, float]) -> dict[str, float]:
    """Every declared parameter, the PO's value within its bounds or its default; `ValueError` for a name the
    source does not declare or a value out of bounds."""
    known = {p.name: p for p in specs}
    if unknown := sorted(set(given) - set(known)):
        raise ValueError(f"parameters not declared by the generator: {', '.join(unknown)}")
    out: dict[str, float] = {}
    for p in specs:
        value = float(given.get(p.name, p.default))
        if not p.min <= value <= p.max:
            raise ValueError(f"{p.name}: {value:g} is outside {p.min:g} to {p.max:g}")
        out[p.name] = float(round(value)) if p.integer else value
    return out


@dataclass(frozen=True)
class Writer:
    """Who writes the questions: the client, its provider and model, as the set records them."""

    llm: StructuredLLM
    provider: str
    model: str


class SubjectSource[C: GenSettings, F, S: Subject](Protocol):
    """What a target's generated questions are about (`BenchTarget.subjects()`): its settings, its state,
    its subjects, the calls that word them and the questions they become."""

    @property
    def prompts(self) -> Mapping[str, str]:
        """The prompts its calls send, name → version, as the set records them."""
        ...

    def settings(self, data: Mapping[str, Any]) -> C:
        """The PO's settings, validated (raises `pydantic.ValidationError`)."""
        ...

    def parameters(self) -> Sequence[ParamSpec]:
        """The writer's parameters the PO may set (none: the model's defaults)."""
        ...

    async def writer(self, choice: WriterChoice | None = None) -> Writer:
        """Who writes: the PO's choice (its parameters already checked), else the source's default."""
        ...

    async def busy(self) -> str | None:
        """What changes the state a set would read now (a run's name), or None: a set waits for it."""
        ...

    async def read_state(self) -> F: ...

    def pick(self, settings: C, state: F) -> Picked[S]: ...

    def draft(self, subject: S, settings: C) -> Call[Any]:
        """The call that words one question."""
        ...

    def title(self, written: Sequence[tuple[S, str]], settings: C) -> Call[Any]:
        """The call that names the set, from its questions as written."""
        ...

    def question(self, subject: S, text: str, state: F, number: int, follows: str | None) -> SetQuestion:
        """A written question with what a right answer holds on the state (code's) and its test card."""
        ...

    def state_read(self, state: F) -> dict[str, Any]:
        """What the state held, as the set records it."""
        ...


class Progress(Protocol):
    def step(self, node: Step, done: int, total: int) -> None:
        """`node` has done `done` of `total` (a node starts at 0 and ends at total)."""
        ...


class NoProgress:
    def step(self, node: Step, done: int, total: int) -> None:
        return None


@dataclass(frozen=True)
class GenContext:
    source: SubjectSource[Any, Any, Any]
    llm: StructuredLLM
    out_dir: Path | None  # None: the set is not written, the caller keeps it (a draft, `drafts.py`)
    set_id: str
    created_at: datetime
    provider: str  # the writer's provider and model, as the set records them
    model: str
    progress: Progress = field(default_factory=NoProgress)
    folder: str | None = None  # where the set lands (None: no folder)
    params: Mapping[str, float] = field(
        default_factory=dict
    )  # the writer's parameters, as the set records them
    started: float = field(default_factory=time.perf_counter)


class GenState(TypedDict, total=False):
    settings: Any  # the source's settings
    state: Any  # the source's state
    subjects: list[Any]  # the source's subjects
    shortfall: list[Shortfall]
    written: dict[int, str]  # subject index → the question as written
    dropped: list[Dropped]
    calls: list[tuple[int | None, int | None]]  # per model call: input and output tokens
    title: str | None
    path: str
    made: QuestionSet  # the set as written (or, for a draft, as it would be)


Context = Runtime[GenContext]


async def _call(llm: StructuredLLM, call: Call[Any]) -> tuple[str, tuple[int | None, int | None]]:
    result = await llm.structured(call.schema, call.messages, check=call.check)
    return call.text(result.value), (result.input_tokens, result.output_tokens)


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def read_state(state: GenState, runtime: Context) -> GenState:
    ctx = runtime.context
    ctx.progress.step("read_state", 0, 1)
    read = await ctx.source.read_state()
    ctx.progress.step("read_state", 1, 1)
    return {"state": read}


async def pick(state: GenState, runtime: Context) -> GenState:
    ctx = runtime.context
    ctx.progress.step("pick_subjects", 0, 1)
    picked = ctx.source.pick(state["settings"], state["state"])
    ctx.progress.step("pick_subjects", 1, 1)
    return {"subjects": list(picked.subjects), "shortfall": list(picked.shortfall)}


async def write_questions(state: GenState, runtime: Context) -> GenState:
    ctx = runtime.context
    subjects: list[Subject] = state["subjects"]
    done = 0
    ctx.progress.step("write_questions", 0, len(subjects))

    async def one(
        subject: Subject,
    ) -> tuple[Subject, tuple[str, tuple[int | None, int | None]] | LLMOutputError]:
        nonlocal done
        outcome: tuple[str, tuple[int | None, int | None]] | LLMOutputError
        try:
            outcome = await _call(ctx.llm, ctx.source.draft(subject, state["settings"]))
        except LLMOutputError as e:  # LLMUnavailable is not caught: no model, no set
            outcome = e
        done += 1
        ctx.progress.step("write_questions", done, len(subjects))
        return subject, outcome

    written: dict[int, str] = {}
    dropped: list[Dropped] = []
    calls: list[tuple[int | None, int | None]] = []
    for subject, outcome in await asyncio.gather(*(one(s) for s in subjects)):
        if isinstance(outcome, LLMOutputError):
            reason = f"{outcome}"[:300]
            dropped.append(
                Dropped(index=subject.index, angle=subject.angle, layer=subject.layer, reason=reason)
            )
            continue
        written[subject.index], usage = outcome
        calls.append(usage)
    return {"written": written, "dropped": dropped, "calls": calls}


async def name_set(state: GenState, runtime: Context) -> GenState:
    """The set's title from its questions as written; none with no question, or when the title is refused
    twice or the provider is lost: that costs the title only, the questions are saved."""
    ctx = runtime.context
    ctx.progress.step("name_set", 0, 1)
    written = state["written"]
    questions = [(s, written[s.index]) for s in state["subjects"] if s.index in written]
    named: tuple[str, tuple[int | None, int | None]] | None = None
    if questions:
        try:
            named = await _call(ctx.llm, ctx.source.title(questions, state["settings"]))
        except LLMError as e:
            log.warning("question set %s: no title (%s)", ctx.set_id, e)
    ctx.progress.step("name_set", 1, 1)
    if named is None:
        return {"title": None}
    title, usage = named
    return {"title": title, "calls": [*state["calls"], usage]}


def _usage(calls: Sequence[tuple[int | None, int | None]]) -> Usage:
    ins = [c[0] for c in calls]
    outs = [c[1] for c in calls]
    return Usage(
        calls=len(calls),
        input_tokens=None if None in ins else sum(i or 0 for i in ins),
        output_tokens=None if None in outs else sum(o or 0 for o in outs),
    )


async def save_set(state: GenState, runtime: Context) -> GenState:
    ctx = runtime.context
    ctx.progress.step("save_set", 0, 1)
    source, read, written = ctx.source, state["state"], state["written"]
    questions: list[SetQuestion] = []
    ids: dict[int, str] = {}  # subject index → its question's id
    dropped = list(state["dropped"])
    for s in state["subjects"]:
        if s.index not in written:
            continue
        if s.follows is not None and s.follows not in ids:  # its lead was dropped: it follows nothing
            reason = "its lead question was dropped"
            dropped.append(Dropped(index=s.index, angle=s.angle, layer=s.layer, reason=reason))
            continue
        follows = None if s.follows is None else ids[s.follows]
        questions.append(source.question(s, written[s.index], read, len(questions) + 1, follows))
        ids[s.index] = questions[-1].id
    qs = QuestionSet(
        set=ctx.set_id,
        title=state["title"],
        created_at=ctx.created_at,
        settings=state["settings"].model_dump(mode="json"),
        provider=ctx.provider,
        model=ctx.model,
        params=dict(ctx.params),
        prompts=dict(source.prompts),
        usage=_usage(state["calls"]),
        seconds=round(time.perf_counter() - ctx.started, 1),
        state=source.state_read(read),
        shortfall=state["shortfall"],
        dropped=dropped,
        questions=questions,
    )
    path = "" if ctx.out_dir is None else str(write_set(ctx.out_dir, qs, ctx.folder))
    ctx.progress.step("save_set", 1, 1)
    return {"path": path, "made": qs}


# ── The graph ───────────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[GenState, GenContext, GenState, GenState]:
    graph = StateGraph(GenState, context_schema=GenContext)
    graph.add_node("read_state", read_state)
    graph.add_node("pick_subjects", pick)
    graph.add_node("write_questions", write_questions)
    graph.add_node("name_set", name_set)
    graph.add_node("save_set", save_set)
    graph.add_edge(START, "read_state")
    graph.add_edge("read_state", "pick_subjects")
    graph.add_edge("pick_subjects", "write_questions")
    graph.add_edge("write_questions", "name_set")
    graph.add_edge("name_set", "save_set")
    graph.add_edge("save_set", END)
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)


async def generate_set(settings: GenSettings, ctx: GenContext) -> Path:
    """Runs the graph; the set is written to `ctx.out_dir` and its path returned."""
    if ctx.out_dir is None:
        raise ValueError("generate_set writes the set: give it a directory, or call draft_set")
    out = await GRAPH.ainvoke({"settings": settings}, context=ctx)
    return Path(out["path"])


async def draft_set(settings: GenSettings, ctx: GenContext) -> QuestionSet:
    """Runs the graph and writes nothing: the set, for the PO to shape before saving it."""
    out = await GRAPH.ainvoke({"settings": settings}, context=replace(ctx, out_dir=None))
    made: QuestionSet = out["made"]
    return made


# ── The preview: what will be sent, no model called ─────────────────────────────────────────────────

ROLES = {"system": "system", "human": "user", "ai": "assistant"}
TITLE_PLACEHOLDER = "[question {n}, as the model writes it]"


class SentMessage(BaseModel):
    role: str  # system, user, assistant
    content: str


class PreviewCall(BaseModel):
    """One call as it will be sent: the question it words (`index`, `angle`, `layer`, `follows`), or the
    set's title (`index` None)."""

    index: int | None
    angle: str | None
    layer: str | None
    follows: int | None = None
    schema_name: str  # the structured output asked for
    messages: list[SentMessage]


class PromptPreview(BaseModel):
    questions: list[PreviewCall]  # one per subject picked, in order
    title: PreviewCall | None  # placeholders where the written questions go; None: nothing to name
    shortfall: list[Shortfall]
    prompts: dict[str, str]


def _sent(messages: Sequence[BaseMessage]) -> list[SentMessage]:
    return [SentMessage(role=ROLES.get(m.type, m.type), content=str(m.content)) for m in messages]


async def preview(source: SubjectSource[Any, Any, Any], settings: GenSettings) -> PromptPreview:
    """The calls the set will make, rendered on the state read now: the subjects are seeded, so the same
    state, settings and seed send these words. No model is called."""
    state = await source.read_state()
    picked = source.pick(settings, state)
    questions = []
    for subject in picked.subjects:
        call = source.draft(subject, settings)
        questions.append(
            PreviewCall(
                index=subject.index,
                angle=subject.angle,
                layer=subject.layer,
                follows=subject.follows,
                schema_name=call.schema.__name__,
                messages=_sent(call.messages),
            )
        )
    title = None
    if picked.subjects:
        written = [(s, TITLE_PLACEHOLDER.format(n=s.index)) for s in picked.subjects]
        call = source.title(written, settings)
        title = PreviewCall(
            index=None,
            angle=None,
            layer=None,
            schema_name=call.schema.__name__,
            messages=_sent(call.messages),
        )
    return PromptPreview(
        questions=questions, title=title, shortfall=list(picked.shortfall), prompts=dict(source.prompts)
    )
