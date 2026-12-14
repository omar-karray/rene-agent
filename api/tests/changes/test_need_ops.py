"""LN.1, LN.2, LN.5: a need named `BES-n` and its five operations (`edit_need`, `split_need`, `merge_needs`,
`add_need`, `delete_need`), through the service on the in-memory store. Each keeps René's words beside the
PO's, checks that a quote copies the customer, freezes the feedback's reading (a reset keeps the PO's
version), leaves the new vector to the next embedding pass, and undoes while the rows are as it left them."""

import pytest

from app.changes.ops.add_need import AddNeedArgs
from app.changes.ops.delete_need import DeleteNeedArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.judge_need import JudgeNeedArgs
from app.changes.ops.merge_needs import MergeNeedsArgs
from app.changes.ops.split_need import NeedPart, SplitNeedArgs
from app.domain.changes import TargetNotFound, parse_ref
from app.domain.keys import format_key, parse_key
from tests.changes.support.apply import apply, need, refused, undo, undo_refused
from tests.changes.support.fakes import MemoryChangeStore, open_need
from tests.changes.test_ops_service import store

TEXT = "Je veux exporter le Gantt en PDF. Et pouvoir l'imprimer en A3 pour la réunion."


def with_text() -> MemoryChangeStore:
    """The world of `store()`, need 1's feedback with its text, and a second need (6) read from it."""
    memory = store()
    memory.tables.texts[101] = TEXT
    memory.tables.requests.needs.append(open_need(6, 101, [1.0, 0.0, 0.0], 34, "imprimer en A3"))
    return memory


def test_a_need_is_named_bes() -> None:
    assert format_key("need", 412) == "BES-412"
    assert (parse_key("BES-412").type, parse_key("BES-412").id) == ("need", 412)
    assert parse_ref("BES-7") == ("need", 7)


# ── edit_need ───────────────────────────────────────────────────────────────────────────────────────


def test_edit_need_keeps_renes_words_beside_the_pos() -> None:
    memory = with_text()
    entry = apply(memory, EditNeedArgs(need=1, statement="Exporter le planning en PDF"))
    edited = need(memory, 1)
    assert edited is not None and edited.po_statement == "Exporter le planning en PDF"
    assert edited.statement == "exporter le Gantt en PDF" and edited.shown == "Exporter le planning en PDF"
    assert 101 in memory.tables.frozen and 1 in memory.tables.unembedded
    assert (entry.detail.before, entry.detail.after) == (
        "exporter le Gantt en PDF",
        "Exporter le planning en PDF",
    )
    undo(memory, entry)
    back = need(memory, 1)
    assert back is not None and back.po_statement is None


def test_edit_need_to_the_same_words_or_kind_is_refused() -> None:
    memory = with_text()
    assert refused(memory, EditNeedArgs(need=1, statement="exporter le Gantt en PDF")) == "unchanged"
    assert refused(memory, EditNeedArgs(need=1, kind="feature")) == "unchanged"


def test_edit_need_changes_its_kind() -> None:
    memory = with_text()
    apply(memory, EditNeedArgs(need=1, kind="bug"))
    edited = need(memory, 1)
    assert edited is not None and edited.kind == "bug"


# ── split_need ──────────────────────────────────────────────────────────────────────────────────────


def split(quotes: tuple[str, str] = ("exporter le Gantt en PDF", "l'imprimer en A3")) -> SplitNeedArgs:
    return SplitNeedArgs(
        need=1,
        parts=(
            NeedPart(statement="Exporter le Gantt en PDF", quotes=(quotes[0],)),
            NeedPart(statement="Imprimer le Gantt en A3", quotes=(quotes[1],)),
        ),
    )


def test_split_need_makes_a_second_need_with_a_reserved_id() -> None:
    memory = with_text()
    entry = apply(memory, split())
    new_id = entry.detail.other.id if entry.detail.other else None
    assert new_id is not None and new_id not in (1, 2, 3, 4, 5, 6)
    made = need(memory, new_id)
    assert made is not None and made.request_id == 34 and made.origin == "po" and made.feedback_id == 101
    assert made.statement == "Imprimer le Gantt en A3" and new_id in memory.tables.unembedded
    first = need(memory, 1)
    assert first is not None and first.row is not None and first.row.quotes == ("exporter le Gantt en PDF",)
    undo(memory, entry)
    assert need(memory, new_id) is None
    back = need(memory, 1)
    assert back is not None and back.row is not None and back.row.quotes == ("citation 1",)


def test_a_quote_that_copies_nothing_of_the_feedback_is_refused() -> None:
    assert refused(with_text(), split(("exporter le Gantt en PDF", "un export Excel"))) == "not_verbatim"


# ── merge_needs ─────────────────────────────────────────────────────────────────────────────────────


def test_merge_needs_of_one_feedback_joins_their_quotes() -> None:
    memory = with_text()
    entry = apply(memory, MergeNeedsArgs(absorbed=6, into=1, statement="Exporter et imprimer le Gantt"))
    assert need(memory, 6) is None
    kept = need(memory, 1)
    assert kept is not None and kept.row is not None and kept.row.quotes == ("citation 1", "citation 6")
    assert kept.shown == "Exporter et imprimer le Gantt"
    undo(memory, entry)
    back = need(memory, 6)
    assert back is not None and back.request_id == 34


@pytest.mark.parametrize(
    ("absorbed", "into", "reason"), [(1, 1, "same_need"), (2, 1, "other_feedback")], ids=["same", "other"]
)
def test_merge_needs_refuses(absorbed: int, into: int, reason: str) -> None:
    args = MergeNeedsArgs(absorbed=absorbed, into=into, statement="Un besoin")
    assert refused(with_text(), args) == reason


# ── add_need, delete_need ───────────────────────────────────────────────────────────────────────────


def test_add_need_starts_open_with_the_pos_origin() -> None:
    memory = with_text()
    entry = apply(
        memory,
        AddNeedArgs(feedback=101, kind="feature", statement="Préparer la réunion", quotes=("la réunion",)),
    )
    added = need(memory, int(entry.target.key.removeprefix("BES-")))
    assert added is not None and added.request_id is None and added.origin == "po" and not added.later
    assert added.id in memory.tables.unembedded and 101 in memory.tables.frozen
    undo(memory, entry)
    assert need(memory, added.id) is None


def test_add_need_to_an_unknown_feedback_is_not_found() -> None:
    with pytest.raises(TargetNotFound):
        apply(with_text(), AddNeedArgs(feedback=999, kind="bug", statement="Un bug", quotes=("bug",)))


def test_delete_need_keeps_it_whole_for_annuler_and_spares_a_requests_last_need() -> None:
    memory = with_text()
    assert refused(memory, DeleteNeedArgs(need=3)) == "last_need"
    entry = apply(memory, DeleteNeedArgs(need=6))
    assert need(memory, 6) is None
    undo(memory, entry)
    back = need(memory, 6)
    assert back is not None and back.statement == "imprimer en A3" and back.request_id == 34
    assert undo_refused(memory, entry) == "already_undone"


def test_a_need_the_po_shaped_survives_a_reset() -> None:
    """LN.5: the PO's sentence stays after a reset (the feedback's reading is frozen)."""
    memory = with_text()
    apply(memory, EditNeedArgs(need=5, statement="Exporter une image du planning"))
    memory.reset()
    kept = need(memory, 5)
    assert kept is not None and kept.po_statement == "Exporter une image du planning"


# ── judge_need (ADR-127: the PO's verdict) ─────────────────────────────────────────────────────────


def test_judge_need_sets_the_po_s_verdict_freezes_the_reading_and_undoes() -> None:
    memory = with_text()
    open_one = 5  # read from feedback 105, in no request
    entry = apply(memory, JudgeNeedArgs(need=open_one, resolution="known_limit"))
    judged = need(memory, open_one)
    assert judged is not None and judged.row is not None and judged.row.resolution == "known_limit"
    assert 105 in memory.tables.frozen
    assert (entry.operation, entry.detail.before, entry.detail.after) == ("judge_need", "", "known_limit")
    assert entry.detail.need is not None and entry.detail.need.id == open_one
    undo(memory, entry)
    back = need(memory, open_one)
    assert back is not None and back.row is not None and back.row.resolution is None


def test_judge_need_to_the_same_verdict_is_refused() -> None:
    memory = with_text()
    apply(memory, JudgeNeedArgs(need=6, resolution="new"))
    assert refused(memory, JudgeNeedArgs(need=6, resolution="new")) == "unchanged"


def test_a_need_in_a_request_keeps_a_verdict_that_asks_for_one() -> None:
    memory = with_text()  # needs 1 and 6 are in REQ-34
    assert refused(memory, JudgeNeedArgs(need=1, resolution="exists")) == "placed"
    apply(memory, JudgeNeedArgs(need=1, resolution="defect"))  # still asks for a request: taken


def test_a_verdict_that_asks_for_nothing_takes_an_open_need_out_of_the_routes() -> None:
    memory = with_text()
    apply(memory, JudgeNeedArgs(need=5, resolution="shipped"))
    assert 5 in memory.tables.requests.unrequestable
    apply(memory, JudgeNeedArgs(need=5, resolution="new"))
    assert 5 not in memory.tables.requests.unrequestable
