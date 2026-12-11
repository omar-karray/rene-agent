"""LB.1, the bug operations (`bug_status`, `bug_severity`, `reclassify`), through the service on the in-memory
store: a feature is refused (`not_bug`), the PO's note is kept, and « Annuler » puts back what a change to a
feature cleared."""

from dataclasses import replace

import pytest

from app.changes.ops.bug_severity import BugSeverityArgs
from app.changes.ops.bug_status import BugStatusArgs
from app.changes.ops.reclassify import ReclassifyArgs
from tests.changes.support.apply import apply, refused, request, undo, undo_refused
from tests.changes.support.fakes import MemoryChangeStore
from tests.changes.test_ops_service import store


def with_bug() -> MemoryChangeStore:
    """REQ-36 is a bug, its need 4 too."""
    memory = store()
    next(r for r in memory.tables.requests.rows if r.id == 36).kind = "bug"
    memory.tables.requests.needs = [
        replace(n, kind="bug") if n.id == 4 else n for n in memory.tables.requests.needs
    ]
    return memory


def test_a_bugs_status_with_the_pos_reason_and_its_undo() -> None:
    memory = with_bug()
    entry = apply(memory, BugStatusArgs(request=36, status="wont_fix", note="Limite connue du produit"))
    state = request(memory, 36)
    assert state is not None and state.row.bug_status == "wont_fix" and state.row.po_kept_at is not None
    assert entry.detail.note == "Limite connue du produit"
    assert refused(memory, BugStatusArgs(request=36, status="wont_fix", note="Encore")) == "unchanged"
    undo(memory, entry)
    back = request(memory, 36)
    assert back is not None and back.row.bug_status is None


def test_wont_fix_needs_the_pos_reason() -> None:
    with pytest.raises(ValueError):
        BugStatusArgs(request=36, status="wont_fix")


def test_a_feature_is_ranked_not_triaged() -> None:
    memory = with_bug()
    assert refused(memory, BugStatusArgs(request=34, status="to_fix")) == "not_bug"
    assert refused(memory, BugSeverityArgs(request=34, severity="S1", note="Bloquant")) == "not_bug"


def test_the_pos_severity_over_codes_and_lifting_it() -> None:
    memory = with_bug()
    entry = apply(memory, BugSeverityArgs(request=36, severity="S1", note="Bloque la paie"))
    state = request(memory, 36)
    assert state is not None and (state.row.po_severity, state.row.po_severity_note) == (
        "S1",
        "Bloque la paie",
    )
    apply(memory, BugSeverityArgs(request=36, severity=None))
    lifted = request(memory, 36)
    assert lifted is not None and lifted.row.po_severity is None
    assert undo_refused(memory, entry) == "changed_since"


def test_reclassify_a_bug_as_a_feature_clears_its_facts_and_undo_puts_them_back() -> None:
    memory = with_bug()
    apply(memory, BugStatusArgs(request=36, status="to_fix"))
    entry = apply(memory, ReclassifyArgs(request=36, kind="feature"))
    state = request(memory, 36)
    assert state is not None and state.row.kind == "feature" and state.row.bug_status is None
    assert state.bug_needs == ()
    undo(memory, entry)
    back = request(memory, 36)
    assert back is not None and back.row.kind == "bug" and back.row.bug_status == "to_fix"
    assert back.bug_needs == (4,)


def test_reclassify_refuses_the_same_kind_and_a_feature_the_po_ranked() -> None:
    memory = with_bug()
    assert refused(memory, ReclassifyArgs(request=36, kind="bug")) == "unchanged"
    memory.tables.po_priorities.add(34)
    assert refused(memory, ReclassifyArgs(request=34, kind="bug")) == "has_po_priority"
