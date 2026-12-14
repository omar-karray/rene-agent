"""The PO's changes to the analysis (ADR-063, ADR-065): the rules every operation shares, pure (no I/O, no
model).

Each operation (rename, merge, move, delete, place, and P7's create) is one module of `app/changes/ops/`,
with its own checks, diff and inverse; what they all share is here. Rev 2 (ADR-117) makes it the one action
set René and the PO share: the new operations (`domain.vocabulary.ChangeOperation`) read and write through
the types below, extended for them in layer 1's contract.

**Targets.** What a change names is written as its typed key (D1): `REQ-34` (a request), `TH-12` (a theme),
`BES-5` (a need, ADR-118: `need_key`), `FB-382` (a feedback, which only `exclude` / `include` change:
`feedback_ref`). Inside an entry's inverse and a proposal's facts a need stays `need:5` (`need_ref`), as
before its key existed, so what was logged then still reads; `parse_ref` reads both. Only requests and themes
are titled targets (`Target`); the latest analysis run is read under `run:latest` (`LATEST_RUN`), by the
operations that give a new row its provenance.

**Naming.** A request's or a theme's text is two: the one a run generated (`request.title`, `theme.label`) and
the PO's own (`po_title`, `po_label`, NULL until she sets one). Every screen, René and the story draft show
`shown(own, generated)`: hers when set (its SQL twin: `app/changes/shown.py`). No run writes the PO's text.

**State.** An operation reads the rows it changes as snapshots (`RequestState`, `ThemeState`, `NeedState`,
`FeedbackState`), gathered in a `World`, and returns a `ChangeDraft`: the writes, what the log keeps
(`before`, `after`), the requests whose centroid and evidence follow (`refresh`), and the inverse that undoes
it. A snapshot reads the row as it is now: a request counts its live stories only (a soft-deleted one is
listed apart, ADR-114), a theme lists its requests, a need says whether it waits « plus tard ».

**Writes.** A small closed vocabulary the store executes in order (`SetOwn`, `Keep`, `SetTheme`, `SetNeeds`,
`DeleteRequest`, `InsertRequest`, `SetPriority`), JSON both ways, so an inverse is a list of writes too. Rev 2
adds the writes its operations need (`REV2_WRITES`): a feedback out of the analysis and back, a theme put back
whole or deleted, a need's own facts (the PO's sentence, its kind, its quotes, their verdict; put back whole
or deleted), a feedback's reading frozen, a bug's facts, a request's kind, and soft-deleted stories linked
back to a request whose delete is undone. The store executes every one (`changes.store`).
`Keep` marks a row the PO shaped: « Reset analysis » keeps it (ADR-065). The mark is sticky: an undo restores
the row, never the mark, since another of the PO's changes may rest on it; a reset that forgets the PO's
decisions clears it. `FreezeReading` is the same for a feedback whose needs the PO corrected (ADR-118): the
next reading keeps her version.

**Inverse.** `{"operation", "expect": [...], "writes": [...], "refresh": [...]}`: what the targets must still
hold (`Expect`, against a row's `undo_facts`: its `facts` and what an undo also checks, a need's words, a
request's kind and bug facts, a theme's requests), and the writes that put them back. `undo_refusal` says
why it cannot apply now (`UndoRefusal`); an undo is an entry of its own and is not undone in turn. A rename
logged before P6a keeps its older shape (`set` / `expect` by key), read by `Inverse.of`.

**Refusals.** A title is trimmed, non-empty, within the column, and new (`clean_title`). An operation that
cannot apply says why (`OperationRefused`): the same request, the same theme, a request's last need, a live
story or a PO priority on a request that would disappear (`removable`), a priority set on a bug (its lane is
severity) or set to what it already is; rev 2's theme with requests left, two needs of different feedback, a
quote not in the customer's words, a need released from no request, a change to what already holds, a need
merged into itself, a bug's own action on a feature. `typed_decision` reads a typed « oui » / « non » (D2).
"""

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, get_args

from pydantic import BaseModel, ConfigDict

from app.domain.keys import format_key, parse_key
from app.domain.vocabulary import (
    BUG_STATUSES,
    NEED_KINDS,
    RESOLUTIONS,
    SEVERITIES,
    BugStatus,
    NeedAside,
    NeedKind,
    NeedOrigin,
    Resolution,
    Severity,
)
from app.prioritization.overrides.model import Override

TargetType = Literal["request", "theme"]
TARGET_TYPES: tuple[TargetType, ...] = get_args(TargetType)
# The columns' lengths (`request.po_title` 300, `theme.po_label` 200): `tests/changes/test_rules.py` checks
# them against `app/db/models.py`.
MAX_CHARS: dict[TargetType, int] = {"request": 300, "theme": 200}
NEED_PREFIX = "need:"
LATEST_RUN = "run:latest"  # the latest analysis run: a new theme's or a PO need's provenance (`World.run`)
# The tables a row may be proposed in before it exists, its id reserved then (`create`'s request,
# `create_theme`'s theme, `add_need`'s and `split_need`'s need): the proposal, the log and « Annuler »
# name it.
Reserved = Literal["request", "theme", "need"]


class TargetKeyError(ValueError):
    """Not a target key (`REQ-34`, `TH-12`)."""


class TargetNotFound(LookupError):
    """A request, theme or need the change names does not exist (deleted by a reset, merged, never was)."""


@dataclass(frozen=True, order=True)
class Target:
    type: TargetType
    id: int

    @property
    def key(self) -> str:
        return format_key(self.type, self.id)

    @classmethod
    def parse(cls, key: str) -> "Target":
        """`REQ-34` / `TH-12` in the key grammar of `domain/keys` (any case, « req34 »); no other type."""
        parsed = parse_key(key)
        if parsed is None or parsed.type not in TARGET_TYPES:
            raise TargetKeyError(f"not a target key: {key[:40]!r} (REQ-34 or TH-12)")
        return cls("request" if parsed.type == "request" else "theme", parsed.id)


def request_key(request_id: int) -> str:
    return Target("request", request_id).key


def theme_key(theme_id: int) -> str:
    return Target("theme", theme_id).key


def need_ref(need_id: int) -> str:
    """How an inverse and a proposal's facts name a need: `need:5`, as before its key existed."""
    return f"{NEED_PREFIX}{need_id}"


def need_key(need_id: int) -> str:
    """How an entry's targets and a line name a need: its typed key, `BES-5` (ADR-118)."""
    return format_key("need", need_id)


def feedback_ref(feedback_id: int) -> str:
    """How an entry names a feedback (`exclude`, `include`): its typed key, `FB-382`."""
    return format_key("feedback", feedback_id)


def shown(own: str | None, generated: str) -> str:
    """The title or label every reader shows: the PO's own when she set one, else the generated one."""
    return generated if own is None else own


@dataclass(frozen=True)
class Naming:
    """A target's two texts: what a run generated, and the PO's own (None: not set)."""

    generated: str
    own: str | None = None

    @property
    def shown(self) -> str:
        return shown(self.own, self.generated)

    def as_json(self) -> dict[str, str | None]:
        return {"generated": self.generated, "own": self.own}

    @classmethod
    def of(cls, data: Mapping[str, Any]) -> "Naming":
        return cls(generated=str(data["generated"]), own=data.get("own"))


# ── Refusals ────────────────────────────────────────────────────────────────────────────────────────

TitleProblem = Literal["empty", "too_long", "unchanged"]
UndoRefusal = Literal["not_undoable", "already_undone", "target_gone", "changed_since"]
# Why an operation cannot apply: the same request on both sides, a request into the theme it is in, the last
# need of a request (merge or delete it instead), a story or a PO priority on a request that would disappear
# (merge, delete: the story and the PO's decision would lose their request; TV.1's S5 guard); a priority on a
# bug (`is_bug`: bugs are triaged by severity, never ranked) or equal to the current one (`same_priority`); a
# new request made of needs that are no longer open (`not_open`: placed or set aside since, P7's `create`).
# Rev 2, appended: a theme that still holds requests cannot be deleted, René proposes the merge (`not_empty`,
# LT); two needs merge only within one feedback (`other_feedback`, LN); a split or an added need keeps the
# customer's exact words (`not_verbatim`, LN); a need in no request cannot be released from one
# (`not_placed`, L4.6); a change to what already holds (`unchanged`: a feedback already out or in, a need
# already so worded, a bug already at that status or severity, a request already of that kind); a need merged
# into itself (`same_need`); a bug's own action on a feature request (`not_bug`, LB); a verdict that asks for
# no request on a need a request holds (`placed`, `judge_need`, ADR-127: the PO takes it out first).
Refusal = Literal[
    "same_request",
    "same_theme",
    "last_need",
    "has_story",
    "has_po_priority",
    "is_bug",
    "same_priority",
    "not_open",
    "not_empty",
    "other_feedback",
    "not_verbatim",
    "not_placed",
    "unchanged",
    "same_need",
    "not_bug",
    "placed",
]
REFUSALS: tuple[Refusal, ...] = get_args(Refusal)


class TitleRefused(ValueError):
    def __init__(self, problem: TitleProblem, detail: str) -> None:
        super().__init__(detail)
        self.problem = problem


class OperationRefused(ValueError):
    def __init__(self, reason: Refusal, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason


def clean_title(text: str, target: Target, now: Naming) -> str:
    """The new title as stored: trimmed, blanks collapsed. Refused when empty, longer than the column, or what
    is shown now."""
    title = " ".join(text.split())
    if not title:
        raise TitleRefused("empty", "the title is empty")
    limit = MAX_CHARS[target.type]
    if len(title) > limit:
        raise TitleRefused("too_long", f"the title has {len(title)} characters, {limit} at most")
    if title == now.shown:
        raise TitleRefused("unchanged", f"{target.key} is already titled {title!r}")
    return title


# ── State: the rows an operation reads ──────────────────────────────────────────────────────────────


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RequestRow(_Frozen):
    """A `request` row as the log keeps it, to put it back with the same id (its centroid and evidence are
    derived from its needs, so they are recomputed rather than kept)."""

    id: int
    title: str
    description: str
    theme_id: int | None
    kind: str
    plane_issue_id: str | None
    status: str
    backlog_match: dict[str, Any] | None
    first_run_id: int | None
    # The PO's: None for a request made by a proposal (P7's `create`), whose own title and keep mark are
    # written by `SetOwn` and `Keep` like any other change's.
    po_title: str | None = None
    po_kept_at: datetime | None = None
    # A bug's facts, the PO's (rev 2, 0029, ADR-119): kept with the row so an undone delete or merge puts them
    # back; None in an entry logged before they existed, which is what the row held then.
    bug_status: BugStatus | None = None
    po_severity: Severity | None = None
    po_severity_note: str | None = None


class RequestState(_Frozen):
    """A request now: its row, its needs, and what would lose it if it disappeared."""

    row: RequestRow
    need_ids: tuple[int, ...]  # sorted
    stories: int  # live stories drafted from it: a soft-deleted one does not hold it (ADR-114)
    po_priority: bool  # a PO override of its priority (`score.source = po`) that is not empty
    override: Override = Override()  # the PO's current override (its latest PO `score` row); empty: none
    # Its soft-deleted stories (rev 2, ADR-114), sorted: if the request goes, they lose it (`ON DELETE SET
    # NULL`), and the undo that puts it back links them again (`LinkStories`).
    deleted_stories: tuple[int, ...] = ()
    # Its needs of kind `bug`, sorted (rev 2, LB): what an undone « ce n'est pas un bug » gives back.
    bug_needs: tuple[int, ...] = ()

    @property
    def naming(self) -> Naming:
        return Naming(self.row.title, self.row.po_title)

    @property
    def key(self) -> str:
        return request_key(self.row.id)

    def facts(self) -> dict[str, Any]:
        """What a proposal saw and an undo expects: its own title, theme, needs, PO priority and stories (an
        undo that would delete the request is refused once a story rests on it, P7's `create`)."""
        return {
            "own": self.row.po_title,
            "theme": self.row.theme_id,
            "needs": list(self.need_ids),
            "priority": self.override.model_dump(mode="json"),
            "stories": self.stories,
        }

    def undo_facts(self) -> dict[str, Any]:
        """Its facts, and what a bug's undo also checks: its kind and the PO's bug facts (rev 2, ADR-119)."""
        row = self.row
        bug = {"status": row.bug_status, "severity": row.po_severity, "note": row.po_severity_note}
        return self.facts() | {"kind": row.kind, "bug": bug}


class ThemeRow(_Frozen):
    """A `theme` row as the log keeps it, to put it back with the same id (`merge_theme`, `delete_theme`); its
    centroid and members are derived from its requests' needs, so they are recomputed rather than kept."""

    id: int
    label: str
    summary: str
    user_problem: str
    user_problems: tuple[str, ...] | None
    first_run_id: int
    last_run_id: int
    po_label: str | None = None
    po_kept_at: datetime | None = None


class ThemeState(_Frozen):
    id: int
    label: str
    po_label: str | None
    po_kept_at: datetime | None
    # Its requests, sorted (rev 2, LT): an empty theme is the only one `delete_theme` takes; a theme's facts
    # leave them out, so a waiting rename of the theme stays current when a request moves in or out.
    request_ids: tuple[int, ...] = ()
    # The whole row (rev 2, LT), which the stores read: what `merge_theme` and `delete_theme` keep in the log
    # to put the theme back with its id. None only in a world built by hand that never removes a theme.
    row: ThemeRow | None = None

    @property
    def naming(self) -> Naming:
        return Naming(self.label, self.po_label)

    @property
    def key(self) -> str:
        return theme_key(self.id)

    def facts(self) -> dict[str, Any]:
        return {"own": self.po_label}

    def undo_facts(self) -> dict[str, Any]:
        """Its facts and its requests: an undo that deletes a theme is refused once a request joined it."""
        return self.facts() | {"requests": list(self.request_ids)}

    def whole(self) -> ThemeRow:
        """The row the log keeps; a world built by hand without it is a test's mistake."""
        if self.row is None:
            raise TargetNotFound(f"{self.key}: its row was not read")
        return self.row


class NeedRow(_Frozen):
    """A `feedback_need` row as the log keeps it, to put it back with the same id, so the same `BES-n`
    (`delete_need`, a merge or a split undone); its vector is recomputed in-process (rule 12)."""

    id: int
    feedback_id: int
    position: int
    kind: NeedKind
    statement: str
    quotes: tuple[str, ...]
    module: str | None
    read_run_id: int
    request_id: int | None = None
    resolution: str | None = None
    grounding: dict[str, Any] | None = None
    grounded_run_id: int | None = None
    excluded_at: datetime | None = None
    later_at: datetime | None = None
    po_statement: str | None = None
    origin: NeedOrigin = "reading"


class NeedState(_Frozen):
    id: int
    feedback_id: int
    request_id: int | None
    excluded: bool  # « Pas une demande », « Sans suite » in rev 2 (`excluded_at` set)
    statement: str  # René's words
    # Rev 2 (0028, ADR-113, ADR-118): « Plus tard » (`later_at` set), the PO's own sentence, the kind, where
    # it comes from.
    later: bool = False
    po_statement: str | None = None
    kind: NeedKind = "feature"
    origin: NeedOrigin = "reading"
    # The whole row (rev 2, LN), which the stores read: its quotes, position and provenance, what the need
    # operations check and the log keeps to put it back with its key. None only in a world built by hand.
    row: NeedRow | None = None

    @property
    def key(self) -> str:
        return need_key(self.id)

    def whole(self) -> NeedRow:
        """The row the log keeps; a world built by hand without it is a test's mistake."""
        if self.row is None:
            raise TargetNotFound(f"{self.key}: its row was not read")
        return self.row

    @property
    def shown(self) -> str:
        """The sentence every reader shows: the PO's when she set one, else René's."""
        return shown(self.po_statement, self.statement)

    def facts(self) -> dict[str, Any]:
        """Where it is and whether it is set aside. « Plus tard » is named only when set, so a proposal or an
        inverse written before it existed still finds the need as it saw it."""
        facts: dict[str, Any] = {"request": self.request_id, "excluded": self.excluded}
        return facts | {"later": True} if self.later else facts

    def undo_facts(self) -> dict[str, Any]:
        """Its facts, « plus tard » always named, and its words: what the need operations' undo checks."""
        words = {"own": self.po_statement, "kind": self.kind}
        quotes = {} if self.row is None else {"quotes": list(self.row.quotes)}
        return self.facts() | {"later": self.later} | words | quotes


class FeedbackState(_Frozen):
    """A feedback now, as `exclude` / `include` and the need operations read it (rev 2, ADR-113, ADR-118)."""

    id: int
    excluded: bool  # « hors analyse » (`feedback.excluded_at` set)
    frozen: bool  # its reading is the PO's (`reading_frozen_at`, ADR-065)
    flagged: (
        bool  # it addresses an AI (`suspicious_instruction`): nothing is written from its words (rule 11)
    )
    need_ids: tuple[int, ...]  # sorted
    # The customer's words (rev 2, LN): what a quote of a split or an added need must copy (`not_verbatim`).
    text: str = ""
    last_position: int = -1  # its needs' highest `position` (-1: none): a new need takes the next one

    @property
    def key(self) -> str:
        return feedback_ref(self.id)

    def facts(self) -> dict[str, Any]:
        return {"excluded": self.excluded, "needs": list(self.need_ids)}

    def undo_facts(self) -> dict[str, Any]:
        return self.facts()


State = RequestState | ThemeState | NeedState | FeedbackState


@dataclass(frozen=True)
class World:
    """The rows a change reads, by id; a row absent does not exist."""

    requests: Mapping[int, RequestState] = field(default_factory=dict)
    themes: Mapping[int, ThemeState] = field(default_factory=dict)
    needs: Mapping[int, NeedState] = field(default_factory=dict)
    feedback: Mapping[int, FeedbackState] = field(default_factory=dict)
    run: int | None = None  # the latest analysis run, when an operation reads `LATEST_RUN`

    def request(self, request_id: int) -> RequestState:
        if (found := self.requests.get(request_id)) is None:
            raise TargetNotFound(f"{request_key(request_id)} does not exist")
        return found

    def theme(self, theme_id: int) -> ThemeState:
        if (found := self.themes.get(theme_id)) is None:
            raise TargetNotFound(f"{theme_key(theme_id)} does not exist")
        return found

    def need(self, need_id: int) -> NeedState:
        if (found := self.needs.get(need_id)) is None:
            raise TargetNotFound(f"need {need_id} does not exist")
        return found

    def feedback_item(self, feedback_id: int) -> FeedbackState:
        if (found := self.feedback.get(feedback_id)) is None:
            raise TargetNotFound(f"{feedback_ref(feedback_id)} does not exist")
        return found

    def latest_run(self) -> int:
        """The run a new theme or a PO need names as its provenance; none yet: nothing was ever analysed."""
        if self.run is None:
            raise TargetNotFound("no analysis run yet")
        return self.run

    def state(self, ref: str) -> State | None:
        """A row by the name an entry gives it (`REQ-34`, `TH-12`, `need:5`, `FB-382`); None when it does not
        exist."""
        kind, ident = parse_ref(ref)
        if kind == "need":
            return self.needs.get(ident)
        if kind == "feedback":
            return self.feedback.get(ident)
        if kind == "run":
            return None
        return self.requests.get(ident) if kind == "request" else self.themes.get(ident)

    def shown(self, ref: str) -> str:
        """A request's title or a theme's label as shown now; the key when it does not exist."""
        found = self.state(ref)
        return found.naming.shown if isinstance(found, RequestState | ThemeState) else ref


RefKind = Literal["request", "theme", "need", "feedback", "run"]


def parse_ref(ref: str) -> tuple[RefKind, int]:
    """The row an entry names: `need:5` or `BES-5`, a feedback key (`FB-382`), a target key (`REQ-34`,
    `TH-12`), or the latest run (`run:latest`, id 0)."""
    if ref.startswith(NEED_PREFIX):
        return "need", int(ref.removeprefix(NEED_PREFIX))
    if ref == LATEST_RUN:
        return "run", 0
    parsed = parse_key(ref)
    if parsed is not None and parsed.type == "feedback":
        return "feedback", parsed.id
    if parsed is not None and parsed.type == "need":
        return "need", parsed.id
    target = Target.parse(ref)
    return target.type, target.id


# ── Writes: what the store executes, in order ───────────────────────────────────────────────────────


@dataclass(frozen=True)
class SetOwn:
    """The PO's own title or label (None: back to the generated one)."""

    target: Target
    own: str | None


@dataclass(frozen=True)
class Keep:
    """The PO shaped this row: a reset keeps it (`po_kept_at`, set once)."""

    target: Target


@dataclass(frozen=True)
class SetTheme:
    request_id: int
    theme_id: int | None


@dataclass(frozen=True)
class SetNeeds:
    """These needs into a request (None: open), excluded (« Pas une demande », « Sans suite ») or not, waiting
    « plus tard » or not (rev 2). Both facts are written each time, so a need placed in a request is no longer
    set aside (`feedback_need.aside_open`); `excluded` and `later` never both (`one_aside`)."""

    need_ids: tuple[int, ...]
    request_id: int | None
    excluded: bool = False
    later: bool = False


@dataclass(frozen=True)
class DeleteRequest:
    request_id: int


@dataclass(frozen=True)
class InsertRequest:
    """A request put back with its id (an undone merge or delete); a theme gone since leaves it unthemed."""

    row: RequestRow


@dataclass(frozen=True)
class SetPriority:
    """The PO's override of a request's priority, as a new PO `score` row (an empty one clears it)."""

    request_id: int
    override: Override


# ── Rev 2's writes (ADR-117): one per fact its operations change, executed by the store in order ───


@dataclass(frozen=True)
class SetFeedbackOut:
    """A feedback out of the analysis (« hors analyse », `exclude`) or back in (`include`)."""

    feedback_id: int
    out: bool


@dataclass(frozen=True)
class InsertTheme:
    """A theme put back with its id (an undone `merge_theme` or `delete_theme`), or created at a reserved id
    (`create_theme`); its centroid and members follow its requests (`refresh`)."""

    row: ThemeRow


@dataclass(frozen=True)
class DeleteTheme:
    theme_id: int


@dataclass(frozen=True)
class InsertNeed:
    """A need put back with its id, so its `BES-n` (an undone delete, merge or split), or added at a reserved
    id (`add_need`, a split's new half); its vector is computed in-process (rule 12)."""

    row: NeedRow


@dataclass(frozen=True)
class DeleteNeed:
    need_id: int


@dataclass(frozen=True)
class FreezeReading:
    """The PO corrected this feedback's needs (ADR-118): its reading is hers, so the next reading and « Reset
    analysis » keep it (`feedback.reading_frozen_at`, set once, sticky as `Keep`)."""

    feedback_id: int


@dataclass(frozen=True)
class SetNeedStatement:
    """The PO's own sentence for a need (None: back to René's)."""

    need_id: int
    po_statement: str | None


@dataclass(frozen=True)
class SetNeedKind:
    """These needs' kind (`edit_need`; « ce n'est pas un bug » makes a request's needs follow it)."""

    need_ids: tuple[int, ...]
    kind: NeedKind


@dataclass(frozen=True)
class SetNeedResolution:
    """The PO's verdict on a need over grounding's (`judge_need`; None: not judged). Grounding's reason and
    cited sections stay where they are: the log says the verdict is the PO's."""

    need_id: int
    resolution: Resolution | None


@dataclass(frozen=True)
class SetNeedQuotes:
    """A need's quotes, each one verbatim in its feedback (checked by the operation): a split or a merge."""

    need_id: int
    quotes: tuple[str, ...]


@dataclass(frozen=True)
class SetRequestKind:
    """« Ce n'est pas un bug », or the reverse. A bug's facts are cleared first (`request.bug_facts`)."""

    request_id: int
    kind: NeedKind  # a request's kind is a need's: `feature` or `bug`


@dataclass(frozen=True)
class SetBugStatus:
    """The PO's decision on a bug before it is sent (None: back to « à trier »)."""

    request_id: int
    status: BugStatus | None


@dataclass(frozen=True)
class SetSeverity:
    """The PO's severity over code's, with her note (None: code's triage stands again)."""

    request_id: int
    severity: Severity | None
    note: str | None = None


@dataclass(frozen=True)
class LinkStories:
    """Soft-deleted stories linked back to their request, put back by an undo (ADR-114): its delete had set
    their `request_id` to NULL. A story linked to another request since is left alone."""

    story_ids: tuple[int, ...]
    request_id: int


Write = (
    SetOwn
    | Keep
    | SetTheme
    | SetNeeds
    | DeleteRequest
    | InsertRequest
    | SetPriority
    | SetFeedbackOut
    | InsertTheme
    | DeleteTheme
    | InsertNeed
    | DeleteNeed
    | SetNeedStatement
    | SetNeedKind
    | SetNeedQuotes
    | FreezeReading
    | SetRequestKind
    | SetBugStatus
    | SetSeverity
    | LinkStories
    | SetNeedResolution
)
# The writes rev 2 adds (see the docstring).
REV2_WRITES: tuple[type[Write], ...] = (
    SetFeedbackOut,
    InsertTheme,
    DeleteTheme,
    InsertNeed,
    DeleteNeed,
    SetNeedStatement,
    SetNeedKind,
    SetNeedQuotes,
    FreezeReading,
    SetRequestKind,
    SetBugStatus,
    SetSeverity,
    LinkStories,
    SetNeedResolution,
)


def write_json(write: Write) -> dict[str, Any]:
    match write:
        case SetOwn(target, own):
            return {"op": "own", "ref": target.key, "own": own}
        case Keep(target):
            return {"op": "keep", "ref": target.key}
        case SetTheme(request_id, theme_id):
            return {"op": "theme", "request": request_id, "theme": theme_id}
        case SetNeeds(need_ids, request_id, excluded, later):
            needs = {"op": "needs", "ids": list(need_ids), "request": request_id, "excluded": excluded}
            return needs | {"later": True} if later else needs  # as before rev 2 when not « plus tard »
        case DeleteRequest(request_id):
            return {"op": "delete_request", "request": request_id}
        case InsertRequest(row):
            return {"op": "insert_request", "row": row.model_dump(mode="json")}
        case SetPriority(request_id, override):
            return {"op": "priority", "request": request_id, "override": override.model_dump(mode="json")}
        case SetFeedbackOut(feedback_id, out):
            return {"op": "feedback_out", "feedback": feedback_id, "out": out}
        case InsertTheme(theme_row):
            return {"op": "insert_theme", "row": theme_row.model_dump(mode="json")}
        case DeleteTheme(theme_id):
            return {"op": "delete_theme", "theme": theme_id}
        case InsertNeed(need_row):
            return {"op": "insert_need", "row": need_row.model_dump(mode="json")}
        case DeleteNeed(need_id):
            return {"op": "delete_need", "need": need_id}
        case SetNeedStatement(need_id, po_statement):
            return {"op": "need_statement", "need": need_id, "statement": po_statement}
        case SetNeedKind(need_ids, kind):
            return {"op": "need_kind", "ids": list(need_ids), "kind": kind}
        case SetNeedQuotes(need_id, quotes):
            return {"op": "need_quotes", "need": need_id, "quotes": list(quotes)}
        case FreezeReading(feedback_id):
            return {"op": "freeze", "feedback": feedback_id}
        case SetRequestKind(request_id, kind):
            return {"op": "request_kind", "request": request_id, "kind": kind}
        case SetBugStatus(request_id, status):
            return {"op": "bug_status", "request": request_id, "status": status}
        case SetSeverity(request_id, severity, note):
            return {"op": "severity", "request": request_id, "severity": severity, "note": note}
        case LinkStories(story_ids, request_id):
            return {"op": "link_stories", "ids": list(story_ids), "request": request_id}
        case SetNeedResolution(need_id, resolution):
            return {"op": "need_resolution", "need": need_id, "resolution": resolution}


def write_of(data: Mapping[str, Any]) -> Write:
    op = data["op"]
    if op == "own":
        return SetOwn(Target.parse(data["ref"]), data["own"])
    if op == "keep":
        return Keep(Target.parse(data["ref"]))
    if op == "theme":
        return SetTheme(int(data["request"]), data["theme"])
    if op == "needs":
        ids = tuple(int(i) for i in data["ids"])
        return SetNeeds(ids, data["request"], bool(data["excluded"]), bool(data.get("later", False)))
    if op == "delete_request":
        return DeleteRequest(int(data["request"]))
    if op == "insert_request":
        return InsertRequest(RequestRow.model_validate(data["row"]))
    if op == "priority":
        return SetPriority(int(data["request"]), Override.model_validate(data["override"]))
    return _rev2_write_of(op, data)


def _rev2_write_of(op: str, data: Mapping[str, Any]) -> Write:
    if op == "feedback_out":
        return SetFeedbackOut(int(data["feedback"]), bool(data["out"]))
    if op == "insert_theme":
        return InsertTheme(ThemeRow.model_validate(data["row"]))
    if op == "delete_theme":
        return DeleteTheme(int(data["theme"]))
    if op == "insert_need":
        return InsertNeed(NeedRow.model_validate(data["row"]))
    if op == "delete_need":
        return DeleteNeed(int(data["need"]))
    if op == "need_statement":
        return SetNeedStatement(int(data["need"]), data["statement"])
    if op == "need_kind":
        return SetNeedKind(tuple(int(i) for i in data["ids"]), _one_of(data["kind"], NEED_KINDS))
    if op == "need_quotes":
        return SetNeedQuotes(int(data["need"]), tuple(str(q) for q in data["quotes"]))
    if op == "freeze":
        return FreezeReading(int(data["feedback"]))
    if op == "request_kind":
        return SetRequestKind(int(data["request"]), _one_of(data["kind"], NEED_KINDS))
    if op == "bug_status":
        return SetBugStatus(int(data["request"]), _maybe(data["status"], BUG_STATUSES))
    if op == "severity":
        return SetSeverity(int(data["request"]), _maybe(data["severity"], SEVERITIES), data["note"])
    if op == "link_stories":
        return LinkStories(tuple(int(i) for i in data["ids"]), int(data["request"]))
    if op == "need_resolution":
        return SetNeedResolution(int(data["need"]), _maybe(data["resolution"], RESOLUTIONS))
    raise ValueError(f"unknown write {op!r}")


def _one_of[T: str](value: object, values: tuple[T, ...]) -> T:
    """A stored value of a closed list; anything else is refused, never guessed."""
    for known in values:
        if known == value:
            return known
    raise ValueError(f"not one of {values}: {value!r}")


def _maybe[T: str](value: object, values: tuple[T, ...]) -> T | None:
    return None if value is None else _one_of(value, values)


# ── Inverse and undo ────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Expect:
    """What a row must hold for an undo to apply: present or absent, and some of its `facts()`."""

    ref: str
    exists: bool = True
    facts: Mapping[str, Any] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {"ref": self.ref, "exists": self.exists, "facts": dict(self.facts)}

    @classmethod
    def of(cls, data: Mapping[str, Any]) -> "Expect":
        return cls(str(data["ref"]), bool(data.get("exists", True)), dict(data.get("facts", {})))


@dataclass(frozen=True)
class Inverse:
    operation: str
    expect: tuple[Expect, ...]
    writes: tuple[Write, ...]
    refresh: tuple[int, ...] = ()

    def as_json(self) -> dict[str, Any]:
        return {
            "operation": self.operation,
            "expect": [e.as_json() for e in self.expect],
            "writes": [write_json(w) for w in self.writes],
            "refresh": list(self.refresh),
        }

    @classmethod
    def of(cls, data: Mapping[str, Any]) -> "Inverse":
        """An entry's inverse; a rename logged before P6a (`set` / `expect` by key) reads the same."""
        if "set" in data:
            return cls(
                str(data["operation"]),
                tuple(Expect(key, True, {"own": seen["own"]}) for key, seen in data["expect"].items()),
                tuple(SetOwn(Target.parse(key), value["own"]) for key, value in data["set"].items()),
            )
        return cls(
            str(data["operation"]),
            tuple(Expect.of(e) for e in data["expect"]),
            tuple(write_of(w) for w in data["writes"]),
            tuple(int(i) for i in data.get("refresh", ())),
        )

    @property
    def refs(self) -> list[str]:
        """The rows an undo reads (and locks) to check `expect`."""
        return [e.ref for e in self.expect]


def undo_refusal(inverse: Inverse | None, undone: bool, world: World) -> UndoRefusal | None:
    """Why an entry cannot be undone now, or None when it can."""
    if inverse is None:
        return "not_undoable"
    if undone:
        return "already_undone"
    for expect in inverse.expect:
        found = world.state(expect.ref)
        if found is None:
            if expect.exists:
                return "target_gone"
            continue
        if not expect.exists:
            return "changed_since"
        facts = found.undo_facts()
        if any(facts.get(name) != value for name, value in expect.facts.items()):
            return "changed_since"
    return None


# ── A proposal, a change ────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class ProposalDraft:
    """A `change_proposal` row's content, computed by code."""

    targets: list[str]
    payload: dict[str, Any]
    expected: dict[str, Any]
    diff: dict[str, Any]


@dataclass(frozen=True)
class ChangeDraft:
    """A `change_log` entry's content, computed by code: what was there, what is now, how to go back, and the
    writes that make it so."""

    targets: list[str]
    before: dict[str, Any]
    after: dict[str, Any]
    inverse: dict[str, Any] | None
    writes: tuple[Write, ...]
    refresh: tuple[int, ...] = ()  # requests whose centroid and evidence follow their needs (G2)


def kept(state: RequestState | ThemeState) -> bool:
    return (state.row.po_kept_at if isinstance(state, RequestState) else state.po_kept_at) is not None


# ── A request that disappears (merge, delete) ───────────────────────────────────────────────────


def removable(request: RequestState, operation: str) -> None:
    """A request about to disappear holds no live story and no PO priority; else `OperationRefused`, with why.

    A soft-deleted story does not hold it (ADR-114): `RequestState.stories` counts live stories only, and the
    deleted ones (`deleted_stories`) lose the request with it, until an undo links them back."""
    if request.stories:
        raise OperationRefused("has_story", f"{request.key} has {request.stories} story: {operation} refused")
    if request.po_priority:
        raise OperationRefused("has_po_priority", f"{request.key} has the PO's priority: {operation} refused")


def snapshot(request: RequestState) -> dict[str, Any]:
    """What the log keeps of a request that disappears: its row, its needs, its title as shown."""
    return {
        "row": request.row.model_dump(mode="json"),
        "needs": list(request.need_ids),
        "title": request.naming.shown,
    }


# ── What a history line and a card show ─────────────────────────────────────────────────────────────


class Named(_Frozen):
    """A request or a theme as a line names it: its key and its title (as shown then)."""

    key: str
    title: str


class NeedNamed(_Frozen):
    id: int
    feedback_key: str  # FB-382: where the need was read
    statement: str  # René's words
    # Rev 2 layer 4a: a feature or a bug (« C'est fait : le bug « … » rejoint REQ-m »); None in an entry
    # logged before it was kept.
    kind: NeedKind | None = None


class ChangeDetail(_Frozen):
    """One change, as a history line or a card shows it; the UI words it per operation (FR / EN).

    `before` / `after`: one line each (a rename: the titles; a reprioritize: the override in short; the
    others: the keys involved)."""

    before: str
    after: str
    subject: Named | None = None  # merge: the request absorbed; move, delete: the request
    source: Named | None = None  # move: the theme it left; place: the request the need left
    destination: Named | None = None  # merge: the request kept; move: the theme; place: the request
    need: NeedNamed | None = None  # place: the need
    needs: int | None = None  # merge: the needs moved; delete: the needs set aside
    override_before: Override | None = None  # reprioritize: the request's override before (empty: none)
    override_after: Override | None = None  # reprioritize: the override it set
    # Rev 2 (ADR-117). `before` / `after` carry the value that changed: a need's sentence (`edit_need`), a
    # bug's status or severity, a request's kind.
    feedback: str | None = None  # exclude, include: the feedback (FB-382); the need ops: the need's feedback
    choice: NeedAside | None = None  # release, delete: « plus tard » or « sans suite », the PO's choice
    requests: int | None = None  # create_theme: the requests it holds; merge_theme: the requests moved
    note: str | None = None  # bug_status, bug_severity: the PO's reason or note
    other: NeedNamed | None = None  # split_need: the new need; merge_needs: the need absorbed
    # Rev 2 layer 4b (LT.2, LT.4: the « C'est fait » lines of the conversation map §4.1 C)
    total: int | None = None  # merge: the needs the kept request holds now; merge_theme: its requests
    members: tuple[str, ...] | None = None  # create_theme: the requests it holds, by key (« REQ-34 »)


def named(key: str, data: Mapping[str, Any] | None) -> Named | None:
    """A `Named` from what an entry kept of a row (`{"title": …}`); None when it kept nothing."""
    return None if data is None else Named(key=key, title=str(data["title"]))


def named_now(state: RequestState | ThemeState) -> dict[str, Any]:
    return {"title": state.naming.shown}


def sorted_ids(ids: Sequence[int]) -> tuple[int, ...]:
    return tuple(sorted(set(ids)))


# ── A typed answer to a proposal (D2) ───────────────────────────────────────────────────────────────

TypedDecision = Literal["apply", "reject"]
# The whole message, folded (lower case, no accents, punctuation and blanks collapsed), must be one of these:
# « Oui ! », « ok », « vas-y » apply; « non », « ignore » reject. Anything longer is a question for René.
_TYPED: dict[str, TypedDecision] = {
    **dict.fromkeys(
        (
            "oui",
            "ok",
            "okay",
            "d accord",
            "vas y",
            "go",
            "yes",
            "applique",
            "appliquer",
            "oui applique",
            "oui vas y",
            "oui ok",
            "c est bon",
            "valide",
        ),
        "apply",
    ),
    **dict.fromkeys(("non", "no", "ignore", "ignorer", "non merci", "laisse tomber"), "reject"),
}


def typed_words(message: str) -> str:
    """A whole typed message as a closed list of phrasings is matched against: lower case, no accents, its
    words joined by one space, punctuation dropped (« Oui ! » → « oui », « Vas-y » → « vas y »)."""
    folded = "".join(
        c for c in unicodedata.normalize("NFKD", message) if not unicodedata.combining(c)
    ).lower()
    return " ".join(re.findall(r"[a-z]+", folded))


def typed_decision(message: str) -> TypedDecision | None:
    """« oui » → apply, « non » → reject, when the whole message is one of a few phrasings; else None."""
    return _TYPED.get(typed_words(message))
