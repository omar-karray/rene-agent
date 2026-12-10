"""The closed vocabularies every layer shares: defined once here, imported by the seed, scoring and the API.

`app/db/models.py` mirrors them as `StrEnum`s (SQLAlchemy and the migrations need real enums);
`tests/db/test_vocabulary.py` fails if the two ever drift apart.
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
# request René wrote in the guided analysis, ADR-065).
ChangeOperation = Literal["rename", "merge", "move", "delete", "place", "reanalyse", "reprioritize", "create"]
# A proposal waits for the PO, then is applied, rejected, or stale (its target changed since it was proposed).
ProposalStatus = Literal["waiting", "applied", "rejected", "stale"]
# Who made a change, and through what: the PO (on a screen, or by accepting René's proposal in the chat), René
# (never alone: always a proposal the PO accepted), or the automated pipeline (a run).
ChangeActor = Literal["po", "rene", "pipeline"]
ChangeVia = Literal["chat", "screen", "run"]
BenchSlot = Literal["a", "b"]
BenchMode = Literal["alone", "conversation"]
BenchStatus = Literal["running", "done", "failed", "stopped"]
BenchVerdict = Literal["ok", "partial", "wrong"]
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
    "story.rejected",
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
]
ActivityActor = Literal["po", "rene", "pipeline", "system"]

SEGMENTS: tuple[Segment, ...] = get_args(Segment)
CHANNELS: tuple[Channel, ...] = get_args(Channel)
FEEDBACK_KINDS: tuple[FeedbackKind, ...] = get_args(FeedbackKind)
NEED_KINDS: tuple[NeedKind, ...] = get_args(NeedKind)
RESOLUTIONS: tuple[Resolution, ...] = get_args(Resolution)
CHANGE_OPERATIONS: tuple[ChangeOperation, ...] = get_args(ChangeOperation)
PROPOSAL_STATUSES: tuple[ProposalStatus, ...] = get_args(ProposalStatus)
CHANGE_ACTORS: tuple[ChangeActor, ...] = get_args(ChangeActor)
CHANGE_VIAS: tuple[ChangeVia, ...] = get_args(ChangeVia)
BENCH_SLOTS: tuple[BenchSlot, ...] = get_args(BenchSlot)
BENCH_MODES: tuple[BenchMode, ...] = get_args(BenchMode)
BENCH_STATUSES: tuple[BenchStatus, ...] = get_args(BenchStatus)
BENCH_VERDICTS: tuple[BenchVerdict, ...] = get_args(BenchVerdict)
ACTIVITY_TYPES: tuple[ActivityType, ...] = get_args(ActivityType)
ACTIVITY_ACTORS: tuple[ActivityActor, ...] = get_args(ActivityActor)
# The resolutions that make a need something to build or fix, so a request (`app/analysis/requests`): the
# others are answered by the documentation (exists, shipped) and never reach the backlog.
REQUESTABLE: frozenset[Resolution] = frozenset({"known_limit", "defect", "new"})
