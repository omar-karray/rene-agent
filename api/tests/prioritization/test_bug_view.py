"""The plan's bugs view (rev 2, Priorisation's code round), offline: each bug's row says code's severity
and the PO's over it, their status, and where its sheet stands, its life read from the mirror's item and
triage's own reports; the bugs out of the lane (fixed, « ne sera pas corrigé ») come back as
`bugs_out`. No model call: the view reads no judgment.

The sample's bug is REQ-5, S1 from two urgent accounts (one enterprise); a second bug, REQ-6, S3 from one
account, joins it where a test needs two.
"""

from dataclasses import replace
from datetime import timedelta

import pytest

from app.backlog.snapshot import PlaneItem
from app.domain.bugs import SentItem
from app.prioritization import ranking
from app.prioritization.bug_states import sheet_row
from app.prioritization.context import BugState, PrioritizationContext, SheetRow
from app.prioritization.rules.triage import BugDecisions
from app.prioritization.views import PreviewRequest
from tests.prioritization.support.fakes import NOW, MemoryBugDecisions, MemoryBugStates, MemoryEvidenceStore
from tests.prioritization.support.judging import report, request
from tests.prioritization.support.ranking import REPORTS, REQUESTS, setup

pytestmark = pytest.mark.anyio

FREEZE = request(6, "Gel de l'écran de planning", [], kind="bug")
FIXED_AT = NOW - timedelta(days=5)


def with_bugs(
    states: dict[int, BugState] | None = None, decisions: BugDecisions | None = None, *, second: bool = False
) -> PrioritizationContext:
    ctx = setup()
    if second:
        ctx = replace(
            ctx,
            evidence=MemoryEvidenceStore([*REQUESTS, FREEZE], {**REPORTS, 6: [report(30, "E", urgency=1)]}),
        )
    return replace(
        ctx,
        bugs=MemoryBugDecisions(decisions or BugDecisions(overrides={}, out=())),
        bug_states=MemoryBugStates(states or {}),
    )


def sent(group: str, completed_days_ago: int | None = None) -> SheetRow:
    completed = None if completed_days_ago is None else NOW - timedelta(days=completed_days_ago)
    return SheetRow(
        id=41, status="pushed", plane_ref="CAD-214", item=SentItem(group=group, completed_at=completed)
    )


async def test_a_bug_with_nothing_decided_reads_to_triage_with_no_sheet() -> None:
    view = await ranking.plan_view(with_bugs())
    [bug] = view.bugs
    assert (bug.severity, bug.code_severity, bug.severity_override) == ("S1", "S1", None)
    assert (bug.status, bug.sheet) == ("to_triage", None)
    assert view.bugs_out == []


async def test_without_a_state_reader_the_rows_keep_their_defaults() -> None:
    [bug] = (await ranking.plan_view(setup())).bugs
    assert (bug.code_severity, bug.status, bug.sheet) == ("S1", "to_triage", None)


async def test_the_pos_severity_sits_over_codes_and_both_are_said() -> None:
    view = await ranking.plan_view(with_bugs(decisions=BugDecisions(overrides={5: "S2"}, out=())))
    [bug] = view.bugs
    assert (bug.severity, bug.code_severity, bug.severity_override, bug.now) == ("S2", "S1", "S2", False)


async def test_a_waiting_sheet_and_the_pos_status_are_on_the_row() -> None:
    draft = SheetRow(id=40, status="draft")
    [bug] = (await ranking.plan_view(with_bugs({5: BugState("to_fix", draft)}))).bugs
    assert bug.status == "to_fix"
    assert bug.sheet is not None
    assert (bug.sheet.id, bug.sheet.status, bug.sheet.plane_ref, bug.sheet.life) == (40, "draft", None, None)


@pytest.mark.parametrize(
    ("row", "life", "new_reports"),
    [
        (sent("started"), "sent", 0),
        (sent("completed", completed_days_ago=1), "fixed", 0),  # the reports are two days old: before the fix
        (sent("completed", completed_days_ago=5), "reopened", 2),  # both reports came after the fix
        (SheetRow(id=41, status="pushed"), None, 0),  # sent, not in the mirror (yet): no life on a guess
    ],
)
async def test_a_sent_sheets_life_is_read_from_its_item_and_the_reports(
    row: SheetRow, life: str | None, new_reports: int
) -> None:
    [bug] = (await ranking.plan_view(with_bugs({5: BugState("to_fix", row)}))).bugs
    assert bug.sheet is not None
    assert (bug.sheet.plane_ref, bug.sheet.life, bug.sheet.new_reports) == (row.plane_ref, life, new_reports)


async def test_the_bugs_out_of_the_lane_come_back_with_their_state() -> None:
    fixed = sent("completed", completed_days_ago=1)
    view = await ranking.plan_view(
        with_bugs(
            {5: BugState("to_fix", fixed), 6: BugState("wont_fix")},
            BugDecisions(overrides={}, out={5, 6}),
            second=True,
        )
    )
    assert view.bugs == []
    assert [(b.position, b.request_id, b.status, b.severity) for b in view.bugs_out] == [
        (1, 5, "to_fix", "S1"),
        (2, 6, "wont_fix", "S3"),
    ]
    assert view.bugs_out[0].sheet is not None and view.bugs_out[0].sheet.life == "fixed"


async def test_a_what_if_reads_no_bug_state() -> None:
    """The preview answers moves only: the states (and Plane behind them) are never read for it."""

    class Refusing(MemoryBugStates):
        async def states(self, request_ids: object) -> dict[int, BugState]:
            raise AssertionError("a what-if read the bug states")

    await ranking.preview(replace(setup(), bug_states=Refusing()), PreviewRequest(horizon_sprints=4))


def test_a_stored_sheet_takes_its_item_from_the_mirror_only_when_sent_and_found() -> None:
    item = PlaneItem(id="p-1", sequence_id=214, ref="CAD-214", title="x", state="Done", group="completed")
    items = {"p-1": item}
    assert sheet_row(40, "draft", None, items) == SheetRow(id=40, status="draft")
    assert sheet_row(41, "pushed", "p-2", items) == SheetRow(id=41, status="pushed")
    assert sheet_row(41, "pushed", "p-1", items) == SheetRow(
        id=41, status="pushed", plane_ref="CAD-214", item=SentItem(group="completed", completed_at=None)
    )
