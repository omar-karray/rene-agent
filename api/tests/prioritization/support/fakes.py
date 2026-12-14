"""In-memory stand-ins for prioritize v2's stores (offline, hard rule 7): the SQL stores' semantics, for the
tests of every W1 and W2 phase. `tests/stories/test_packages_contract.py` checks they keep their Protocols'
signatures.

- `MemoryEvidenceStore`: the requests and bug reports a test sets.
- `MemoryJudgmentStore`: agent rows appended per run; `latest` is the latest row per request, whatever run
  wrote it (the SQL store's `DISTINCT ON`).
- `MemoryOverrideStore`: the PO's current overrides and René's waiting proposals, as a test sets them (they
  are written through the change log: `tests/changes/support/fakes.py`).
- `MemoryRunStore`: run ids from 1, their stats kept; `previous_positions` reads the plan positions a run kept
  in its stats, as the SQL store reads the `run` rows.
- `MemoryBugStates`: each bug's status and latest sheet, as a test sets them; the asked ids only.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.prioritization.context import BugState, positions_of
from app.prioritization.evidence.model import RequestSource
from app.prioritization.judging.store import Judgment, StoredJudgment
from app.prioritization.overrides.model import Override
from app.prioritization.rules.plan import Facts
from app.prioritization.rules.scoring import FeatureScore
from app.prioritization.rules.triage import NO_DECISIONS, BugDecisions, Report

NOW = datetime(2026, 12, 10, 18, 0, tzinfo=UTC)


@dataclass
class MemoryRunStore:
    stats: dict[int, dict[str, Any]] = field(default_factory=dict)
    models: dict[int, tuple[str, str]] = field(default_factory=dict)

    async def start_run(self, provider: str, model: str) -> int:
        run_id = len(self.models) + 1
        self.models[run_id] = (provider, model)
        return run_id

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.stats[run_id] = stats

    async def previous_positions(self) -> tuple[int, dict[int, int]] | None:
        kept = [(i, p) for i in sorted(self.stats) if (p := positions_of(self.stats[i])) is not None]
        return kept[-2] if len(kept) >= 2 else None


@dataclass
class MemoryEvidenceStore:
    requests: list[RequestSource] = field(default_factory=list)
    reports: dict[int, list[Report]] = field(default_factory=dict)

    async def sources(self) -> list[RequestSource]:
        return sorted(self.requests, key=lambda r: r.request_id)

    async def bug_reports(self) -> dict[int, list[Report]]:
        return {k: list(v) for k, v in self.reports.items()}


@dataclass
class MemoryJudgmentStore:
    rows: list[StoredJudgment] = field(default_factory=list)  # in write order
    clock: datetime = NOW

    async def save(
        self,
        run_id: int,
        judgments: Mapping[int, tuple[Judgment, str, Facts, FeatureScore]],
        provider: str,
        model: str,
    ) -> None:
        for request_id, (judgment, fingerprint, facts, _) in sorted(judgments.items()):
            self.rows.append(
                StoredJudgment(
                    request_id=request_id,
                    run_id=run_id,
                    judged_at=self.clock,
                    provider=provider,
                    model=model,
                    fingerprint=fingerprint,
                    judgment=judgment,
                    facts=facts,
                )
            )

    async def latest(self) -> dict[int, StoredJudgment]:
        latest: dict[int, StoredJudgment] = {}
        for row in self.rows:  # a later row of a request replaces an earlier one
            latest[row.request_id] = row
        return latest

    async def save_rationale(self, request_id: int, judgment: Judgment, facts: Facts) -> None:
        row = (await self.latest())[request_id]  # in place: an on-demand call is no run of its own
        self.rows[self.rows.index(row)] = row.model_copy(update={"judgment": judgment, "facts": facts})


@dataclass
class MemoryOverrideStore:
    states: dict[int, Override] = field(default_factory=dict)  # the latest PO row per request
    waiting_ids: dict[int, int] = field(default_factory=dict)  # request id → its waiting proposal

    async def current(self) -> dict[int, Override]:
        return {k: v for k, v in self.states.items() if not v.empty}

    async def waiting(self) -> dict[int, int]:
        return dict(self.waiting_ids)


@dataclass
class MemoryBugDecisions:
    """The plan's bug lane decisions a test sets (rev 2 layer 4b): the PO's severities, the bugs out."""

    given: BugDecisions = NO_DECISIONS

    async def decisions(self) -> BugDecisions:
        return self.given


@dataclass
class MemoryBugStates:
    """The plan's bugs view states a test sets (rev 2, Priorisation): by request id."""

    given: Mapping[int, BugState] = field(default_factory=dict)

    async def states(self, request_ids: Collection[int]) -> dict[int, BugState]:
        return {rid: state for rid, state in self.given.items() if rid in request_ids}
