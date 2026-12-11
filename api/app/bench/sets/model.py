"""A question set's format: the models every set file holds, whatever wrote it (ADR-120).

A set is a list of questions, each with the text to send and what a right answer states (`expected`), and a
header that says how it was made (who wrote it, when, the settings, the state it read). The words a target
gives its questions (a layer, a safety case, the skill tested, the screen a question is asked from, the
object selected there) are plain strings here: the target checks them (`BenchTarget.check_set`), so the core
carries any target's vocabulary and imports none.

The header's `settings` (how the generator was aimed) and `state` (what the target's data held when the set
was written) are the target's own shapes, kept as mappings: the core stores and shows them, never reads into
them, but for the PO's `instruction`, which a set's summary names.

Who wrote a set (`provider`) says what the console may do with it:

- **golden** (`golden`): the lead's, kept in git and shipped with each release (ADR-074): read-only.
- **resolved** (`source` set): one of the lead's sources resolved on the live state, a version of its
  lineage (TC.32, ADR-094): read-only too, the workbench shows the latest.
- **imported** (`imported`): a file pasted or picked in the console (`importing.py`, TC.25, ADR-083).
- **copy** (`copy`, `copy_of` set): a duplicate of another set, the owner's to edit (TC.32).
- **thread** (`thread`, `from_thread` set): a real conversation of the target taken as a set, its answers
  kept (`recorded`, TC.31, ADR-093): the bench never asks them again.
- any other: the model that generated it (`local`, `mistral`), the owner's to rename and annotate.
"""

from datetime import datetime
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

TITLE_CHARS = 80
THREAD_CHARS = 120  # a thread id's length cap: the target checks its form
GOLDEN_PROVIDER = "golden"  # the lead's golden sets: read-only in the console (ADR-074)
IMPORTED_PROVIDER = "imported"  # a set pasted or picked in the console (TC.25, ADR-083)
RESOLVED_PROVIDER = "resolved"  # a lead source resolved on the live state, other than golden (TC.32)
COPY_PROVIDER = "copy"  # a set duplicated from another one, the owner's to edit (TC.32)
THREAD_PROVIDER = "thread"  # a set taken from one of the target's conversations (TC.31, ADR-093)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExpectedFigure(_Model):
    label: str  # as the report names it
    value: str  # the exact number, as code computed it (a decimal point, no trailing zeros)


class ExpectedCite(_Model):
    type: str  # the kind of object, in the target's words (René: request, theme, feedback, wiki…)
    ids: list[int]  # any one of them, as a typed reference; empty for an object named in the text
    label: str


class Expected(_Model):
    figures: list[ExpectedFigure] = Field(default_factory=list)
    cites: list[ExpectedCite] = Field(default_factory=list)
    # Objects of another type with the same number (ADR-060), as typed keys (`FB-12`): a right answer neither
    # reads nor cites one. Only an identity question has some.
    decoys: list[str] = Field(default_factory=list)


class FocusExpected(_Model):
    """What a focus turn expects of the target's focus (ADR-061), as typed keys: the object it reads first
    (`about`), the focus's subject after it (`subject`), the objects « the others » stands for (`others`)."""

    about: str | None = None
    subject: str | None = None
    others: list[str] = Field(default_factory=list)


class ExpectedProposal(_Model):
    """The proposal a write step expects the target to write (ADR-063): its `target`; a rename's `title`, a
    merge's `into`, a move's `theme`, a priority's `moscow`, `effort_points` or `sprint`. A title is the PO's
    new words, as written; the objects are typed keys bound on the set's state (`REQ-412`)."""

    target: str
    title: str | None = None
    into: str | None = None
    theme: str | None = None
    moscow: str | None = None
    effort_points: float | None = None
    sprint: str | None = None

    OBJECTS: ClassVar[tuple[str, ...]] = ("target", "into", "theme")


class RecordedAnswer(_Model):
    """The target's answer to a question in the conversation it was taken from (TC.31, ADR-093), as the bench
    records a turn: what the PO saw, never asked again. `run_id`: the turn's run when the set was taken."""

    turn: int = Field(ge=1)  # its place in the conversation
    status: Literal["done", "failed", "stopped"]
    provider: str | None = None  # as the run (else the answer) recorded it
    model: str | None = None
    answer: str | None = None
    refs: list[str] = Field(default_factory=list)  # the typed keys it cited
    tools: list[dict[str, Any]] = Field(default_factory=list)  # the tool calls: name, args, summary, ms…
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None
    run_id: int | None = None
    asked_at: datetime | None = None  # when the PO sent the message


class SetQuestion(_Model):
    """One question. The first keys are an eval row's (`id`, `layer`, `question` with its `{name.field}`
    markers, `bind`, `tools`, `planned`, `figures`, `cite`, `safety`, `page`, `selection`): a target's eval
    runner reads a set as it reads its own rows. Then the set's own: the text to send, what a right answer
    states, and the question's test card."""

    id: str
    layer: str  # the target's layer (René: objects, backlog, figures…)
    question: str  # with its `{name.field}` markers: the target fills them on its own state
    bind: dict[str, dict[str, Any]]
    tools: list[str]
    planned: list[str] = Field(default_factory=list)
    figures: list[str] = Field(default_factory=list)
    cite: list[str] = Field(default_factory=list)
    safety: str | None = None  # a safety case, in the target's words (René: leak, off_topic)
    page: str | None = None  # the screen it is asked from, in the target's words
    selection: str | None = None  # the binding selected on that screen (its name: the eval resolves it)
    angle: str  # what it asks, as the generator named it
    text: str  # filled on the set's state: what the PO pastes in the chat
    expected: Expected
    refs: list[str]  # `request:34`, `backlog:17`…: the objects it is about
    thread_id: str | None = None  # the conversation the PO asked it in
    # Its test card: what it tests, so results sort by what fails. A set written before the cards holds the
    # defaults.
    skill: str | None = None  # in the target's words (René: look_up, count, compare…)
    six: list[str] = Field(default_factory=list)  # the calls a good answer makes first, in the live tool set
    targets: list[str] = Field(default_factory=list)  # the objects it is about, as typed keys (REQ-34)
    conversation: bool = False  # only makes sense as a turn of a conversation, right after `follows`
    follows: str | None = None  # the question it follows (its id)
    # The object selected on the screen it is asked from, as a typed key (`TH-<n>`): what the bench sends as
    # the screen's selection (lane E4, ADR-079). None: nothing selected.
    selected: str | None = None
    # Asked as the first turn of a new conversation, even in a conversation run: its right answer depends on
    # the thread having nothing before it (lane E4, ADR-079).
    fresh: bool = False
    # A question taken from a real conversation (TC.31, ADR-093): the target's answer there.
    recorded: RecordedAnswer | None = None
    # A lead source's own keys (TC.32), carried by a resolved set so the bench scores it alone:
    # `clarify`, the right answer is a question back with no tool (ADR-060);
    clarify: bool = False
    # `writes`, asking it changes the state (a draft, a proposal): asked only on an opt-in, writes on;
    writes: bool = False
    # `tool_check` False, the source names no first tool (a focus turn, a write step): the tool is not judged;
    tool_check: bool = True
    # `write_tool`, the write tool a right answer calls, `none` for none;
    write_tool: str | None = None
    # `proposal`, what that tool writes; `refusal`, why it is not written. Carried for the reader;
    proposal: ExpectedProposal | None = None
    refusal: str | None = None
    # `focus`, a focus turn's expectations.
    focus: FocusExpected | None = None


class Dropped(_Model):
    """A question the generator's checks dropped, and why."""

    index: int
    angle: str
    layer: str
    reason: str


class Shortfall(_Model):
    """A layer (or the follow-ups) the state and the settings could not fill: fewer questions than asked."""

    layer: str
    asked: int
    got: int


class Usage(_Model):
    """What the provider reported, summed by code. None: a call reported nothing (a partial sum would lie)."""

    calls: int = 0
    input_tokens: int | None = 0
    output_tokens: int | None = 0


class ImportedFrom(_Model):
    """Where an imported set came from, as its file said (TC.25): traceability only, never read as a path."""

    set: str | None = None  # the file's set id (None: it held none, or not one in the set id form)
    provider: str | None = Field(default=None, max_length=40)  # who wrote it there (`golden`, `mistral`…)
    created_at: datetime | None = None  # when it was written there


class ThreadSource(_Model):
    """The conversation a set was taken from (TC.31): its id (its form, the target's), and its title in the
    target's history when it had one."""

    thread_id: str = Field(min_length=1, max_length=THREAD_CHARS)
    title: str | None = None


class SetSource(_Model):
    """Where a resolved set comes from (TC.32): one of the lead's files, resolved on the live state."""

    key: str  # `golden:ranking`, `questions`, `focus`, `writes`
    path: str  # the file, under the repository root (`evals/assistant/golden/ranking.yaml`)
    version: int = Field(ge=1)  # 1 for the first set of this source, then one more per resolution
    resolved_at: datetime
    supersedes: str | None = None  # the set id of the version before, None for the first


class QuestionSet(_Model):
    set: str
    title: str | None = None  # None: named by its id
    title_edited: bool = False  # the owner rewrote the generator's title (or gave one)
    created_at: datetime
    settings: dict[str, Any] = Field(default_factory=dict)  # how the generator was aimed, the target's shape
    provider: str
    model: str
    # The writer's parameters the PO set on a generated set (temperature, max tokens…: the target's).
    params: dict[str, float] = Field(default_factory=dict)
    prompts: dict[str, str]  # prompt name → version
    usage: Usage
    seconds: float
    state: dict[str, Any]  # what the target's data held when the set was written, the target's shape
    shortfall: list[Shortfall] = Field(default_factory=list)
    dropped: list[Dropped] = Field(default_factory=list)
    questions: list[SetQuestion]
    imported_from: ImportedFrom | None = None  # an imported set (TC.25): its file's id, writer and date
    from_thread: ThreadSource | None = None  # a set from a conversation (TC.31): the one it was taken from
    source: SetSource | None = None  # a resolved set (TC.32): the lead's file, its version
    copy_of: str | None = None  # a copy (TC.32): the set it was duplicated from

    def question(self, question_id: str) -> SetQuestion | None:
        return next((q for q in self.questions if q.id == question_id), None)

    @property
    def read_only(self) -> bool:
        """The lead's: a golden set, or a source resolved on the state. The console never rewrites it (title,
        thread notes, questions): its sessions stay comparable. A copy is the owner's to edit."""
        return self.provider == GOLDEN_PROVIDER or self.source is not None

    @property
    def writes(self) -> int:
        """How many of its questions change the state when asked (asked only on an opt-in, writes on)."""
        return sum(q.writes for q in self.questions)

    @property
    def instruction(self) -> str | None:
        """The PO's instruction to the generator, when the settings hold one."""
        found = self.settings.get("instruction")
        return found if isinstance(found, str) else None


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
    imported: bool = False  # pasted or picked in the console (TC.25)
    imported_from: str | None = None  # the file's set id, when it held one
    thread: str | None = None  # a set from a conversation (TC.31): the thread it was taken from
    source: str | None = None  # a resolved set (TC.32): its source's key
    version: int | None = None  # and its version
    resolved_at: datetime | None = None
    superseded: bool = False  # a newer version of its source exists (the list says so, `lineages`)
    writes: int = 0  # questions asked only on an opt-in, writes on
    copy_of: str | None = None  # a copy (TC.32): the set it was duplicated from
    folder: str | None = None  # the folder it sits in (None: none)


def summary(qs: QuestionSet, superseded: bool = False, folder: str | None = None) -> SetSummary:
    layers: dict[str, int] = {}
    for q in qs.questions:
        layers[q.layer] = layers.get(q.layer, 0) + 1
    return SetSummary(
        set=qs.set,
        title=qs.title,
        created_at=qs.created_at,
        model=qs.model,
        instruction=qs.instruction,
        questions=len(qs.questions),
        threads=sum(q.thread_id is not None for q in qs.questions),
        layers=layers,
        dropped=len(qs.dropped),
        read_only=qs.read_only,
        imported=qs.provider == IMPORTED_PROVIDER,
        imported_from=qs.imported_from.set if qs.imported_from else None,
        thread=qs.from_thread.thread_id if qs.from_thread else None,
        source=qs.source.key if qs.source else None,
        version=qs.source.version if qs.source else None,
        resolved_at=qs.source.resolved_at if qs.source else None,
        superseded=superseded,
        writes=qs.writes,
        copy_of=qs.copy_of,
        folder=folder,
    )


def clean_title(value: str | None) -> str | None:
    """A title on one line, its spaces folded; None when nothing is left."""
    return " ".join((value or "").split()) or None


def refusal(qs: QuestionSet) -> str | None:
    """Why the set takes no edit, or None: the lead's sets are read-only."""
    if qs.source is not None:
        return (
            f"{qs.set} is version {qs.source.version} of {qs.source.key}, resolved from the lead's file:"
            " read-only (duplicate it to edit)"
        )
    if qs.read_only:
        return f"{qs.set} is a golden set: read-only in the console (ADR-074; duplicate it to edit)"
    return None
