"""Rev 2 layer 1's contract on the change types (ADR-113, ADR-114, ADR-117 to ADR-119, `domain/changes.py`):
what the three builders after it read and write through, before any new operation exists.

- Writes: every one, rev 2's included, reads back from its JSON; an entry logged before rev 2 reads the same.
- States: a need « plus tard », the PO's sentence; a theme's requests; a feedback named `FB-n` in an entry.
- `removable`: a soft-deleted story no longer holds its request; a live one still does, with its reason.
- The service: it loads a feedback an entry names, writes « plus tard » with the placement, and hands every
  rev 2 write to its own store method.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest

from app.changes.service import _execute, _load
from app.domain.changes import (
    REV2_WRITES,
    DeleteNeed,
    DeleteTheme,
    Expect,
    FeedbackState,
    FreezeReading,
    InsertNeed,
    InsertRequest,
    InsertTheme,
    Inverse,
    LinkStories,
    NeedRow,
    NeedState,
    OperationRefused,
    RequestRow,
    SetBugStatus,
    SetFeedbackOut,
    SetNeedKind,
    SetNeedQuotes,
    SetNeedResolution,
    SetNeeds,
    SetNeedStatement,
    SetRequestKind,
    SetSeverity,
    ThemeRow,
    World,
    Write,
    feedback_ref,
    parse_ref,
    removable,
    undo_refusal,
    write_json,
    write_of,
)
from tests.changes.support.ops import need, request, world
from tests.changes.test_ops_service import store

AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
THEME_ROW = ThemeRow(
    id=12,
    label="Exports",
    summary="Exporter le planning.",
    user_problem="Partager le Gantt",
    user_problems=("Partager le Gantt",),
    first_run_id=3,
    last_run_id=4,
)
NEED_ROW = NeedRow(
    id=7,
    feedback_id=885,
    position=1,
    kind="bug",
    statement="Le PDF coupe le Gantt",
    quotes=("le PDF est coupé",),
    module="planning",
    read_run_id=3,
    later_at=AT,
    po_statement="L'export PDF tronque le Gantt",
    origin="po",
)


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


# ── Writes ──────────────────────────────────────────────────────────────────────────────────────────


REV2: list[Write] = [
    SetFeedbackOut(885, True),
    InsertTheme(THEME_ROW),
    DeleteTheme(12),
    InsertNeed(NEED_ROW),
    DeleteNeed(7),
    SetNeedStatement(7, "L'export PDF tronque le Gantt"),
    SetNeedStatement(7, None),
    SetNeedKind((7, 8), "feature"),
    SetNeedQuotes(7, ("le PDF est coupé", "il manque la fin")),
    SetRequestKind(34, "bug"),
    SetBugStatus(34, "wont_fix"),
    SetBugStatus(34, None),
    SetSeverity(34, "S1", "Bloque la paie"),
    SetSeverity(34, None),
    LinkStories((5, 9), 34),
    FreezeReading(885),
    SetNeedResolution(7, "known_limit"),  # the two-step analysis (ADR-127, `judge_need`)
    SetNeedResolution(7, None),
]


def test_every_rev2_write_reads_back_from_its_json() -> None:
    assert [write_of(write_json(w)) for w in REV2] == REV2
    assert {type(w) for w in REV2} == set(REV2_WRITES)


def test_a_need_set_aside_later_reads_back_and_an_older_entry_reads_as_before() -> None:
    later = SetNeeds((1, 2), None, later=True)
    assert write_of(write_json(later)) == later
    before_rev2 = {"op": "needs", "ids": [1, 2], "request": 35, "excluded": False}
    assert write_of(before_rev2) == SetNeeds((1, 2), 35)
    assert (
        write_json(SetNeeds((1, 2), 35)) == before_rev2
    )  # nothing new in an entry that is not « plus tard »


def test_a_request_logged_before_its_bug_facts_existed_puts_back_none() -> None:
    old = request(34, "Export PDF", (1,), 12).row.model_dump(mode="json")
    for name in ("bug_status", "po_severity", "po_severity_note"):
        old.pop(name)
    assert RequestRow.model_validate(old).bug_status is None
    bug = request(34, "Export PDF", (1,), 12).row.model_copy(
        update={"kind": "bug", "bug_status": "to_fix", "po_severity": "S2", "po_severity_note": "gênant"}
    )
    assert write_of(write_json(InsertRequest(bug))) == InsertRequest(bug)


@pytest.mark.parametrize(
    "data",
    [
        {"op": "bug_status", "request": 34, "status": "fixed"},
        {"op": "severity", "request": 34, "severity": "S4", "note": None},
        {"op": "need_kind", "ids": [7], "kind": "ux"},
        {"op": "teleport", "request": 34},
    ],
)
def test_a_write_outside_its_vocabulary_is_refused_never_guessed(data: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        write_of(data)


def test_an_inverse_carries_rev2_writes() -> None:
    inverse = Inverse("delete_theme", (), (InsertTheme(THEME_ROW), LinkStories((5,), 34)))
    assert Inverse.of(inverse.as_json()) == inverse


# ── States ──────────────────────────────────────────────────────────────────────────────────────────


def test_a_needs_facts_name_later_only_when_it_waits() -> None:
    """A proposal or an inverse written before rev 2 compares these facts: they stay the same."""
    assert need(1, 34).facts() == {"request": 34, "excluded": False}
    waiting = need(5, None).model_copy(update={"later": True})
    assert waiting.facts() == {"request": None, "excluded": False, "later": True}


def test_a_need_shows_the_pos_sentence_over_renes() -> None:
    assert need(1, 34).shown == "besoin 1"
    assert need(1, 34).model_copy(update={"po_statement": "Le sien"}).shown == "Le sien"


def test_a_feedback_is_named_by_its_key_in_an_entry() -> None:
    assert feedback_ref(885) == "FB-885"
    assert parse_ref("FB-885") == ("feedback", 885)
    assert parse_ref("need:5") == ("need", 5) and parse_ref("REQ-34") == ("request", 34)
    item = FeedbackState(id=885, excluded=True, frozen=False, flagged=False, need_ids=(7,))
    found = World(feedback={885: item})
    assert found.state("FB-885") == item and found.feedback_item(885).key == "FB-885"
    assert found.state("FB-886") is None


def test_an_undo_expects_a_feedback_as_it_left_it() -> None:
    """An `exclude`'s inverse expects the feedback still out; brought back since, or gone, it is refused."""
    inverse = Inverse("exclude", (Expect("FB-885", True, {"excluded": True}),), (SetFeedbackOut(885, False),))
    out = FeedbackState(id=885, excluded=True, frozen=False, flagged=False, need_ids=(7,))
    back = out.model_copy(update={"excluded": False})
    assert undo_refusal(inverse, False, World(feedback={885: out})) is None
    assert undo_refusal(inverse, False, World(feedback={885: back})) == "changed_since"
    assert undo_refusal(inverse, False, World()) == "target_gone"


# ── removable: live stories only (ADR-114) ──────────────────────────────────────────────────────────


def test_a_request_whose_stories_are_all_deleted_may_go() -> None:
    held = request(35, "Export PNG", (3,), 12).model_copy(update={"deleted_stories": (5, 9)})
    removable(held, "delete")  # no live story: nothing refuses


def test_a_live_story_still_holds_its_request() -> None:
    held = request(35, "Export PNG", (3,), 12, stories=1).model_copy(update={"deleted_stories": (5,)})
    with pytest.raises(OperationRefused) as refused:
        removable(held, "merge")
    assert refused.value.reason == "has_story"


# ── The service's seams ─────────────────────────────────────────────────────────────────────────────


def test_the_service_loads_a_feedback_an_entry_names() -> None:
    memory = store()

    async def load() -> World:
        async with memory.transaction() as tx:
            return await _load(tx, ["FB-101", "need:1"], lock=True)

    loaded = run(load())
    assert loaded.feedback_item(101).need_ids == (1,)
    assert set(loaded.needs) == {1} and set(loaded.requests) == {34} and set(loaded.themes) == {12}


def test_a_theme_lists_its_requests() -> None:
    memory = store()

    async def load() -> World:
        async with memory.transaction() as tx:
            return await _load(tx, ["TH-12", "TH-13"], lock=False)

    themes = run(load()).themes
    assert (themes[12].request_ids, themes[13].request_ids) == ((34, 35), (36,))


def test_a_need_waits_later_and_placing_it_clears_that() -> None:
    memory = store()

    async def place(*writes: Write) -> NeedState:
        async with memory.transaction() as tx:
            await _execute(tx, writes, ())
            found = await tx.need(5)
            assert found is not None
            return found

    assert run(place(SetNeeds((5,), None, later=True))).later
    assert not run(place(SetNeeds((5,), 35))).later


class Recorder:
    """A transaction that records which store method each write reaches."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def __getattr__(self, name: str) -> Any:
        async def record(*args: Any) -> None:
            self.calls.append(name)

        return record


WRITER: dict[type, str] = {
    SetFeedbackOut: "set_feedback_out",
    InsertTheme: "insert_theme",
    DeleteTheme: "delete_theme",
    InsertNeed: "insert_need",
    DeleteNeed: "delete_need",
    SetNeedStatement: "set_need_statement",
    SetNeedKind: "set_need_kind",
    SetNeedQuotes: "set_need_quotes",
    FreezeReading: "freeze_reading",
    SetRequestKind: "set_request_kind",
    SetBugStatus: "set_bug_status",
    SetSeverity: "set_severity",
    LinkStories: "link_stories",
    SetNeedResolution: "set_need_resolution",
}


@pytest.mark.parametrize("write", REV2, ids=lambda w: type(w).__name__)
def test_every_rev2_write_reaches_its_own_store_method(write: Write) -> None:
    """Every write of the closed vocabulary is executed by the store, none skipped."""
    tx = Recorder()
    run(_execute(tx, [write], ()))  # type: ignore[arg-type]
    assert tx.calls == [WRITER[type(write)], "refresh"]


def test_the_ops_world_still_builds() -> None:
    """The ops tests' world (`support/ops.py`) needs no rev 2 field: each one has its pre-rev 2 meaning."""
    assert world().need(6).facts() == {"request": None, "excluded": True}
