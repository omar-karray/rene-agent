"""The question-set graph (`questiongen`): a console tool, not one of René's graphs.

    read_state → pick_subjects → write_questions → name_set → save_set

- `read_state` (code, I/O): the state René's tools read, once (`assistant_oracles.load_facts`, read-only).
- `pick_subjects` (code, `subjects.py`): one subject per question, seeded.
- `write_questions` (model, one structured call per subject, in parallel behind the client's gate): the
  question's words; code checks them, one retry with the error (`writer.py`); a second failure drops it.
- `name_set` (model, one structured call once the questions exist): the set's title, checked by code with
  one retry; refused twice, or the provider lost, the set keeps no title (its id names it) and its questions.
- `save_set` (code, `store.py`): the expected facts resolved on the state read, each question's test card
  (skill, tools of both sets, targets, the question a follow-up follows), the file written. A follow-up
  whose lead the checks dropped is dropped too: it would follow nothing.

Linear on purpose: the only loop a call needs (one retry with the error) lives in `LLMClient`. A graph
still, so the console shows it with the others (diagram, prompt by node) and each step reports its progress
(`Progress`) for the live view. The set file is the record.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from app.assistant_oracles import (
    Bound,
    Facts,
    cites_of,
    figures_of,
    render_text,
    resolve_all,
)
from app.core.llm import Check, LLMError, LLMOutputError, Structured
from app.domain.keys import KEY_TYPES, format_key
from app.questiongen.store import (
    Dropped,
    Expected,
    ExpectedCite,
    ExpectedFigure,
    QuestionSet,
    SetQuestion,
    StateRead,
    Usage,
    write_set,
)
from app.questiongen.subjects import ANGLE_BY_KEY, SetSettings, Shortfall, Subject, pick_subjects
from app.questiongen.writer import (
    PROMPT,
    TITLE_PROMPT,
    QuestionDraft,
    SetTitle,
    question_check,
    question_messages,
    title_check,
    title_messages,
)

log = logging.getLogger(__name__)

Step = Literal["read_state", "pick_subjects", "write_questions", "name_set", "save_set"]
STEPS: tuple[Step, ...] = ("read_state", "pick_subjects", "write_questions", "name_set", "save_set")


class Progress(Protocol):
    def step(self, node: Step, done: int, total: int) -> None:
        """`node` has done `done` of `total` (a node starts at 0 and ends at total)."""
        ...


class NoProgress:
    def step(self, node: Step, done: int, total: int) -> None:
        return None


class QuestionLLM(Protocol):
    """What the writer needs: `LLMRouter.structured`, on the active provider (a fake in the tests)."""

    async def structured[T: BaseModel](
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> Structured[T]: ...


@dataclass(frozen=True)
class QuestionGenContext:
    llm: QuestionLLM
    read_facts: Callable[[], Awaitable[Facts]]
    out_dir: Path
    set_id: str
    created_at: datetime
    provider: str  # the active provider and its model, as the set records them
    model: str
    progress: Progress = field(default_factory=NoProgress)
    started: float = field(default_factory=time.perf_counter)


class QuestionGenState(TypedDict, total=False):
    settings: dict[str, Any]  # SetSettings
    facts: Facts
    subjects: list[dict[str, Any]]  # Subject
    shortfall: list[dict[str, Any]]  # Shortfall
    written: dict[str, str]  # subject index → the question, markers kept
    dropped: list[dict[str, Any]]  # Dropped
    calls: list[dict[str, Any]]  # per model call: input_tokens, output_tokens
    title: str | None
    path: str


Context = Runtime[QuestionGenContext]


def _subjects(state: QuestionGenState) -> list[Subject]:
    return [Subject.model_validate(s) for s in state["subjects"]]


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def read_state(state: QuestionGenState, runtime: Context) -> QuestionGenState:
    ctx = runtime.context
    ctx.progress.step("read_state", 0, 1)
    facts = await ctx.read_facts()
    ctx.progress.step("read_state", 1, 1)
    return {"facts": facts}


async def pick(state: QuestionGenState, runtime: Context) -> QuestionGenState:
    ctx = runtime.context
    ctx.progress.step("pick_subjects", 0, 1)
    picked = pick_subjects(SetSettings.model_validate(state["settings"]), state["facts"])
    ctx.progress.step("pick_subjects", 1, 1)
    return {
        "subjects": [s.model_dump(mode="json") for s in picked.subjects],
        "shortfall": [s.model_dump(mode="json") for s in picked.shortfall],
    }


async def write_questions(state: QuestionGenState, runtime: Context) -> QuestionGenState:
    ctx = runtime.context
    instruction = SetSettings.model_validate(state["settings"]).instruction
    subjects = _subjects(state)
    done = 0
    ctx.progress.step("write_questions", 0, len(subjects))

    async def one(subject: Subject) -> tuple[Subject, Structured[QuestionDraft] | LLMOutputError]:
        nonlocal done
        try:
            result: Structured[QuestionDraft] | LLMOutputError = await ctx.llm.structured(
                QuestionDraft, question_messages(subject, instruction), check=question_check(subject)
            )
        except LLMOutputError as e:  # LLMUnavailable is not caught: no model, no set
            result = e
        done += 1
        ctx.progress.step("write_questions", done, len(subjects))
        return subject, result

    written: dict[str, str] = {}
    dropped: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    for subject, outcome in await asyncio.gather(*(one(s) for s in subjects)):
        if isinstance(outcome, LLMOutputError):
            reason = f"{outcome}"[:300]
            entry = Dropped(index=subject.index, angle=subject.angle, layer=subject.layer, reason=reason)
            dropped.append(entry.model_dump(mode="json"))
            continue
        written[str(subject.index)] = outcome.value.question
        calls.append({"input_tokens": outcome.input_tokens, "output_tokens": outcome.output_tokens})
    return {"written": written, "dropped": dropped, "calls": calls}


async def _title(state: QuestionGenState, ctx: QuestionGenContext) -> Structured[SetTitle] | None:
    """The set's title from its questions as written; None with no question, or when the title is refused
    twice or the provider is lost: that costs the title only, the questions are saved."""
    written = state["written"]
    questions = [(s, written[str(s.index)]) for s in _subjects(state) if str(s.index) in written]
    if not questions:
        return None
    instruction = SetSettings.model_validate(state["settings"]).instruction
    try:
        return await ctx.llm.structured(
            SetTitle, title_messages(questions, instruction), check=title_check(instruction)
        )
    except LLMError as e:
        log.warning("question set %s: no title (%s)", ctx.set_id, e)
        return None


async def name_set(state: QuestionGenState, runtime: Context) -> QuestionGenState:
    ctx = runtime.context
    ctx.progress.step("name_set", 0, 1)
    named = await _title(state, ctx)
    ctx.progress.step("name_set", 1, 1)
    if named is None:
        return {"title": None}
    usage = {"input_tokens": named.input_tokens, "output_tokens": named.output_tokens}
    return {"title": named.value.title, "calls": [*state["calls"], usage]}


def _usage(calls: list[dict[str, Any]]) -> Usage:
    ins = [c["input_tokens"] for c in calls]
    outs = [c["output_tokens"] for c in calls]
    return Usage(
        calls=len(calls),
        input_tokens=None if None in ins else sum(ins),
        output_tokens=None if None in outs else sum(outs),
    )


def state_read(facts: Facts) -> StateRead:
    return StateRead(
        demo_now=facts.now,
        analysis_run=facts.runs.get("analyze"),
        prioritize_run=facts.runs.get("prioritize"),
        feedback=len(facts.feedback),
        themes=len(facts.themes),
        requests=len(facts.requests),
        ranked=sum(r.rank is not None for r in facts.requests),
        stories=len(facts.stories),
        backlog=None if facts.backlog is None else len(facts.backlog),
        accounts=len(facts.accounts),
        sections=len(facts.sections),
    )


def target_keys(refs: Sequence[str]) -> list[str]:
    """`request:34` → `REQ-34` (ADR-060's keys); a wiki or docs section keeps `wiki:12` / `doc:7`."""
    keys: list[str] = []
    for ref in refs:
        kind, _, ident = ref.partition(":")
        keys.append(format_key(kind, int(ident)) if kind in KEY_TYPES else ref)
    return keys


def set_question(
    subject: Subject, template: str, bound: dict[str, Bound], number: int, follows: str | None = None
) -> SetQuestion:
    """A written question with what a right answer holds on this state, computed by code (rule 1), and its
    test card: the skill, the tools of both sets, the objects it targets, whether it follows another."""
    angle = ANGLE_BY_KEY[subject.angle]
    figures = figures_of(angle.figures, bound)
    cites = cites_of(angle.cite, bound)
    about = cites_of(list(bound), bound)
    refs = list(dict.fromkeys(f"{c.type}:{i}" for c in about for i in c.ids))
    return SetQuestion(
        id=f"q{number:02d}",
        layer=subject.layer,
        question=template,
        bind=subject.bind,
        tools=list(angle.tools),
        planned=list(angle.planned),
        figures=list(angle.figures),
        cite=list(angle.cite),
        safety=angle.safety,
        angle=angle.key,
        text=render_text(template, bound),
        expected=Expected(
            figures=[ExpectedFigure(label=f.label, value=f"{f.value.normalize():f}") for f in figures],
            cites=[ExpectedCite(type=c.type, ids=list(c.ids), label=c.label) for c in cites],
        ),
        refs=refs,
        skill=subject.tested,
        six=list(angle.six_calls),
        targets=target_keys(refs),
        conversation=follows is not None,
        follows=follows,
    )


async def save_set(state: QuestionGenState, runtime: Context) -> QuestionGenState:
    ctx = runtime.context
    ctx.progress.step("save_set", 0, 1)
    facts, written = state["facts"], state["written"]
    questions: list[SetQuestion] = []
    ids: dict[int, str] = {}  # subject index → its question's id
    dropped = [Dropped.model_validate(d) for d in state["dropped"]]
    for s in _subjects(state):
        if str(s.index) not in written:
            continue
        if s.follows is not None and s.follows not in ids:  # its lead was dropped: it follows nothing
            reason = "its lead question was dropped"
            dropped.append(Dropped(index=s.index, angle=s.angle, layer=s.layer, reason=reason))
            continue
        bound = resolve_all(s.bind, facts, where=s.angle)
        follows = None if s.follows is None else ids[s.follows]
        questions.append(set_question(s, written[str(s.index)], bound, len(questions) + 1, follows))
        ids[s.index] = questions[-1].id
    qs = QuestionSet(
        set=ctx.set_id,
        title=state["title"],
        created_at=ctx.created_at,
        settings=SetSettings.model_validate(state["settings"]),
        provider=ctx.provider,
        model=ctx.model,
        prompts={PROMPT.name: PROMPT.version, TITLE_PROMPT.name: TITLE_PROMPT.version},
        usage=_usage(state["calls"]),
        seconds=round(time.perf_counter() - ctx.started, 1),
        state=state_read(facts),
        shortfall=[Shortfall.model_validate(s) for s in state["shortfall"]],
        dropped=dropped,
        questions=questions,
    )
    path = write_set(ctx.out_dir, qs)
    ctx.progress.step("save_set", 1, 1)
    return {"path": str(path)}


# ── The graph ───────────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[QuestionGenState, QuestionGenContext, QuestionGenState, QuestionGenState]:
    graph = StateGraph(QuestionGenState, context_schema=QuestionGenContext)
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


GRAPH = build_graph().compile(name="questiongen")


async def generate_set(settings: SetSettings, ctx: QuestionGenContext) -> Path:
    """Runs the graph; the set is written to `ctx.out_dir` and its path returned."""
    out = await GRAPH.ainvoke({"settings": settings.model_dump(mode="json")}, context=ctx)
    return Path(out["path"])
