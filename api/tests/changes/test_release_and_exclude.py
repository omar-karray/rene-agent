"""L4.6 `release` with the PO's choice (« Plus tard » · « Sans suite ») and L4.3 `exclude` / `include` (a
whole feedback « hors analyse »), through the service on the in-memory store: checks, writes, the log,
« Annuler » while the rows are as the change left them, and the keep cascade a later need follows."""

from app.changes.ops.delete import DeleteArgs
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.include import IncludeArgs
from app.changes.ops.place import PlaceArgs
from app.changes.ops.release import ReleaseArgs
from app.changes.service import Changes, TargetRef
from tests.changes.support.apply import apply, need, refused, request, run, undo, undo_refused
from tests.changes.test_ops_service import store


def test_release_later_opens_the_need_aside_and_keeps_the_request() -> None:
    memory = store()
    entry = apply(memory, ReleaseArgs(need=1, choice="later"))
    released = need(memory, 1)
    assert released is not None and released.request_id is None and released.later and not released.excluded
    left = request(memory, 34)
    assert left is not None and left.need_ids == (2,) and left.row.po_kept_at is not None
    assert entry.detail.choice == "later" and entry.detail.need is not None
    assert entry.detail.need.id == 1 and entry.target.key == "BES-1"


def test_release_without_a_follow_up_sets_the_need_excluded() -> None:
    memory = store()
    apply(memory, ReleaseArgs(need=1, choice="excluded"))
    released = need(memory, 1)
    assert released is not None and released.excluded and not released.later


def test_release_refuses_a_requests_last_need() -> None:
    memory = store()
    assert refused(memory, ReleaseArgs(need=3, choice="later")) == "last_need"


def test_release_sets_an_open_need_aside_and_undo_opens_it_again() -> None:
    """« Plus tard » / « Sans suite » on an open need (the guided analysis's card, rev 2 layer 4a): the same
    operation, no request left; set aside the same way twice is refused `unchanged`."""
    memory = store()
    entry = apply(memory, ReleaseArgs(need=5, choice="later"))
    aside = need(memory, 5)
    assert aside is not None and aside.later and aside.request_id is None
    assert entry.detail.choice == "later" and entry.detail.source is None
    assert refused(memory, ReleaseArgs(need=5, choice="later")) == "unchanged"

    dropped = apply(memory, ReleaseArgs(need=5, choice="excluded"))  # changed their mind: « Sans suite »
    gone = need(memory, 5)
    assert gone is not None and gone.excluded and not gone.later
    undo(memory, dropped)
    back = need(memory, 5)
    assert back is not None and back.later and not back.excluded  # back to « plus tard »
    undo(memory, entry)
    opened = need(memory, 5)
    assert opened is not None and not opened.later and not opened.excluded


def test_undo_of_a_place_sets_a_later_need_aside_again() -> None:
    """A need kept « plus tard » then placed: « Annuler » the place brings it back « plus tard », not open."""
    memory = store()
    apply(memory, ReleaseArgs(need=5, choice="later"))
    placed = apply(memory, PlaceArgs(need=5, request=34))
    moved = need(memory, 5)
    assert moved is not None and moved.request_id == 34 and not moved.later
    undo(memory, placed)
    back = need(memory, 5)
    assert back is not None and back.request_id is None and back.later


def test_undo_puts_the_need_back_unless_it_moved_since() -> None:
    memory = store()
    entry = apply(memory, ReleaseArgs(need=1, choice="later"))
    undo(memory, entry)
    back = need(memory, 1)
    assert back is not None and back.request_id == 34 and not back.later

    again = apply(memory, ReleaseArgs(need=1, choice="later"))
    apply(memory, PlaceArgs(need=1, request=35))  # the PO found it a home since
    assert undo_refused(memory, again) == "changed_since"
    assert undo_refused(memory, entry) == "already_undone"


def test_a_later_need_survives_a_reset_with_its_choice() -> None:
    memory = store()
    apply(memory, ReleaseArgs(need=1, choice="later"))
    memory.reset()
    kept = need(memory, 1)
    assert kept is not None and kept.later
    memory.reset(forget_po=True)
    forgotten = need(memory, 1)
    assert forgotten is not None and not forgotten.later


def test_the_needs_history_is_read_by_its_key() -> None:
    memory = store()
    entry = apply(memory, ReleaseArgs(need=1, choice="later"))
    history = run(Changes(memory).history(TargetRef.parse("BES-1")))
    assert [h.id for h in history] == [entry.id]
    assert [h.id for h in run(Changes(memory).history(TargetRef.parse("REQ-34")))] == [entry.id]


def test_exclude_takes_the_feedback_out_and_include_brings_it_back() -> None:
    memory = store()
    memory.tables.texts[101] = "Je veux exporter le Gantt en PDF."
    out = apply(memory, ExcludeArgs(feedback=101))
    assert 101 in memory.tables.out and out.detail.feedback == "FB-101" and out.target.key == "FB-101"
    assert refused(memory, ExcludeArgs(feedback=101)) == "unchanged"
    back = apply(memory, IncludeArgs(feedback=101))
    assert 101 not in memory.tables.out and back.detail.feedback == "FB-101"
    assert refused(memory, IncludeArgs(feedback=101)) == "unchanged"


def test_undo_of_exclude_brings_it_back_while_it_is_still_out() -> None:
    memory = store()
    memory.tables.texts[101] = "Je veux exporter le Gantt en PDF."
    out = apply(memory, ExcludeArgs(feedback=101))
    apply(memory, IncludeArgs(feedback=101))
    assert undo_refused(memory, out) == "changed_since"
    again = apply(memory, ExcludeArgs(feedback=101))
    undo(memory, again)
    assert 101 not in memory.tables.out
    assert undo_refused(memory, again) == "already_undone"


def test_delete_sets_its_needs_aside_as_the_po_chose() -> None:
    """The delete choice (/changes clean-up): « Plus tard » or « Sans suite » (the default, as before
    rev 2)."""
    memory = store()
    entry = apply(memory, DeleteArgs(request=36, choice="later"))
    aside = need(memory, 4)
    assert aside is not None and aside.later and not aside.excluded and entry.detail.choice == "later"
    undo(memory, entry)
    back = need(memory, 4)
    assert back is not None and back.request_id == 36 and not back.later
    apply(memory, DeleteArgs(request=36))
    excluded = need(memory, 4)
    assert excluded is not None and excluded.excluded
