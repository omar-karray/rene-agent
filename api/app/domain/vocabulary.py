"""The closed vocabularies every layer shares: defined once here, imported by the seed, scoring and the API.

`app/db/models.py` mirrors the stored ones as `StrEnum`s (SQLAlchemy and the migrations need real enums);
`tests/db/test_vocabulary.py` fails if the two ever drift apart. The derived ones (a need's or a feedback's
status, a bug's life in Plane) have no column: code computes them from the facts each time.

A list is extended by appending, never by renaming a value: the change log, the activity feed and LangGraph's
checkpoints keep the old names (rev 2 plan §5, checkpoint safety).
"""

from typing import Literal, get_args

Segment = Literal["smb", "mid", "enterprise"]
Channel = Literal["email", "intake", "comment", "inapp"]
FeedbackKind = Literal["bug", "feature_request", "ux", "question", "praise", "churn_risk"]
# What one need read in a feedback is (analysis v2, ADR-057): a capability to build, or a defect to fix. An
# irritation with something that works (`ux` at feedback level) is something to build better: a `feature`.
NeedKind = Literal["feature", "bug"]
# What grounding found for one need against the product's own documentation (analysis v2, ADR-059): the wiki
# says the capability exists (a how-to question, not a need), or documents it as a known limit (a gap to
# build),
# or as shipped in a release note (already done); or nothing documented: a defect (bug) or a new capability.
# NULL on a need means not grounded yet.
Resolution = Literal["exists", "known_limit", "shipped", "defect", "new"]
# A change to the analysis René proposes and the PO decides (René v2 P3, ADR-063, `docs/ASSISTANT_V2_PLAN.md`
# §5.4). P3 applies `rename` only; the other operations come with their phase (P6; P7's `create`: a new
# request René wrote in the guided analysis, ADR-065). Rev 2 (ADR-117, `docs/BETA_REV2_PLAN.md` §3c) adds the
# rest of the one action set René and the PO share, appended, never renamed (the log keeps the old names):
# - `exclude` / `include`: a whole feedback out of the analysis (« hors analyse ») and back (L4, ADR-113);
# - `release`: a need out of its request, « plus tard » or « sans suite » as the PO chooses (L4.6, ADR-113);
# - `create_theme`, `merge_theme`, `delete_theme`: the themes' own actions (LT, ADR-117);
# - `edit_need`, `split_need`, `merge_needs`, `add_need`, `delete_need`: the PO corrects René's reading (LN,
#   ADR-118);
# - `bug_status`, `bug_severity`, `reclassify`: a bug's status, the PO's severity, « ce n'est pas un bug »
#   (LB, ADR-119);
# - `judge_need`: the PO's verdict on a need over grounding's (the two-step analysis, ADR-127; 0039).
# Every name fits the column's 12 characters (`change_log.operation`, `change_proposal.operation`).
ChangeOperation = Literal[
    "rename",
    "merge",
    "move",
    "delete",
    "place",
    "reanalyse",
    "reprioritize",
    "create",
    "exclude",
    "include",
    "release",
    "create_theme",
    "merge_theme",
    "delete_theme",
    "edit_need",
    "split_need",
    "merge_needs",
    "add_need",
    "delete_need",
    "bug_status",
    "bug_severity",
    "reclassify",
    "judge_need",
]
# A proposal waits for the PO, then is applied, rejected, or stale (its target changed since it was proposed);
# or done (rev 2, layer 2, ADR-117 (5)): the PO made that very change on a page meanwhile, so the card closes
# « déjà fait par vous », never « périmée », and can no longer be applied; or replaced (rev 2, layer 4a,
# ADR-113): the PO disagreed with the guided analysis's card and René proposed his own for that need, which
# closed it « remplacée » (never applied, no longer decidable).
ProposalStatus = Literal["waiting", "applied", "rejected", "stale", "done", "replaced"]
# Who made a change, and through what: the PO (on a screen, or by accepting René's proposal in the chat), René
# (never alone: always a proposal the PO accepted), or the automated pipeline (a run).
ChangeActor = Literal["po", "rene", "pipeline"]
# Who wrote the words shown (a title, a label, a need's statement), derived from the change log
# (`changes/written_by.py`); None beside it: the analysis's own words.
WrittenBy = Literal["rene", "po"]
ChangeVia = Literal["chat", "screen", "run"]
BenchMode = Literal["alone", "conversation"]
BenchStatus = Literal["running", "done", "failed", "stopped"]
ActivityType = Literal[
    "feedback.ingested",
    "run.started",
    "run.finished",
    "run.failed",
    "run.interrupted",
    "ranking.updated",
    "change.applied",
    "change.undone",
    "story.drafted",
    "story.rejected",  # before 0038 (ADR-127): read on old rows, no longer written
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
    # Rev 2 (ADR-115, ADR-117): what René hears that the feed did not record yet. A proposal decided (applied,
    # ignored or stale, whoever decided it, so a waiting card closes « déjà fait par vous »); a story edited
    # through its graph, soft-deleted, or whose send to Plane failed (beside drafted, rejected, approved,
    # pushed).
    "proposal.decided",
    "story.edited",
    "story.deleted",
    "story.push_failed",
    # The provider platform (ADR-121): the console's provider and model writes, never a key's value. A graph's
    # model chosen in the console is `model.assigned` since; older choices stay `settings.changed`.
    "provider.added",
    "provider.key_set",
    "model.verified",
    "model.assigned",
    # Rev 2 layer 2 (L7.1): a deleted story put back (« Annuler » on its delete).
    "story.restored",
    "provider.deleted",  # a console provider deleted with its models and its key (the providers seal pass)
    "model.deleted",  # a model removed from the catalog (the providers seal pass)
    # ADR-127 (0038): a story set aside (« Laisser de côté », was `story.rejected`), and taken back.
    "story.set_aside",
    "story.taken_back",
]
ActivityActor = Literal["po", "rene", "pipeline", "system"]

# ── Rev 2 (`docs/BETA_REV2_PLAN.md`, ADR-113 to ADR-119) ────────────────────────────────────────────
# Stored ones are mirrored in `app/db/models.py` as VARCHAR + CHECK; derived ones are computed by code from
# the facts and never stored (a stored state goes stale the moment a need moves: ADR-113's « Alt »).

# Where a need comes from (LN, ADR-118): René's reading of the feedback, or the PO (`add_need`, or the second
# half of a `split_need`). Stored: `feedback_need.origin`.
NeedOrigin = Literal["reading", "po"]
# Where a need stands (L4, ADR-113), derived from its facts, never stored: `open` (in no request, nothing
# decided), `placed` (in a request: the PO validated it, or the pipeline placed it, which counts as decided),
# `later` (« Plus tard »: open, it comes back in the next « analyse », `later_at`), `excluded`
# (« Sans suite »: out for good unless the PO brings it back, `excluded_at`).
NeedStatus = Literal["open", "placed", "later", "excluded"]
# What the PO chooses for a need set aside, at the click, never the model (ADR-113 §8, ADR-117): when she
# takes it out of its request (`release`) or deletes the request it was in (`delete`'s choice).
NeedAside = Literal["later", "excluded"]
# Why René kept a need « plus tard » himself (the two-step analysis, ADR-127): no saved request is close
# and he wrote none for it (`no_request`), or its feedback is flagged (`flagged`: rule 11, no model writes
# from its words). A need the PO set aside has no why: their choice is the reason. Kept in the change log
# (`release`'s entry), never a column.
AsideWhy = Literal["no_request", "flagged"]
# Where a feedback stands in the analysis (L4.2, ADR-113), derived by one function from its needs' statuses
# and its own « hors analyse » fact, never stored: `new` (« nouveau »: never read, or no need decided yet),
# `partial` (« partiel »: a need « plus tard », the others decided), `analysed` (« analysé »: every need
# decided, « sans suite » included, or nothing to decide), `excluded` (« hors analyse »: the PO took the
# whole feedback out, `feedback.excluded_at`, distinct from `reading_frozen_at`).
FeedbackStatus = Literal["new", "partial", "analysed", "excluded"]
# The same state as the Flux inbox filters it (René's marks R0, R1, R2, R3, R4): `new` split in two, `unread`
# (never read) and `pending` (read, a need still to decide). Derived like the status
# (`states.analysis_state`), and its SQL twin (`facts.analysis_condition`) filters and counts it.
AnalysisState = Literal["unread", "pending", "partial", "analysed", "excluded"]
# Code's triage of a bug (ADR-042, `prioritization/rules/triage.py`) and, since rev 2, the PO's override
# beside it (LB, ADR-119). Stored: `request.po_severity`.
Severity = Literal["S1", "S2", "S3"]
# The PO's decision on a bug before it is sent (LB.1, ADR-119): « à trier » (nothing decided: a bug request
# whose `bug_status` is NULL reads as this), « à corriger » (it takes its place in the sprint's bug reserve),
# « ne sera pas corrigé » (her reason kept in the change log). Stored: `request.bug_status`.
BugStatus = Literal["to_triage", "to_fix", "wont_fix"]
# A bug's life once sent (LB.4, ADR-119), read from the Plane backlog mirror, never stored: `sent` (its work
# item exists), `fixed` (the item is done in Plane), `reopened` (a customer reported it again after the fix).
BugLife = Literal["sent", "fixed", "reopened"]
# What a `story` row holds (LB.8, ADR-119): a user story, or a bug sheet drafted on the story graph's pattern
# (same review, same send behind the PO's `interrupt()`). Stored: `story.kind`.
StoryKind = Literal["story", "bug"]
# A story's place in its graph (T6.4). `set_aside`: « Laisser de côté » (ADR-127, 0038; `rejected` before),
# kept and editable, taken back with « Reprendre ». A soft delete (L5, ADR-114) is not a status:
# `story.deleted_at`, set on a draft or a set-aside story only, so « Annuler » gives it back as it was.
StoryStatus = Literal["draft", "approved", "pushed", "set_aside"]
# The run work log (R7, ADR-126, `run_work`): the object a graph step works on, and where that work stands.
# `bug`: a bug sheet (a `story` row of kind `bug`); a bug request is a `request`.
WorkKind = Literal["feedback", "need", "request", "theme", "story", "bug"]
WorkPhase = Literal["start", "end", "fail"]

NEED_ORIGINS: tuple[NeedOrigin, ...] = get_args(NeedOrigin)
NEED_STATUSES: tuple[NeedStatus, ...] = get_args(NeedStatus)
NEED_ASIDES: tuple[NeedAside, ...] = get_args(NeedAside)
FEEDBACK_STATUSES: tuple[FeedbackStatus, ...] = get_args(FeedbackStatus)
ANALYSIS_STATES: tuple[AnalysisState, ...] = get_args(AnalysisState)
SEVERITIES: tuple[Severity, ...] = get_args(Severity)
BUG_STATUSES: tuple[BugStatus, ...] = get_args(BugStatus)
BUG_LIVES: tuple[BugLife, ...] = get_args(BugLife)
STORY_KINDS: tuple[StoryKind, ...] = get_args(StoryKind)
STORY_STATUSES: tuple[StoryStatus, ...] = get_args(StoryStatus)
WORK_KINDS: tuple[WorkKind, ...] = get_args(WorkKind)
WORK_PHASES: tuple[WorkPhase, ...] = get_args(WorkPhase)

SEGMENTS: tuple[Segment, ...] = get_args(Segment)
CHANNELS: tuple[Channel, ...] = get_args(Channel)
FEEDBACK_KINDS: tuple[FeedbackKind, ...] = get_args(FeedbackKind)
NEED_KINDS: tuple[NeedKind, ...] = get_args(NeedKind)
RESOLUTIONS: tuple[Resolution, ...] = get_args(Resolution)
CHANGE_OPERATIONS: tuple[ChangeOperation, ...] = get_args(ChangeOperation)
PROPOSAL_STATUSES: tuple[ProposalStatus, ...] = get_args(ProposalStatus)
CHANGE_ACTORS: tuple[ChangeActor, ...] = get_args(ChangeActor)
CHANGE_VIAS: tuple[ChangeVia, ...] = get_args(ChangeVia)
BENCH_MODES: tuple[BenchMode, ...] = get_args(BenchMode)
BENCH_STATUSES: tuple[BenchStatus, ...] = get_args(BenchStatus)
ACTIVITY_TYPES: tuple[ActivityType, ...] = get_args(ActivityType)
ACTIVITY_ACTORS: tuple[ActivityActor, ...] = get_args(ActivityActor)
# The resolutions that make a need something to build or fix, so a request (`app/analysis/requests`): the
# others are answered by the documentation (exists, shipped) and never reach the backlog.
REQUESTABLE: frozenset[Resolution] = frozenset({"known_limit", "defect", "new"})
# The resolutions the documentation answers: « déjà possible », « déjà livré » (the routes card, ADR-127).
Documented = Literal["exists", "shipped"]
DOCUMENTED: frozenset[Resolution] = frozenset(get_args(Documented))
