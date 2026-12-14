"""The batch's report (S3): what a `draft_stories` run did with each request it met, counted by code (rule 1).

- `item`: one request's line (drafted, skipped with its reason, or failed with its error).
- `build_report`: the lines in plan order and their counts: the `report` node's answer, the live view while
  the run goes on (`running`), and what is left when it crashes (`failed`).
- `run_stats` / `report_of_run`: the report as the run's `stats` keep it, and back. The run's id and start
  are the row's, so the stats do not repeat them; the counts sit at the top level, where the run's end event
  and the console read a run's numbers.
"""

from collections.abc import Iterable
from datetime import datetime
from typing import Any, Literal, get_args

from app.domain.keys import format_key
from app.screens.provenance import RunRow
from app.stories.batch.select import BatchCandidate
from app.stories.views import BatchItem, BatchItemOutcome, BatchReport, SkipReason

Status = Literal["running", "done", "failed", "stopped"]
STATUSES: tuple[str, ...] = get_args(Status)


def item(
    candidate: BatchCandidate,
    outcome: BatchItemOutcome,
    *,
    skip_reason: SkipReason | None = None,
    story_id: int | None = None,
    error: str | None = None,
) -> BatchItem:
    """A request's line. A request skipped for the backlog names its work item; one skipped for its story
    names the story, unless another is given (the draft it joined)."""
    if story_id is None and skip_reason == "has_story":
        story_id = candidate.story_id
    return BatchItem(
        request_id=candidate.request_id,
        key=format_key("request", candidate.request_id),
        title=candidate.title,
        position=candidate.position,
        outcome=outcome,
        skip_reason=skip_reason,
        backlog_ref=candidate.backlog_ref if skip_reason == "in_backlog" else None,
        story_id=story_id,
        error=error,
    )


LEGACY_REASONS = {"rejected": "set_aside"}  # a batch run kept before 0038 (ADR-127) skipped `rejected`


def lines(*parts: Iterable[dict[str, Any]]) -> list[BatchItem]:
    """The lines a graph state or a run's stats keep as JSON (the selection's skips, then each pass's line);
    a skip's reason of before 0038 read under its name of now."""
    return [
        BatchItem.model_validate({**line, "skip_reason": LEGACY_REASONS.get(reason, reason)})
        if (reason := line.get("skip_reason")) is not None
        else BatchItem.model_validate(line)
        for part in parts
        for line in part
    ]


def build_report(
    run_id: int,
    started_at: datetime,
    status: Status,
    requested: int,
    lens: str | None,
    items: Iterable[BatchItem],
    stopped_limit: dict[str, Any] | None = None,
) -> BatchReport:
    lines = sorted(items, key=lambda i: (i.position is None, i.position or 0, i.request_id))
    return BatchReport(
        run_id=run_id,
        status=status,
        started_at=started_at,
        requested=requested,
        lens=lens,
        drafted=sum(1 for i in lines if i.outcome == "drafted"),
        skipped=sum(1 for i in lines if i.outcome == "skipped"),
        failed=sum(1 for i in lines if i.outcome == "failed"),
        items=lines,
        stopped_limit=stopped_limit,
    )


def run_stats(report: BatchReport) -> dict[str, Any]:
    """The report as the run's stats keep it (without the row's id and start)."""
    return report.model_dump(mode="json", exclude={"run_id", "started_at"})


def report_of_run(run: RunRow) -> BatchReport:
    """A finished (or dead) batch run's report from its row. A run closed with an `error` (a crash, or its
    process gone, ADR-056) is `failed`, with the lines it had reached; one with no end yet is `running`."""
    stats = run.stats
    saved = stats.get("status")
    status: Status
    if stats.get("error"):
        status = "failed"
    elif run.finished_at is None:
        status = "running"
    else:
        status = saved if saved in STATUSES else "done"
    return build_report(
        run.id,
        run.started_at,
        status,
        int(stats.get("requested", 0)),
        stats.get("lens"),
        lines(stats.get("items", [])),
        stats.get("stopped_limit"),
    )
