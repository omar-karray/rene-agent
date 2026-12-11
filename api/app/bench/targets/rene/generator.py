"""What René's generated questions are about: his `SubjectSource` (`BenchTarget.subjects()`, ADR-120).

The core's frame (`app.bench.sets.generate`) runs the graph; René supplies each piece it asks for:

- **the state** (`read_state`): what his tools read, once (`oracles.load_facts`, read-only);
- **the subjects** (`pick`, `subjects.py`): per layer of his eval, an angle and an object named by a handle,
  seeded; the PO aims a set by layers, golden areas, tools and objects, and may add follow-ups (ADR-070);
- **the calls** (`draft`, `title`, `writer.py`): the question's words, then the set's title, in French, each
  checked by code (rules 2 and 11, prompts `questiongen.md` and `questiongen_title.md`);
- **the question** (`question`): what a right answer holds on the state read, computed by code (the handle
  resolved: the figures, the objects to cite), and its test card (the skill, the tools of both sets, the
  objects it targets, the question a follow-up follows). The model never sees, writes or guesses an expected
  fact (rule 1);
- **who writes** (`writer`): the model the PO picked in the generator's dialog, with its temperature and
  output cap (`parameters`); by default the Mistral client when it is configured, on the model the console
  chose (Settings → Models, `questiongen`), else the active provider. A cloud client's PII masker
  pseudonymises the `<faits>` and restores the question (ADR-058);
- **what waits** (`busy`): a set waits for a pipeline run (ingest, analysis, prioritize, reset) that changes
  the state it would read.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.assistant.checks.oracles import Bound, Facts, cites_of, figures_of, render_text, resolve_all
from app.bench.sets.generate import Call, ParamSpec, Picked, Writer, WriterChoice
from app.bench.sets.model import Expected, ExpectedCite, ExpectedFigure, SetQuestion
from app.bench.targets.rene.questions import StateRead
from app.bench.targets.rene.subjects import ANGLE_BY_KEY, SetSettings, Subject, pick_subjects
from app.bench.targets.rene.writer import (
    PROMPT,
    TITLE_PROMPT,
    QuestionDraft,
    SetTitle,
    question_check,
    question_messages,
    title_check,
    title_messages,
)
from app.core.llm import MAX_OUTPUT_TOKENS, PROVIDERS, LLMRouter, LLMUnavailable, Sampling
from app.domain.keys import KEY_TYPES, format_key
from app.runtime.graph_runs import GraphRunner, busy_graph

FactsReader = Callable[[], Awaitable[Facts]]
ChosenModel = Callable[[], Awaitable[str | None]]  # the Mistral model the console chose, or None


def writer_of(llm: LLMRouter, model: str | None = None) -> Writer:
    """Mistral on the console's model when it is one the lab may run (else Mistral's default); without
    Mistral, the active provider."""
    mistral = llm.configs["mistral"]
    if mistral.configured:
        chosen = model if model in llm.allowed("mistral") else mistral.model
        return Writer(llm.client("mistral", chosen), "mistral", chosen)
    return Writer(llm, llm.active, llm.configs[llm.active].model)


# What the PO may set on the writer's model: the questions are short, one structured call each.
PARAMETERS: tuple[ParamSpec, ...] = (
    ParamSpec(
        name="temperature",
        label="Temperature",
        help="0 words each question the same way for the same subject; higher varies the wording",
        min=0.0,
        max=1.0,
        step=0.05,
        default=0.0,
    ),
    ParamSpec(
        name="max_tokens",
        label="Max output tokens",
        help="The cap on each answer of the model: a question and its title fit well under the default",
        min=256,
        max=MAX_OUTPUT_TOKENS,
        step=64,
        default=MAX_OUTPUT_TOKENS,
        integer=True,
    ),
)


def chosen_writer(llm: LLMRouter, choice: WriterChoice) -> Writer:
    """The PO's model, with its sampling (the route checked both against the bench's models and the specs)."""
    provider = next((p for p in PROVIDERS if p == choice.provider), None)
    if provider is None:
        raise LLMUnavailable(f"{choice.provider}: not a provider of the lab")
    sampling = Sampling(
        temperature=choice.params.get("temperature", 0.0),
        max_tokens=int(choice.params.get("max_tokens", MAX_OUTPUT_TOKENS)),
    )
    return Writer(llm.client(provider, choice.model, sampling), provider, choice.model)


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
        six=list(angle.v2_calls),
        targets=target_keys(refs),
        conversation=follows is not None,
        follows=follows,
    )


def _question(draft: QuestionDraft) -> str:
    return draft.question


def _title(named: SetTitle) -> str:
    return named.title


@dataclass(frozen=True)
class ReneSubjects:
    """René's state, read through his tools' readers; the router that writes; the console's chosen model;
    the pipeline runs a set waits for."""

    facts: FactsReader
    llm: LLMRouter
    chosen: ChosenModel
    runners: Sequence[GraphRunner] = ()

    @property
    def prompts(self) -> Mapping[str, str]:
        return {PROMPT.name: PROMPT.version, TITLE_PROMPT.name: TITLE_PROMPT.version}

    def settings(self, data: Mapping[str, Any]) -> SetSettings:
        return SetSettings.model_validate(data)

    def parameters(self) -> Sequence[ParamSpec]:
        return PARAMETERS

    async def writer(self, choice: WriterChoice | None = None) -> Writer:
        if choice is not None:
            return chosen_writer(self.llm, choice)
        return writer_of(self.llm, await self.chosen())

    async def busy(self) -> str | None:
        return busy_graph(self.runners)

    async def read_state(self) -> Facts:
        return await self.facts()

    def pick(self, settings: SetSettings, state: Facts) -> Picked[Subject]:
        return pick_subjects(settings, state)

    def draft(self, subject: Subject, settings: SetSettings) -> Call[QuestionDraft]:
        messages = question_messages(subject, settings.instruction)
        return Call(QuestionDraft, messages, question_check(subject), _question)

    def title(self, written: Sequence[tuple[Subject, str]], settings: SetSettings) -> Call[SetTitle]:
        messages = title_messages(written, settings.instruction)
        return Call(SetTitle, messages, title_check(settings.instruction), _title)

    def question(
        self, subject: Subject, text: str, state: Facts, number: int, follows: str | None
    ) -> SetQuestion:
        bound = resolve_all(subject.bind, state, where=subject.angle)
        return set_question(subject, text, bound, number, follows)

    def state_read(self, state: Facts) -> dict[str, Any]:
        return state_read(state).model_dump(mode="json")
