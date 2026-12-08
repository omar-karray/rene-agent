"""The PO's operations beyond rename (ADR-065, `app/changes/ops/`), pure: each one's checks and refusals, its
writes, what the log keeps, its inverse and when that inverse may apply, and what a history line shows.

The world: REQ-34 « Export PDF du Gantt » (needs 1, 2) and REQ-35 « Export PNG » (need 3) in TH-12
« Exports », REQ-36 « Import Jira » (need 4) in TH-13 « Imports », an open need 5 and a need 6 set aside."""

from typing import Any, get_args

import pytest

from app.changes.ops import OPERATIONS, OperationBody
from app.changes.ops.delete import OPERATION as DELETE
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import OPERATION as MERGE
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import OPERATION as MOVE
from app.changes.ops.move import MoveArgs
from app.changes.ops.place import OPERATION as PLACE
from app.changes.ops.place import PlaceArgs
from app.domain.changes import (
    DeleteRequest,
    InsertRequest,
    Inverse,
    Keep,
    NeedState,
    OperationRefused,
    RequestRow,
    RequestState,
    SetNeeds,
    SetTheme,
    Target,
    TargetNotFound,
    ThemeState,
    World,
    undo_refusal,
    write_json,
    write_of,
)
from app.domain.vocabulary import CHANGE_OPERATIONS

REQ34, REQ35, REQ36 = Target("request", 34), Target("request", 35), Target("request", 36)
TH12, TH13 = Target("theme", 12), Target("theme", 13)


def request(
    id: int, title: str, needs: tuple[int, ...], theme: int | None, *, stories: int = 0, po: bool = False
) -> RequestState:
    row = RequestRow(
        id=id,
        title=title,
        description=f"Les clients demandent : {title.lower()}.",
        theme_id=theme,
        kind="feature",
        plane_issue_id=None,
        status="new",
        backlog_match=None,
        first_run_id=3,
        po_title=None,
        po_kept_at=None,
    )
    return RequestState(row=row, need_ids=needs, stories=stories, po_priority=po)


def need(id: int, request_id: int | None, *, excluded: bool = False) -> NeedState:
    return NeedState(
        id=id, feedback_id=100 + id, request_id=request_id, excluded=excluded, statement=f"besoin {id}"
    )


def world(**changed: Any) -> World:
    requests = {
        34: request(34, "Export PDF du Gantt", (1, 2), 12),
        35: request(35, "Export PNG", (3,), 12),
        36: request(36, "Import Jira", (4,), 13),
    }
    themes = {
        12: ThemeState(id=12, label="Exports", po_label=None, po_kept_at=None),
        13: ThemeState(id=13, label="Imports", po_label=None, po_kept_at=None),
    }
    needs = {1: need(1, 34), 2: need(2, 34), 3: need(3, 35), 4: need(4, 36), 5: need(5, None)}
    needs[6] = need(6, None, excluded=True)
    for key, value in changed.items():
        kind, ident = key.split("_")
        table = {"req": requests, "th": themes, "need": needs}[kind]
        if value is None:
            table.pop(int(ident))  # type: ignore[attr-defined]
        else:
            table[int(ident)] = value  # type: ignore[index]
    return World(requests=requests, themes=themes, needs=needs)


def as_after(change_inverse: dict[str, Any] | None) -> Inverse:
    assert change_inverse is not None
    return Inverse.of(change_inverse)


# ── The registry ────────────────────────────────────────────────────────────────────────────────────


def test_each_operation_is_one_module_named_in_the_vocabulary() -> None:
    assert list(OPERATIONS) == ["rename", "merge", "move", "delete", "place", "reprioritize", "create"]
    assert set(OPERATIONS) <= set(CHANGE_OPERATIONS)
    for name, op in OPERATIONS.items():
        assert op.name == name and op.Args.model_fields["operation"].default == name
    body = get_args(get_args(OperationBody)[0])
    # `create` is proposed only (the guided analysis, P7): no page applies a request René wrote directly.
    assert {arg.model_fields["operation"].default for arg in body} == set(OPERATIONS) - {"create"}


def test_every_write_reads_back_from_its_json() -> None:
    row = world().request(34).row
    writes = [
        Keep(REQ34),
        SetTheme(34, None),
        SetNeeds((1, 2), 35, True),
        DeleteRequest(34),
        InsertRequest(row),
    ]
    assert [write_of(write_json(w)) for w in writes] == writes


# ── Merge ───────────────────────────────────────────────────────────────────────────────────────────


def test_a_merge_moves_the_needs_deletes_the_absorbed_and_keeps_the_survivor() -> None:
    change = MERGE.change(MergeArgs(absorbed=35, into=34), world())
    assert change.writes == (SetNeeds((3,), 34), DeleteRequest(35), Keep(REQ34))
    assert change.refresh == (34,)  # its centroid and evidence follow its needs
    assert change.targets == ["REQ-34", "REQ-35"]
    assert change.before["REQ-35"]["row"]["title"] == "Export PNG"  # the whole row, to put it back
    assert change.before["REQ-35"]["needs"] == [3] and change.after["REQ-35"] is None
    assert change.after["REQ-34"]["needs"] == [1, 2, 3]
    detail = MERGE.detail(change.before, change.after, undo=False)
    assert (detail.subject and detail.subject.key, detail.destination and detail.destination.key) == (
        "REQ-35",
        "REQ-34",
    )
    assert detail.needs == 1 and detail.subject and detail.subject.title == "Export PNG"


def test_a_merge_undo_puts_the_row_back_with_its_id_while_the_needs_are_still_there() -> None:
    change = MERGE.change(MergeArgs(absorbed=35, into=34), world())
    inverse = as_after(change.inverse)
    assert inverse.writes == (InsertRequest(world().request(35).row), SetNeeds((3,), 35))
    assert inverse.refresh == (35, 34)
    merged = world(req_35=None, req_34=request(34, "Export PDF du Gantt", (1, 2, 3), 12), need_3=need(3, 34))
    assert undo_refusal(inverse, False, merged) is None
    moved_on = world(req_35=None, need_3=need(3, 36))  # need 3 placed elsewhere since
    assert undo_refusal(inverse, False, moved_on) == "changed_since"
    gone = world(req_35=None, req_34=None, need_3=need(3, 34))
    assert undo_refusal(inverse, False, gone) == "target_gone"


@pytest.mark.parametrize(
    ("args", "changed", "reason"),
    [
        (MergeArgs(absorbed=34, into=34), {}, "same_request"),
        (
            MergeArgs(absorbed=35, into=34),
            {"req_35": request(35, "Export PNG", (3,), 12, stories=1)},
            "has_story",
        ),
        (
            MergeArgs(absorbed=35, into=34),
            {"req_35": request(35, "Export PNG", (3,), 12, po=True)},
            "has_po_priority",
        ),
    ],
)
def test_a_merge_is_refused_with_its_reason(args: MergeArgs, changed: dict[str, Any], reason: str) -> None:
    with pytest.raises(OperationRefused) as refused:
        MERGE.change(args, world(**changed))
    assert refused.value.reason == reason


def test_only_the_absorbed_request_must_be_free_of_stories() -> None:
    held = {"req_34": request(34, "Export PDF du Gantt", (1, 2), 12, stories=2, po=True)}
    assert MERGE.change(MergeArgs(absorbed=35, into=34), world(**held)).writes[1] == DeleteRequest(35)
    with pytest.raises(TargetNotFound):
        MERGE.change(MergeArgs(absorbed=99, into=34), world())


# ── Move ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_move_sets_the_theme_and_keeps_the_request_and_the_theme() -> None:
    change = MOVE.change(MoveArgs(request=35, theme=13), world())
    assert change.writes == (SetTheme(35, 13), Keep(REQ35), Keep(TH13))
    assert change.targets == ["REQ-35", "TH-13", "TH-12"]
    detail = MOVE.detail(change.before, change.after, undo=False)
    assert detail.source and (detail.source.key, detail.source.title) == ("TH-12", "Exports")
    assert detail.destination and (detail.destination.key, detail.destination.title) == ("TH-13", "Imports")
    inverse = as_after(change.inverse)
    assert inverse.writes == (SetTheme(35, 12),)
    moved = world(req_35=request(35, "Export PNG", (3,), 13))
    assert undo_refusal(inverse, False, moved) is None
    assert undo_refusal(inverse, False, world()) == "changed_since"  # moved back since
    assert undo_refusal(inverse, False, world(req_35=request(35, "Export PNG", (3,), 13), th_12=None)) == (
        "target_gone"  # the theme it left is gone (a reset): nowhere to go back to
    )


def test_an_unthemed_request_moves_and_its_undo_unthemes_it() -> None:
    change = MOVE.change(MoveArgs(request=35, theme=13), world(req_35=request(35, "Export PNG", (3,), None)))
    assert as_after(change.inverse).writes == (SetTheme(35, None),)
    assert MOVE.detail(change.before, change.after, undo=False).source is None


def test_a_move_is_refused_into_its_own_theme_or_a_missing_one() -> None:
    with pytest.raises(OperationRefused) as refused:
        MOVE.change(MoveArgs(request=35, theme=12), world())
    assert refused.value.reason == "same_theme"
    with pytest.raises(TargetNotFound):
        MOVE.change(MoveArgs(request=35, theme=99), world())


# ── « Pas une demande » ─────────────────────────────────────────────────────────────────────────────


def test_not_a_request_sets_its_needs_aside_and_deletes_it() -> None:
    change = DELETE.change(DeleteArgs(request=34), world())
    assert change.writes == (SetNeeds((1, 2), None, True), DeleteRequest(34))  # never grouped again
    assert change.after == {"REQ-34": None, "excluded": [1, 2]}
    detail = DELETE.detail(change.before, change.after, undo=False)
    assert detail.subject and detail.subject.title == "Export PDF du Gantt" and detail.needs == 2
    inverse = as_after(change.inverse)
    assert inverse.writes == (InsertRequest(world().request(34).row), SetNeeds((1, 2), 34))
    aside = world(req_34=None, need_1=need(1, None, excluded=True), need_2=need(2, None, excluded=True))
    assert undo_refusal(inverse, False, aside) is None
    placed_since = world(req_34=None, need_1=need(1, 35), need_2=need(2, None, excluded=True))
    assert undo_refusal(inverse, False, placed_since) == "changed_since"


@pytest.mark.parametrize(("stories", "po", "reason"), [(1, False, "has_story"), (0, True, "has_po_priority")])
def test_not_a_request_is_refused_while_a_story_or_a_priority_holds_it(
    stories: int, po: bool, reason: str
) -> None:
    held = world(req_34=request(34, "Export PDF du Gantt", (1, 2), 12, stories=stories, po=po))
    with pytest.raises(OperationRefused) as refused:
        DELETE.change(DeleteArgs(request=34), held)
    assert refused.value.reason == reason


# ── Place ───────────────────────────────────────────────────────────────────────────────────────────


def test_a_need_placed_from_another_request_moves_and_both_requests_follow() -> None:
    change = PLACE.change(PlaceArgs(need=2, request=35), world())
    assert change.writes == (SetNeeds((2,), 35), Keep(REQ35))
    assert change.refresh == (34, 35)
    assert change.targets == ["REQ-35", "REQ-34"]
    detail = PLACE.detail(change.before, change.after, undo=False)
    assert detail.need and (detail.need.id, detail.need.feedback_key, detail.need.statement) == (
        2,
        "FB-102",
        "besoin 2",
    )
    assert detail.source and detail.source.key == "REQ-34"
    assert detail.destination and detail.destination.title == "Export PNG"
    inverse = as_after(change.inverse)
    assert inverse.writes == (SetNeeds((2,), 34, False),)
    assert undo_refusal(inverse, False, world(need_2=need(2, 35))) is None
    assert undo_refusal(inverse, False, world(need_2=need(2, 35), req_34=None)) == "target_gone"


def test_an_open_or_set_aside_need_is_placed_and_its_undo_puts_it_back() -> None:
    opened = PLACE.change(PlaceArgs(need=5, request=34), world())
    assert as_after(opened.inverse).writes == (SetNeeds((5,), None, False),)
    assert PLACE.detail(opened.before, opened.after, undo=False).source is None
    aside = PLACE.change(PlaceArgs(need=6, request=34), world())
    assert aside.writes[0] == SetNeeds((6,), 34, False)  # no longer set aside
    assert as_after(aside.inverse).writes == (SetNeeds((6,), None, True),)


def test_a_place_is_refused_into_its_own_request_or_out_of_a_last_need() -> None:
    with pytest.raises(OperationRefused) as same:
        PLACE.change(PlaceArgs(need=1, request=34), world())
    assert same.value.reason == "same_request"
    with pytest.raises(OperationRefused) as last:
        PLACE.change(PlaceArgs(need=3, request=34), world())  # REQ-35's only need: merge it instead
    assert last.value.reason == "last_need"
    with pytest.raises(TargetNotFound):
        PLACE.change(PlaceArgs(need=99, request=34), world())


# ── What an undo logs, and how its line reads ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("op", "args"),
    [
        (MERGE, MergeArgs(absorbed=35, into=34)),
        (MOVE, MoveArgs(request=35, theme=13)),
        (DELETE, DeleteArgs(request=34)),
        (PLACE, PlaceArgs(need=2, request=35)),
    ],
)
def test_an_undo_logs_the_change_reversed_and_reads_as_the_same_change(op: Any, args: Any) -> None:
    change = op.change(args, world())
    before, after = op.undo_log(change.before, change.after, world())
    assert (before, after) == (change.after, change.before)
    assert op.detail(before, after, undo=True) == op.detail(change.before, change.after, undo=False)


def test_a_proposal_is_stale_once_anything_it_read_changed() -> None:
    draft = MERGE.proposal(MergeArgs(absorbed=35, into=34), world())
    assert draft.payload == {"operation": "merge", "absorbed": 35, "into": 34}
    assert draft.diff["detail"]["subject"]["key"] == "REQ-35"
    assert MERGE.is_current(draft.expected, world())
    assert not MERGE.is_current(draft.expected, world(need_3=need(3, 36)))
