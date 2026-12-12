"""A sent bug's life and the plan's bug lane (plan LB.1, LB.4 to LB.6, ADR-123), offline and pure where it
can be: the life from the mirror's item and the reports (fixed, reopened by a report after the fix), the
fixed bugs leaving the plan (Plane read only when a sheet was sent; Plane unreachable, nothing leaves), the
PO's severity ordering the lane, the accounts to tell once fixed, and the alarm on a newly S1 bug (LB.5)."""

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from app.backlog.snapshot import BacklogSnapshot, PlaneItem
from app.bugs.alarm import Alarm, SeverityNow, new_s1
from app.bugs.life import BugLives, fixed_requests, life_of, life_view
from app.bugs.store import SentSheet
from app.prioritization import ranking
from app.prioritization.rules.triage import NO_DECISIONS, BugDecisions, bug_lane, triage
from tests.bugs.support import MemoryFacts, MemorySheetStore, facts
from tests.prioritization.support.fakes import MemoryBugDecisions
from tests.prioritization.support.judging import WORLD, report
from tests.prioritization.support.ranking import setup

FIXED_AT = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
BEFORE, AFTER = datetime(2026, 12, 9, tzinfo=UTC), datetime(2026, 12, 11, tzinfo=UTC)


def item(item_id: str = "wi-1", *, done: bool = True, at: datetime | None = FIXED_AT) -> PlaneItem:
    return PlaneItem(
        id=item_id,
        sequence_id=31,
        ref="CAD-31",
        title="L'export PDF du Gantt produit une page blanche",
        state="Done" if done else "In Progress",
        group="completed" if done else "started",
        completed_at=at if done else None,
    )


# ── The life (LB.4) and the accounts to tell (LB.6) ───────────────────────────────────────────────


def test_open_fixed_and_reopened() -> None:
    assert life_of(None, facts()) is None  # not in the mirror: no guess
    assert life_of(item(done=False), facts()).stage == "sent"  # type: ignore[union-attr]
    assert life_of(item(), facts(reported_at=(BEFORE,))).stage == "fixed"  # type: ignore[union-attr]
    reopened = life_of(item(), facts(reported_at=(BEFORE, AFTER, AFTER)))
    assert reopened is not None and (reopened.stage, reopened.new_reports) == ("reopened", 2)


def test_the_accounts_are_told_once_fixed_never_while_open() -> None:
    told = facts(accounts=("ACC-03", "ACC-07"))
    assert life_view(life_of(item(done=False), told), told).accounts == []  # type: ignore[union-attr]
    fixed = life_view(life_of(item(), told), told)
    assert fixed is not None and (fixed.stage, fixed.accounts, fixed.fixed_at) == (
        "fixed",
        ["ACC-03", "ACC-07"],
        FIXED_AT,
    )


def test_only_a_fixed_and_not_reopened_bug_leaves_the_plan() -> None:
    sent = [
        SentSheet(request_id=34, sheet_id=101, plane_issue_id="wi-1"),
        SentSheet(request_id=35, sheet_id=102, plane_issue_id="wi-2"),
        SentSheet(request_id=36, sheet_id=103, plane_issue_id="wi-3"),
        SentSheet(request_id=37, sheet_id=104, plane_issue_id="wi-gone"),
    ]
    items = {"wi-1": item("wi-1"), "wi-2": item("wi-2", done=False), "wi-3": item("wi-3")}
    known = {34: facts(34), 35: facts(35), 36: facts(36, reported_at=(AFTER,)), 37: facts(37)}
    assert fixed_requests(sent, items, known) == {34}


class Mirror:
    def __init__(self, snapshot: BacklogSnapshot | None) -> None:
        self.snapshot = snapshot
        self.reads = 0

    async def __call__(self, wait: float) -> BacklogSnapshot | None:
        self.reads += 1
        return self.snapshot


@pytest.mark.anyio
async def test_plane_is_read_only_when_a_sheet_was_sent_and_down_means_nothing_leaves() -> None:
    store, known = MemorySheetStore(), MemoryFacts(facts())
    mirror = Mirror(BacklogSnapshot(project="CAD", items=(item(),)))
    assert await BugLives(store, known, mirror).fixed() == frozenset() and mirror.reads == 0

    sheet_id = await store.create_sheet(34, "bug-t", {}, drafted_run_id=1)
    await store.update_sheet(sheet_id, status="pushed", plane_issue_id="wi-1")
    assert await BugLives(store, known, mirror).fixed() == {34} and mirror.reads == 1
    assert await BugLives(store, known, Mirror(None)).fixed() == frozenset()


# ── The plan's bug lane (LB.1, LB.4) ──────────────────────────────────────────────────────────────


NOW = datetime(2026, 12, 12, tzinfo=UTC)
RULES = WORLD.strategy.triage


def test_triage_keeps_the_reporting_accounts_sorted() -> None:
    told = triage([report(3, "ACC-07"), report(1, "ACC-03"), report(2, "ACC-07")], RULES, NOW)
    assert told.account_ids == ("ACC-03", "ACC-07") and told.account_count == 2


def test_the_lane_takes_the_pos_severity_and_drops_the_bugs_out() -> None:
    s3 = triage([report(1, "ACC-03", urgency=1)], RULES, NOW)
    lane = {34: s3, 35: s3, 36: s3}
    assert bug_lane(lane, NO_DECISIONS) == lane
    decided = bug_lane(lane, BugDecisions(overrides={35: "S1"}, out={36}))
    assert {rid: t.severity for rid, t in decided.items()} == {34: s3.severity, 35: "S1"}


@pytest.mark.anyio
async def test_the_plan_reads_the_lane_decisions() -> None:
    plain = await ranking.plan_view(setup())
    assert [(b.request_id, b.severity) for b in plain.bugs] == [(5, "S1")]
    lowered = replace(setup(), bugs=MemoryBugDecisions(BugDecisions(overrides={5: "S3"}, out=())))
    assert [(b.request_id, b.severity) for b in (await ranking.plan_view(lowered)).bugs] == [(5, "S3")]
    fixed = replace(setup(), bugs=MemoryBugDecisions(BugDecisions(overrides={}, out={5})))
    assert (await ranking.plan_view(fixed)).bugs == []


# ── The alarm (LB.5) ──────────────────────────────────────────────────────────────────────────────


def test_a_bug_newly_s1_raises_one_alarm_naming_the_report_that_tipped_it() -> None:
    after = {
        34: SeverityNow("S1", (21, 29, 25)),  # S2 → S1
        35: SeverityNow("S1", (40,)),  # S1 already
        36: SeverityNow("S1", (51,)),  # a new bug request, S1 at once
        37: SeverityNow("S2", (60,)),
        38: SeverityNow("S1", ()),  # nothing counted: no feedback to name
    }
    assert new_s1({34: "S2", 35: "S1", 37: "S3", 38: "S2"}, after) == [Alarm(34, 29), Alarm(36, 51)]
    assert new_s1({34: "S1"}, {34: SeverityNow("S1", (21,))}) == []
