"""The port: the one seam between the bench core and the system it tests (ADR-120).

The core (sessions, answers, grades, the runner, results) is generic; everything specific to the system under
test comes through `BenchTarget`. René's adapter (`app/bench/targets/rene/`) is the one this app plugs in
(`app/bench/targets/plug.py`); the core's tests plug a scripted fake. `tests/bench/test_boundary.py` fails if
the core imports René's modules, so another project copies the core and writes its own target.

What a target says, and why each piece is its own:

- **`writes`, `writes_switch`**: whether the target may write now (a question that writes is asked only
  then, on the opt-in), and how its writes are turned on, in its own words: the core's refusals name it.
- **`models()`**: what a session may run on, each with why it cannot answer now (a key missing, a model not
  allowed). A session's model is fixed at creation, so the check runs before anything is written.
- **`ask()`**: one turn, started; the handle (`RunningTurn`) says where it runs (its thread, its run), waits
  for its end and stops it. The runner opens the answer's row when the turn starts, so the chat view shows it
  live and « Stop » reaches it.
- **`release()`**: a thread the bench is done with (no turn of it left queued): the target tidies what the
  thread wrote (René takes back its applied changes, ADR-100), so the next scenario reads the data the first
  one read.
- **`checker()`**: code's facts on an answer, read per set (René reads the golden rules and the flagged texts
  once, then checks each answer purely). Optional in effect: a checker that returns None for every answer
  leaves every answer to the PO's grade. Code's checks stay beside the grade, never merged into it.
- **`trace()`**: what the turn did on its way (René: tool calls, refused attempts, the intent read first), in
  the target's own shape, drawn by the target's renderer on the console.
- **`variant()`**: what the turn ran with beyond the model (René: its tool set's revision, ADR-084): shown as
  a fact beside each answer and model; None when the target has nothing to say.
- **`summarise()`**: the target's figures over a group of checked answers (René: the eval's gates, code's
  gates, tool use), beside the core's own counts in Results; None when it has none.
- **`recordings()`**: a real conversation of the target taken as a question set, its answers kept as a
  session; None: the target records nothing.
- **`lineages()`**: which sets are versions of one source (René: the lead's golden and resolved files), and
  which sources make the default pass Results reads and the trend follows (René: the golden areas).
- **`check_set()`**: a set file's data against the target's words (its layers, safety cases, skills,
  screens, its generator's settings, its thread ids), which the core's set format keeps as plain strings: an
  import and a thread note are refused with these problems beside the format's.
- **`subjects()`**: what the generator's frame writes questions about (`app.bench.sets.generate`): the
  target's settings, state, subjects, the calls that word them and the questions they become; None: the
  target has no generator (sets are imported or written by hand).

A question reaches the target as the set wrote it (`SetQuestion`, the set file's format) with the text to send
(the PO's edit, else the set's).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from app.bench.model import AnswerView, KeptAnswer
from app.bench.sets.generate import SubjectSource
from app.bench.sets.model import QuestionSet, SetQuestion
from app.db.models import BenchErrorKind, BenchStatus

Verdict = Literal["pass", "partial", "fail"]


class ModelOption(BaseModel):
    """A model a session may run on: its provider, its id, whether it is the provider's default, and why it
    cannot answer now (None: it can)."""

    provider: str
    model: str
    default: bool = False
    refused: str | None = None


@dataclass(frozen=True)
class AskInput:
    """One question to ask: as the set wrote it, the text to send, the session's model, and the thread to
    continue (None: a fresh one)."""

    question: SetQuestion
    text: str
    provider: str
    model: str
    thread_id: str | None = None


@dataclass(frozen=True)
class Started:
    """A turn that started: its thread, its place there, its run, and the model the run says it runs on."""

    thread_id: str
    turn: int
    run_id: int | None
    provider: str
    model: str


class TurnResult(BaseModel):
    """How a turn ended, as its row keeps it: the answer, the typed keys it cited, the tool calls as seen
    them (`name`, `args`, `summary`, `ms`, `error`, `auto`), time and tokens; or why it has none (`error`,
    `error_kind`, ADR-096). `provider`/`model`: as the run recorded them (None: keep the row's)."""

    status: BenchStatus
    provider: str | None = None
    model: str | None = None
    answer: str | None = None
    refs: list[str] = Field(default_factory=list)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None
    error_kind: BenchErrorKind | None = None

    @classmethod
    def failed(cls, error: str, kind: BenchErrorKind) -> "TurnResult":
        return cls(status=BenchStatus.FAILED, error=error[:500], error_kind=kind)


class RunningTurn(Protocol):
    """A turn the target runs now."""

    @property
    def started(self) -> Started: ...

    async def result(self) -> TurnResult:
        """Waits for the turn's end."""
        ...

    def stop(self) -> None:
        """Asks the target to stop the turn; `result` then says `stopped`."""
        ...


class TurnRefused(Exception):
    """The turn could not start; the row says why and whose doing it is (ADR-096): the target's own refusal of
    the model is its failure (`rene`, a fail); a turn the bench could not start is `interrupted`."""

    def __init__(self, why: str, kind: BenchErrorKind = BenchErrorKind.INTERRUPTED) -> None:
        super().__init__(why)
        self.kind = kind


class CheckView(BaseModel):
    """One of code's checks on an answer: `ok` None when it could not be checked (`detail` says why)."""

    name: str
    ok: bool | None
    short: str  # a few characters for the grids: « 1/2 », « get_items », « fallback »
    detail: str  # short English, the console's language (ADR-025)


class CodeCheck(BaseModel):
    """Code's facts on one answer. `verdict` None: code checked nothing it can weigh (the PO's grade judges).
    `facts`: the target's own figures on it, for its `summarise` and its renderer (René: figures and cites
    found, the checks its answer check refused)."""

    verdict: Verdict | None
    checks: list[CheckView] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)  # the failed checks, then the unchecked: why not ✓
    facts: dict[str, Any] = Field(default_factory=dict)


class Checker(Protocol):
    def check(self, q: SetQuestion, answer: AnswerView) -> CodeCheck | None:
        """Code's facts on a finished answer (`done`); None: code expects nothing of this question."""
        ...


@dataclass(frozen=True)
class Checked:
    """One scored answer as `summarise` reads it: its row and question, code's verdict and checks as the core
    scored it (a turn with no answer included: ✗ for the target's failure, None while running or not
    answered), and whether the model had its turn (ADR-096)."""

    answer: AnswerView
    question: SetQuestion
    layer: str
    verdict: Verdict | None
    checks: Sequence[CheckView]
    facts: Mapping[str, Any]
    answered: bool


class RecordingRefused(Exception):
    """A thread the target cannot take, with the HTTP status that says why."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


class Recordings(Protocol):
    async def thread_set(
        self, thread_id: str, directory: Path, now: datetime
    ) -> tuple[QuestionSet, list[str]]:
        """The thread read as a set, its id new in `directory`, with what was changed on the way; raises
        `RecordingRefused`. Not written: the core writes it once the PO names it and picks its folder (and a
        preview writes nothing)."""
        ...

    def kept(self, qs: QuestionSet, session_id: int) -> list[KeptAnswer]:
        """The set's recorded answers as the rows of its recorded session."""
        ...


@dataclass(frozen=True)
class Lineages:
    """Every source's versions (oldest first) and the sources that make the default pass, in order."""

    versions: Mapping[str, list[QuestionSet]] = field(default_factory=dict)
    pass_keys: tuple[str, ...] = ()
    pass_name: str = "pass"  # how Results names it: « golden v3 · latest session of each area »

    def source_of(self, set_id: str) -> str | None:
        return next((k for k, sets in self.versions.items() if any(s.set == set_id for s in sets)), None)

    def superseded(self) -> set[str]:
        """Every set a newer version of its source replaces."""
        return {s.set for sets in self.versions.values() for s in sets[:-1]}

    def latest(self, key: str) -> QuestionSet | None:
        found = self.versions.get(key)
        return found[-1] if found else None

    def version_of(self, qs: QuestionSet) -> int | None:
        """A set's version in its lineage: what its `source` says, else its place; None: in no lineage."""
        key = self.source_of(qs.set)
        if key is None:
            return None
        return qs.source.version if qs.source else [s.set for s in self.versions[key]].index(qs.set) + 1


class BenchTarget(Protocol):
    """The system under test, as the bench core sees it (see the module's docstring)."""

    @property
    def name(self) -> str: ...

    @property
    def writes(self) -> bool:
        """Whether the target may write now: a question that writes is asked only then, on the opt-in."""
        ...

    @property
    def writes_switch(self) -> str:
        """How the target's writes are turned on, in its words (René names his setting): refusals print it."""
        ...

    def models(self) -> list[ModelOption]: ...

    async def ask(self, q: AskInput) -> RunningTurn:
        """Starts one turn; raises `TurnRefused`."""
        ...

    async def release(self, thread_id: str) -> None: ...

    async def checker(self, qs: QuestionSet) -> Checker: ...

    async def trace(self, answer: AnswerView) -> dict[str, Any] | None: ...

    def variant(self, answer: AnswerView) -> str | None: ...

    def summarise(self, answers: Sequence[Checked]) -> dict[str, Any] | None: ...

    def recordings(self) -> Recordings | None: ...

    def lineages(self, sets: Sequence[QuestionSet]) -> Lineages: ...

    def check_set(self, data: Mapping[str, Any]) -> list[str]:
        """A set file's data against the target's words, one line per problem (`questions.3.layer: …`)."""
        ...

    def subjects(self) -> SubjectSource[Any, Any, Any] | None: ...
