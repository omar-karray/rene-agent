"""LT.1 and LT 5b, the theme operations (`create_theme`, `merge_theme`, `delete_theme`), and LT.5: a theme the
PO made is kept by a reset and the next run, through the service on the in-memory store."""

from app.changes.ops.create_theme import CreateThemeArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from tests.analysis.support.fakes import StoredTheme
from tests.changes.support.apply import apply, refused, theme, undo, undo_refused
from tests.changes.test_ops_service import store


def test_create_theme_reserves_its_id_and_takes_the_requests() -> None:
    memory = store()
    entry = apply(memory, CreateThemeArgs(label="Intégrations", requests=(36,)))
    made = next(t for t in memory.tables.themes.rows if t.label == "Intégrations")
    assert made.id not in (12, 13) and memory.tables.themes.theme_of[36] == made.id
    assert made.po_kept_at is not None and made.summary == "Intégrations"  # no sentence given: the label
    assert entry.target.key == f"TH-{made.id}" and entry.detail.requests == 1
    left = theme(memory, 13)
    assert left is not None and left.request_ids == ()


def test_undo_deletes_the_new_theme_and_puts_its_requests_back() -> None:
    memory = store()
    entry = apply(memory, CreateThemeArgs(label="Intégrations", summary="Les imports.", requests=(36,)))
    made = memory.tables.themes.theme_of[36]
    undo(memory, entry)
    assert theme(memory, made) is None and memory.tables.themes.theme_of[36] == 13


def test_undo_of_create_theme_is_refused_once_it_holds_more() -> None:
    memory = store()
    entry = apply(memory, CreateThemeArgs(label="Intégrations", requests=(36,)))
    made = memory.tables.themes.theme_of[36]
    apply(memory, MergeThemeArgs(absorbed=12, into=made))
    assert undo_refused(memory, entry) == "changed_since"


def test_merge_theme_moves_the_requests_and_undo_restores_the_theme_whole() -> None:
    memory = store()
    entry = apply(memory, MergeThemeArgs(absorbed=13, into=12))
    assert theme(memory, 13) is None and memory.tables.themes.theme_of[36] == 12
    assert entry.detail.requests == 1
    undo(memory, entry)
    back = theme(memory, 13)
    assert back is not None and back.label == "Imports" and back.request_ids == (36,)


def test_merge_theme_into_itself_is_refused() -> None:
    assert refused(store(), MergeThemeArgs(absorbed=12, into=12)) == "same_theme"


def test_delete_theme_refuses_a_theme_with_requests_and_deletes_an_empty_one() -> None:
    memory = store()
    assert refused(memory, DeleteThemeArgs(theme=12)) == "not_empty"
    memory.tables.themes.rows.append(StoredTheme(14, "Vide", "", [], [0.0, 1.0, 0.0], 1, 1))
    entry = apply(memory, DeleteThemeArgs(theme=14))
    assert theme(memory, 14) is None
    undo(memory, entry)
    back = theme(memory, 14)
    assert back is not None and back.label == "Vide"


def test_a_theme_the_po_made_survives_a_reset() -> None:
    """LT.5: the theme is kept (its mark), with its requests (the cascade); René's untouched TH-13 goes."""
    memory = store()
    apply(memory, CreateThemeArgs(label="Intégrations", requests=(36,)))
    made = memory.tables.themes.theme_of[36]
    memory.reset()
    kept = theme(memory, made)
    assert kept is not None and kept.request_ids == (36,)
    assert theme(memory, 13) is None
    memory.reset(forget_po=True)
    assert theme(memory, made) is None
