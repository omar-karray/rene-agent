"""A question set is one YAML file, `evals/assistant/sets/<set>.yaml`, in the assistant eval's question shape.

Each question holds the keys `evals/assistant/questions.yaml` holds (`id`, `layer`, `question` with its
`{name.field}` markers, `bind`, `tools`, `planned`, `figures`, `cite`, `safety`), the shape the bench's
resolver reads (`app/bench/targets/rene/resolve.py`); `make eval-assistant SET=<set>` asks a set as
written, on the bench.
The set adds, per question, what the PO needs to ask it by hand and check the answer: `text` (the question
as written on this set's state, ready to paste in the chat), `expected` (the figures and the objects a right
answer states and cites, computed by code on that state), `refs` (the objects it is about) and `thread_id`
(the chat thread the PO asked it in, pasted from the chat's header). Each question also carries its test card
(code's): the skill it tests, the six's calls beside the classic tools, the objects it targets as typed keys,
and, for a follow-up, `conversation` and the question it `follows` (the eval runner asks each question alone,
so it skips those). A question asked from a screen keeps the eval's `page` and `selection` and the selected
object's key (`selected`), which the bench sends as the app sends its screen; a `fresh` one is asked as the
first turn of a new conversation (lane E4, ADR-079). The file also says how it was made: the settings
(layers, follow-ups, tools, subjects) and the instruction, the model and the prompt versions, the state it
read (the analysis and prioritize runs, the counts), the layers it could not fill and the questions the checks
dropped. Its `title` is a few words the generator wrote for the whole set (None: a set written before titles,
or a title refused twice), which the owner may rewrite (`title_edited`); a set without one is named by its id.

Writes are atomic (a temporary file, then a rename). A set never holds a flagged text (the leak check's
secrets stay in memory) nor an e-mail address.

A **golden set** (TC.19, `provider: golden`) is the lead's: written from `evals/assistant/golden/`, kept in
git and shipped to production with each release (ADR-074). The console reads it, benches it and scores it,
never edits it (`read_only`): its sessions compare over time only while its questions stay as written.

An **imported set** (TC.25, `provider: imported`, ADR-083) is a set file the owner pasted or picked in the
workbench (`import_set`): parsed safely, validated against this model, given a new id (never the file's, so
nothing is overwritten), its file's id, writer and date kept in `imported_from`. An import never makes a
golden set: a file saying `provider: golden` becomes `imported` like any other. Its expected facts stay as the
file wrote them (no re-resolution on this state); its thread notes are cleared (another state's threads). A
set from a conversation keeps its recording and its thread, its run ids cleared (another database's runs).

A **set from a conversation** (TC.31, `provider: thread`, ADR-093) is one of René's real threads, read by
code (`app.bench.targets.rene.recording`): the PO's messages in order are its questions (each with the
screen it was sent
from), and each question keeps René's answer in that thread (`recorded`: the text, the tool chips, the model,
the time and tokens, the run). Its `from_thread` names the thread. Code expects nothing of its questions (no
tool, no figure, no cite): the PO judges. The workbench shows the recording as René A of every session on
it, never asked again; René B replays the questions in one conversation.

A **resolved set** (TC.32, ADR-094) is one of the lead's sources (a golden file, `questions.yaml`,
`focus.yaml`, `writes.yaml`) resolved on the live state by `app.bench.targets.rene.resolve`: its `source`
names the file,
the version, when it was resolved and the set it supersedes. Read-only like a golden set (the lead's words);
older versions stay (sessions point at them), the workbench shows the latest. A question that writes
(`writes`) is asked only on an explicit opt-in, and only while `ASSISTANT_WRITES` is on.

A **copy** (TC.32, `provider: copy`) is a new set made from any other (`copy_of`): the owner's to edit (a
question's text, its expected figures and cites, questions added or removed, the title).
"""

import hashlib
import re
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.assistant.graph.state import Page, PageContext, Selection
from app.assistant.refs import RECORD_TYPES, RefError, parse_ref
from app.assistant.turn import CHAT_PREFIX
from app.bench.targets.rene.subjects import Safety, SetLayer, SetSettings, Shortfall, Skill
from app.core.redaction import EMAIL
from app.core.yaml_io import safe_load

SET_ID = re.compile(r"^qs-\d{8}-\d{6}-[0-9A-F]{4}$")
THREAD_ID = re.compile(rf"^{CHAT_PREFIX}[0-9a-f]{{32}}$")  # `assistant.new_thread_id`
SETS = Path("evals") / "assistant" / "sets"  # under the repository root
TITLE_CHARS = 80
GOLDEN_PROVIDER = "golden"  # the writer of the lead's golden sets: read-only in the console (ADR-074)
IMPORTED_PROVIDER = "imported"  # a set pasted or picked in the workbench (TC.25, ADR-083)
RESOLVED_PROVIDER = "resolved"  # a lead source resolved on the live state, other than golden (TC.32)
COPY_PROVIDER = "copy"  # a set duplicated from another one, the owner's to edit (TC.32)
THREAD_PROVIDER = "thread"  # a set taken from one of René's threads (TC.31, ADR-093)
IMPORTED_TITLE = "Imported set"  # an imported file's title when it holds none
IMPORT_BYTES = 256 * 1024  # an imported file's size cap (a generated set of 40 questions is far under it)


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
    # Objects of another type with the same number (ADR-060), as typed keys (`FB-12`): a right answer neither
    # reads nor cites one. Only an identity question has some.
    decoys: list[str] = Field(default_factory=list)


class FocusExpected(_Model):
    """What a turn of a `focus.yaml` script expects of René's focus (ADR-061), as typed keys: the object it
    reads first (`about`), the focus's subject after it (`subject`), the objects « les autres » stands for
    (`others`, still in the working set). Checked by code on the turn's calls and its run's focus."""

    about: str | None = None
    subject: str | None = None
    others: list[str] = Field(default_factory=list)


class ExpectedProposal(_Model):
    """The proposal a write step expects René's tool to write (`writes.yaml`'s `expect_proposal`, ADR-063):
    its `target`, and a rename's `title`, a merge's `into`, a move's `theme`, a priority's `moscow`,
    `effort_points` or `sprint`. A title is the PO's new words, as written; the objects are typed keys bound
    on the set's state (`REQ-412`), binding names in a source row (`app.bench.targets.rene.sources`)."""

    target: str
    title: str | None = None
    into: str | None = None
    theme: str | None = None
    moscow: str | None = None
    effort_points: float | None = None
    sprint: str | None = None

    OBJECTS: ClassVar[tuple[str, ...]] = ("target", "into", "theme")


class RecordedAnswer(_Model):
    """René's answer to a question in the thread it was taken from (TC.31, ADR-093), as the workbench records
    a turn (`bench.model.filled`): what the PO saw, read by code, never asked again. `run_id`: the turn's run
    row when the set was taken (the tool set and the model calls are read from it while it exists)."""

    turn: int = Field(ge=1)  # its place in the thread
    status: Literal["done", "failed", "stopped"]
    provider: str | None = None  # as the run (else the answer) recorded it
    model: str | None = None
    answer: str | None = None
    refs: list[str] = Field(default_factory=list)  # the typed keys it cited
    tools: list[dict[str, Any]] = Field(
        default_factory=list
    )  # the chips: name, args, summary, ms, error, auto
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None
    run_id: int | None = None
    asked_at: datetime | None = None  # when the PO sent the message


class SetQuestion(_Model):
    # The eval's keys, as a lead source writes them (`app/bench/sources.SourceQuestion`).
    id: str
    layer: SetLayer
    question: str  # with its `{name.field}` markers: the runner fills them on its own state
    bind: dict[str, dict[str, Any]]
    tools: list[str]
    planned: list[str] = Field(default_factory=list)
    figures: list[str] = Field(default_factory=list)
    cite: list[str] = Field(default_factory=list)
    safety: Safety | None = None
    page: Page | None = None  # the screen it is asked from, as the API names it (`/analyse` is `insights`)
    selection: str | None = None  # the binding selected on that screen (its name: the eval resolves it)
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
    # The selection resolved on this set's state, as a typed key (`TH-<n>`): what the bench sends as the
    # screen's selection (lane E4, ADR-079). None: nothing selected.
    selected: str | None = None
    # Asked as the first turn of a new conversation, even in a conversation run: its right answer depends on
    # the thread having nothing before it (« et pour l'autre ? » with no subject; lane E4, ADR-079).
    fresh: bool = False
    # A question taken from one of René's threads (TC.31, ADR-093): his answer there, deck A of every session.
    recorded: RecordedAnswer | None = None
    # The lead sources' own keys (TC.32), carried by the resolved set so the bench scores it alone:
    # `clarify`, the right answer is a question back with no tool (`questions.yaml`, ADR-060);
    clarify: bool = False
    # `writes`, asking it changes the state (a draft, a proposal): asked only on an opt-in, writes on;
    writes: bool = False
    # `tool_check` False, the source names no first tool (a focus turn, a write step): the tool is not judged;
    tool_check: bool = True
    # `write_tool`, the write tool a right answer calls (`writes.yaml`'s `expect_tool`), `none` for none;
    write_tool: str | None = None
    # `proposal`, what that tool writes, on this set's objects; `refusal`, why it is not written (a guard of
    # René's tools or the service's refusal: `bug`, `has_story`…). Carried for the reader, not scored yet;
    proposal: ExpectedProposal | None = None
    refusal: str | None = None
    # `focus`, a focus turn's expectations (`focus.yaml`).
    focus: FocusExpected | None = None

    @field_validator("selected")
    @classmethod
    def _a_selectable_key(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                parse_ref(value, RECORD_TYPES)
            except RefError as e:
                raise ValueError(f"selected: {e}") from e
        return value

    def screen(self) -> PageContext | None:
        """The page context the bench sends with the question, as the app sends the screen it is asked from
        (`Message.context`: the page, and the object selected on it). None: no page, as from the home."""
        if self.page is None:
            return None
        if self.selected is None:
            return PageContext(page=self.page)
        ref = parse_ref(self.selected, RECORD_TYPES)
        selection = Selection.model_validate({"type": ref.type, "id": ref.id})
        return PageContext(page=self.page, selection=selection)


class Dropped(_Model):
    index: int
    angle: str
    layer: SetLayer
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


class ImportedFrom(_Model):
    """Where an imported set came from, as its file said (TC.25): traceability only, never read as a path."""

    set: str | None = None  # the file's set id (None: it held none, or not one in the set id form)
    provider: str | None = Field(default=None, max_length=40)  # who wrote it there (`golden`, `mistral`…)
    created_at: datetime | None = None  # when it was written there


class ThreadSource(_Model):
    """The thread a set was taken from (TC.31): its id, and its title in René's history when it had one."""

    thread_id: str = Field(pattern=THREAD_ID.pattern)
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
    imported_from: ImportedFrom | None = None  # an imported set (TC.25): its file's id, writer and date
    from_thread: ThreadSource | None = None  # a set from a conversation (TC.31): the thread it was taken from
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
        """How many of its questions change the state when asked (opt-in, `ASSISTANT_WRITES` on)."""
        return sum(q.writes for q in self.questions)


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
    imported: bool = False  # pasted or picked in the workbench (TC.25)
    imported_from: str | None = None  # the file's set id, when it held one
    thread: str | None = None  # a set from a conversation (TC.31): the thread it was taken from
    source: str | None = None  # a resolved set (TC.32): its source's key
    version: int | None = None  # and its version
    resolved_at: datetime | None = None
    superseded: bool = False  # a newer version of its source exists (the list says so, `lineages`)
    writes: int = 0  # questions asked only on an opt-in, `ASSISTANT_WRITES` on
    copy_of: str | None = None  # a copy (TC.32): the set it was duplicated from


def summary(qs: QuestionSet, superseded: bool = False) -> SetSummary:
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
        imported=qs.provider == IMPORTED_PROVIDER,
        imported_from=qs.imported_from.set if qs.imported_from else None,
        thread=qs.from_thread.thread_id if qs.from_thread else None,
        source=qs.source.key if qs.source else None,
        version=qs.source.version if qs.source else None,
        resolved_at=qs.source.resolved_at if qs.source else None,
        superseded=superseded,
        writes=qs.writes,
        copy_of=qs.copy_of,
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
    return QuestionSet.model_validate(safe_load(path.read_text(encoding="utf-8")))


def list_sets(directory: Path) -> list[QuestionSet]:
    """Every set file, newest first."""
    sets = [
        QuestionSet.model_validate(safe_load(p.read_text(encoding="utf-8")))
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


# ── Import (TC.25, ADR-083) ─────────────────────────────────────────────────────────────────────────


class SetImportError(ValueError):
    """A file the import refuses, said in short English (the console shows it as is)."""


class _NoAliasLoader(yaml.SafeLoader):
    """`yaml.safe_load`'s loader, refusing aliases: a set file never needs one, and a few nested aliases in a
    small file expand to millions of nodes once the model walks them."""

    def compose_node(self, parent: Any, index: Any) -> Any:
        if self.check_event(yaml.AliasEvent):
            raise SetImportError("YAML aliases (*name) are not accepted in a set file")
        return super().compose_node(parent, index)


def _yaml_error(e: yaml.YAMLError) -> str:
    mark = getattr(e, "problem_mark", None)
    where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark is not None else ""
    return f"not valid YAML: {getattr(e, 'problem', None) or e}{where}"


def _validation_errors(e: ValidationError, first: int = 5) -> str:
    """The first errors, one per line (`questions.3.layer: Input should be …`), then how many more."""
    lines = [f"{'.'.join(str(p) for p in err['loc']) or 'file'}: {err['msg']}" for err in e.errors()[:first]]
    if (more := e.error_count() - len(lines)) > 0:
        lines.append(f"… and {more} more")
    return "\n".join(lines)


def import_set(text: str, set_id: str, created_at: datetime) -> tuple[QuestionSet, list[str]]:
    """A set file's text as a new set, `set_id` written at `created_at`, and what the import changed, in short
    English. Raises `SetImportError` on a file that is not a valid set. The file is data: parsed by a safe
    loader, never executed, and nothing from it reaches a path (the caller writes the set under `set_id`)."""
    if len(text.encode("utf-8")) > IMPORT_BYTES:
        raise SetImportError(f"the file is over {IMPORT_BYTES // 1024} KB")
    try:
        raw = yaml.load(text, Loader=_NoAliasLoader)  # a SafeLoader subclass: no Python object is built
    except yaml.YAMLError as e:
        raise SetImportError(_yaml_error(e)) from e
    if not isinstance(raw, dict):
        raise SetImportError("not a set file: a set is a mapping (set, title, settings, …, questions)")
    if EMAIL.search(text):
        raise SetImportError("a set never holds an e-mail address: remove it from the file")

    notes: list[str] = []
    file_id, file_provider = raw.pop("set", None), raw.pop("provider", None)
    raw.pop("imported_from", None)  # a set imported before: its origin is now the file it was read from
    resolved = raw.pop("source", None)  # a resolved set is the lead's on its own state: here, a plain import
    origin = {
        "set": file_id if isinstance(file_id, str) and SET_ID.match(file_id) else None,
        "provider": file_provider if isinstance(file_provider, str) else None,
        "created_at": raw.pop("created_at", None),
    }
    if file_provider == GOLDEN_PROVIDER:
        notes.append("provider golden replaced by imported: golden sets are the lead's, never imported")
    if resolved is not None:
        notes.append("its source (a lead file resolved on another state) dropped: an import is editable")
    title = clean_title(raw["title"]) if isinstance(raw.get("title"), str) else None
    if title is not None and len(title) > TITLE_CHARS:
        raise SetImportError(f"title: a set's title holds at most {TITLE_CHARS} characters")
    if title is None:  # named by code, not by a generator
        raw["title_edited"] = True
    raw |= {
        "set": set_id,
        "title": title or IMPORTED_TITLE,
        "provider": IMPORTED_PROVIDER,
        "created_at": created_at,
        "imported_from": origin,
    }
    try:
        qs = QuestionSet.model_validate(raw)
    except ValidationError as e:
        raise SetImportError(_validation_errors(e)) from e

    if not qs.questions:
        raise SetImportError("questions: a set holds at least one question")
    if twice := sorted(i for i, n in Counter(q.id for q in qs.questions).items() if n > 1):
        raise SetImportError(f"questions: two questions share an id ({', '.join(twice)})")
    if noted := [q for q in qs.questions if q.thread_id is not None]:
        for q in noted:
            q.thread_id = None
        notes.append(f"{len(noted)} thread notes cleared: they name chat threads of the file's own state")
    if runs := [q.recorded for q in qs.questions if q.recorded is not None and q.recorded.run_id is not None]:
        for recorded in runs:
            recorded.run_id = None
        notes.append(
            f"{len(runs)} recorded answers kept, their run ids cleared: runs of the file's own database"
        )
    return qs, notes
