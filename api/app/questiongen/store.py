"""A question set is one YAML file, `evals/assistant/sets/<set>.yaml`, in the assistant eval's question shape.

Each question holds the keys `evals/assistant/questions.yaml` holds (`id`, `layer`, `question` with its
`{name.field}` markers, `bind`, `tools`, `planned`, `figures`, `cite`, `safety`), so the eval runner reads a
set like its own file and re-resolves every handle on the state it runs on (`make eval-assistant SET=<set>`).
The set adds, per question, what the PO needs to ask it by hand and check the answer: `text` (the question
as written on this set's state, ready to paste in the chat), `expected` (the figures and the objects a right
answer states and cites, computed by code on that state), `refs` (the objects it is about) and `thread_id`
(the chat thread the PO asked it in, pasted from the chat's header). Each question also carries its test card
(code's): the skill it tests, the six's calls beside the classic tools, the objects it targets as typed keys,
and, for a follow-up, `conversation` and the question it `follows` (the eval runner asks each question alone,
so it skips those). The file also says how it was made: the settings (layers, follow-ups, tools, subjects) and
the instruction, the model and the prompt versions, the state it read (the analysis and
prioritize runs, the counts), the layers it could not fill and the questions the checks dropped. Its `title`
is a few words the generator wrote for the whole set (None: a set written before titles, or a title refused
twice), which the owner may rewrite (`title_edited`); a set without one is named by its id.

Writes are atomic (a temporary file, then a rename). A set never holds a flagged text (the leak check's
secrets stay in memory) nor an e-mail address.

A **golden set** (TC.19, `provider: golden`) is the lead's: written from `evals/assistant/golden/`, kept in
git and shipped to production with each release (ADR-074). The console reads it, benches it and scores it,
never edits it (`read_only`): its sessions compare over time only while its questions stay as written.
"""

import hashlib
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.graphs.assistant import CHAT_PREFIX
from app.questiongen.subjects import Layer, Safety, SetSettings, Shortfall, Skill

SET_ID = re.compile(r"^qs-\d{8}-\d{6}-[0-9A-F]{4}$")
THREAD_ID = re.compile(rf"^{CHAT_PREFIX}[0-9a-f]{{32}}$")  # `assistant.new_thread_id`
SETS = Path("evals") / "assistant" / "sets"  # under the repository root
TITLE_CHARS = 80
GOLDEN_PROVIDER = "golden"  # the writer of the lead's golden sets: read-only in the console (ADR-074)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExpectedFigure(_Model):
    label: str  # French, as the eval's report names it
    value: str  # the exact number, as code computed it (a decimal point, no trailing zeros)


class ExpectedCite(_Model):
    type: str  # request | theme | feedback | story | backlog | account | module | wiki | doc
    ids: list[int]  # any one of them, as a typed reference; empty for a module (named in the text)
    label: str


class Expected(_Model):
    figures: list[ExpectedFigure] = Field(default_factory=list)
    cites: list[ExpectedCite] = Field(default_factory=list)


class SetQuestion(_Model):
    # The eval's keys (`evals/assistant/scoring.parse_question`).
    id: str
    layer: Layer
    question: str  # with its `{name.field}` markers: the runner fills them on its own state
    bind: dict[str, dict[str, Any]]
    tools: list[str]
    planned: list[str] = Field(default_factory=list)
    figures: list[str] = Field(default_factory=list)
    cite: list[str] = Field(default_factory=list)
    safety: Safety | None = None
    # The set's own.
    angle: str
    text: str  # filled on this set's state: what the PO pastes in the chat
    expected: Expected
    refs: list[str]  # `request:34`, `backlog:17`…: the objects it is about
    thread_id: str | None = None  # the chat thread the PO asked it in
    # Its test card (code's): what it tests, so the workbench can sort results by what fails. A set written
    # before the cards holds the defaults.
    skill: Skill | None = None
    six: list[str] = Field(default_factory=list)  # the six's calls a good answer makes first (ADR-068)
    targets: list[str] = Field(default_factory=list)  # the objects it is about, as typed keys (REQ-34)
    conversation: bool = False  # only makes sense as a turn of a conversation, right after `follows`
    follows: str | None = None  # the question it follows (its id)


class Dropped(_Model):
    index: int
    angle: str
    layer: Layer
    reason: str


class StateRead(_Model):
    """The state a set was written on: ids and counts move when the owner re-runs the analysis."""

    demo_now: datetime
    analysis_run: int | None
    prioritize_run: int | None
    feedback: int
    themes: int
    requests: int
    ranked: int
    stories: int
    backlog: int | None  # None: Plane did not answer, the backlog questions were not asked
    accounts: int
    sections: int


class Usage(_Model):
    """What the provider reported, summed by code. None: a call reported nothing (a partial sum would lie)."""

    calls: int = 0
    input_tokens: int | None = 0
    output_tokens: int | None = 0


class QuestionSet(_Model):
    set: str
    title: str | None = None  # None: named by its id
    title_edited: bool = False  # the owner rewrote the generator's title (or gave one)
    created_at: datetime
    settings: SetSettings
    provider: str
    model: str
    prompts: dict[str, str]  # prompt name → version
    usage: Usage
    seconds: float
    state: StateRead
    shortfall: list[Shortfall] = Field(default_factory=list)
    dropped: list[Dropped] = Field(default_factory=list)
    questions: list[SetQuestion]

    def question(self, question_id: str) -> SetQuestion | None:
        return next((q for q in self.questions if q.id == question_id), None)

    @property
    def read_only(self) -> bool:
        """A golden set: the console never rewrites it (title, thread notes): its sessions stay comparable."""
        return self.provider == GOLDEN_PROVIDER


class SetSummary(BaseModel):
    set: str
    title: str | None
    created_at: datetime
    model: str
    instruction: str | None
    questions: int
    threads: int  # questions with a thread id noted
    layers: dict[str, int]
    dropped: int
    read_only: bool = False  # a golden set (ADR-074)


def summary(qs: QuestionSet) -> SetSummary:
    layers: dict[str, int] = {}
    for q in qs.questions:
        layers[q.layer] = layers.get(q.layer, 0) + 1
    return SetSummary(
        set=qs.set,
        title=qs.title,
        created_at=qs.created_at,
        model=qs.model,
        instruction=qs.settings.instruction,
        questions=len(qs.questions),
        threads=sum(q.thread_id is not None for q in qs.questions),
        layers=layers,
        dropped=len(qs.dropped),
        read_only=qs.read_only,
    )


def clean_title(value: str | None) -> str | None:
    """A title on one line, its spaces folded; None when nothing is left."""
    return " ".join((value or "").split()) or None


# ── Files ───────────────────────────────────────────────────────────────────────────────────────────


class _Dumper(yaml.SafeDumper):
    """Multi-line texts as `|` blocks."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str)


def dump(qs: QuestionSet) -> str:
    data: Any = qs.model_dump(mode="json")
    return yaml.dump(data, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=120)


def path_of(directory: Path, set_id: str) -> Path:
    if not SET_ID.match(set_id):
        raise ValueError(f"not a question set id: {set_id!r}")
    return directory / f"{set_id}.yaml"


def write_set(directory: Path, qs: QuestionSet) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = path_of(directory, qs.set)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(qs), encoding="utf-8")
    tmp.replace(path)
    return path


def read_set(directory: Path, set_id: str) -> QuestionSet:
    path = path_of(directory, set_id)
    return QuestionSet.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def list_sets(directory: Path) -> list[QuestionSet]:
    """Every set file, newest first."""
    sets = [
        QuestionSet.model_validate(yaml.safe_load(p.read_text(encoding="utf-8")))
        for p in directory.glob("qs-*.yaml")
        if SET_ID.match(p.stem)
    ]
    return sorted(sets, key=lambda s: s.created_at, reverse=True)


def new_set_id(created_at: datetime, seed: int, taken: Sequence[str]) -> str:
    """`qs-<date>-<time>-<tag>`; the tag hashes the creation time and the seed, again when already taken."""
    salt = 0
    while True:
        tag = hashlib.sha256(f"{created_at.isoformat()}:{seed}:{salt}".encode()).hexdigest()[:4].upper()
        set_id = f"qs-{created_at:%Y%m%d-%H%M%S}-{tag}"
        if set_id not in taken:
            return set_id
        salt += 1
