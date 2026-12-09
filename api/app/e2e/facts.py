"""What the e2e run observed (G1), as plain data: collected from the database, Plane and the API by
`stack.py`, judged by `checks.py`. JSON between the stages (the host script keeps it in `evals/runs/`), so a
check can be fixed and rerun without running the model again."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class _Fact(BaseModel):
    model_config = ConfigDict(frozen=True)


class FeedbackFact(_Fact):
    id: int  # database id: changes with every wipe, never compared with the labels
    dataset_id: str | None  # FB-0001: what the labels know it by (`labels.dataset_id`)
    channel: str
    account_id: str | None
    segment: str | None
    internal_author: bool
    kind: str | None
    suspicious: bool
    processed: bool
    under: str | None = None  # a comment: the backlog id (`BL-02`) of the work item it sits under (TR.2)
    # v2: the kinds of its open needs, in the feedback vocabulary (`needs.open_kinds`); [] before v2
    need_kinds: list[str] = []


class ThemeFact(_Fact):
    id: int
    label: str
    members: list[int]  # feedback database ids
    spike: bool


class RequestFact(_Fact):
    id: int
    title: str
    kind: str
    theme_id: int | None
    evidence: list[int]  # feedback database ids
    checked: bool  # the backlog was read for it (`backlog_match` stored)
    matched: str | None  # the dataset id of the backlog item it matched (`BL-07`), None: a new need
    shortlist: list[str] = []  # the backlog items the judge was shown (dataset ids), best first
    hinted: list[str] = []  # those shown with a parent hint: some of its comments sit under them (TR.2)
    # v2: each evidence feedback's kind in this request (`needs.evidence_kind`); a feedback left out reads
    # its own kind (facts kept before v2)
    kinds: dict[int, str] = {}


class DraftFact(_Fact):
    """A request as the judge decided it, before `fold_by_backlog` merged a matched residual into the request
    holding its work item (the analysis run's `drafts`): what the judge's own precision is scored on."""

    key: str
    evidence: list[int]  # feedback database ids
    matched: str | None
    shortlist: list[str] = []
    hinted: list[str] = []


class TriageFact(_Fact):
    request_id: int
    severity: str
    blocking: bool


class RankedFact(_Fact):
    request_id: int
    rank: int
    title: str
    rice: float
    impact: str
    items: int  # evidence the score read (`confidence.items`)
    effort: float
    moscow: str
    flags: list[str]
    suspicious_excluded: list[int]


class RunFact(_Fact):
    id: int
    graph: str
    error: str | None  # the run stopped or a source failed (`stopped`, `error`, `backlog_error`)
    failures: dict[str, int]  # counted failures: step errors and `*_failed` counters, when not zero
    llm_calls: int


class StoryFact(_Fact):
    story_id: int
    request_id: int
    status: str
    evidence_ids: list[int]
    persona_id: str
    absent_before: bool  # `story-<id>` was not in Plane before the approval
    work_items_before: int  # in the backlog project
    work_items_after: int
    work_items_after_again: int  # after a second resume of the same story
    found_after: bool  # `story-<id>` is in Plane after the approval


class Snapshot(_Fact):
    """The few numbers compared between the golden state and the from-zero run."""

    themes: int
    requests: int
    top5: list[str]  # titles of the first five ranked requests
    triage: list[tuple[int, str]]  # (request id, severity)


class RunRecord(_Fact):
    """What the `run` stage did and saw, beyond what the database keeps."""

    started_at: datetime
    run_ids: list[int]  # every run row the stage started, in order
    second_ingest_new: int
    second_analyze_calls: int
    bug_draft_status: int | None  # HTTP status of drafting a story for a bug request (422 expected)
    story: StoryFact | None


class Facts(_Fact):
    feedback: list[FeedbackFact]
    themes: list[ThemeFact]
    requests: list[RequestFact]
    drafts: list[DraftFact] = []  # empty in a run checked before TR.2
    triage: list[TriageFact]
    ranked: list[RankedFact]
    not_ranked: list[int]  # requests set aside (bugs) or unscored
    capacity: float
    moscow_shares: dict[str, float]  # cumulative: must, should, could (strategy.yaml)
    personas: list[str]
    runs: list[RunFact]
    record: RunRecord
    golden: Snapshot | None
    live: Snapshot
