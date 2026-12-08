"""The PO's changes, pure rules (ADR-063, `app/domain/changes.py`): keys, the shown title, title checks, the
proposal's diff and staleness, the change's inverse, undo's refusals, the typed « oui »."""

import pytest
from sqlalchemy import String

from app.db.models import CustomerRequest, Theme
from app.domain.changes import (
    MAX_CHARS,
    Naming,
    Target,
    TargetKeyError,
    TitleRefused,
    clean_title,
    is_current,
    rename_change,
    rename_proposal,
    shown,
    typed_decision,
    undo_change,
    undo_refusal,
)

REQ = Target("request", 34)
TH = Target("theme", 12)
GENERATED = Naming(generated="Export PDF du Gantt")
RENAMED = Naming(generated="Export PDF du Gantt", own="Export PDF et PNG")


def test_keys_round_trip() -> None:
    assert REQ.key == "REQ-34" and TH.key == "TH-12"
    assert Target.parse("REQ-34") == REQ and Target.parse(" th-12 ") == TH
    for bad in ("34", "request:34", "FB-3", "REQ-", "REQ-34x"):
        with pytest.raises(TargetKeyError):
            Target.parse(bad)


def test_the_column_lengths_are_the_models() -> None:
    request_col = CustomerRequest.__table__.c.po_title.type
    theme_col = Theme.__table__.c.po_label.type
    assert isinstance(request_col, String) and isinstance(theme_col, String)
    assert {"request": request_col.length, "theme": theme_col.length} == MAX_CHARS


def test_shown_is_the_pos_own_when_set() -> None:
    assert shown(None, "généré") == "généré"
    assert shown("à moi", "généré") == "à moi"
    assert GENERATED.shown == "Export PDF du Gantt" and RENAMED.shown == "Export PDF et PNG"


def test_a_title_is_trimmed_and_collapsed() -> None:
    assert clean_title("  Export   PDF\tet PNG \n", REQ, GENERATED) == "Export PDF et PNG"


@pytest.mark.parametrize(
    ("text", "target", "now", "problem"),
    [
        ("   ", REQ, GENERATED, "empty"),
        ("x" * 301, REQ, GENERATED, "too_long"),
        ("x" * 201, TH, GENERATED, "too_long"),
        (" Export PDF du Gantt ", REQ, GENERATED, "unchanged"),  # what is shown now
        ("Export PDF et PNG", REQ, RENAMED, "unchanged"),
    ],
)
def test_a_title_is_refused(text: str, target: Target, now: Naming, problem: str) -> None:
    with pytest.raises(TitleRefused) as refused:
        clean_title(text, target, now)
    assert refused.value.problem == problem


def test_the_generated_title_is_accepted_once_the_po_set_hers() -> None:
    assert clean_title("Export PDF du Gantt", REQ, RENAMED) == "Export PDF du Gantt"
    assert clean_title("x" * 300, REQ, GENERATED) == "x" * 300


def test_a_proposal_carries_its_diff_and_what_it_saw() -> None:
    draft = rename_proposal(REQ, GENERATED, "Export PDF et PNG")
    assert draft.targets == ["REQ-34"]
    assert draft.payload == {"title": "Export PDF et PNG"}
    assert draft.expected == {"REQ-34": {"generated": "Export PDF du Gantt", "own": None}}
    assert draft.diff == {
        "REQ-34": {"before": GENERATED.shown, "after": "Export PDF et PNG", "generated": GENERATED.generated}
    }


def test_a_target_that_changed_or_is_gone_is_not_current() -> None:
    expected = rename_proposal(REQ, GENERATED, "Nouveau").expected
    assert is_current(expected, REQ, GENERATED)
    assert not is_current(expected, REQ, RENAMED)  # renamed meanwhile
    assert not is_current(expected, REQ, Naming("Titre régénéré"))  # a rerun regenerated it
    assert not is_current(expected, REQ, None)  # gone (a reset)
    assert not is_current(expected, TH, GENERATED)  # not a target of this proposal


def test_a_change_keeps_before_after_and_its_inverse() -> None:
    change = rename_change(REQ, GENERATED, "Export PDF et PNG")
    assert change.before == {"REQ-34": {"generated": "Export PDF du Gantt", "own": None}}
    assert change.after == {"REQ-34": {"generated": "Export PDF du Gantt", "own": "Export PDF et PNG"}}
    assert change.inverse == {
        "operation": "rename",
        "set": {"REQ-34": {"own": None}},
        "expect": {"REQ-34": {"own": "Export PDF et PNG"}},
    }
    assert change.writes == {REQ: "Export PDF et PNG"}


def test_undo_sets_back_what_was_there() -> None:
    change = rename_change(REQ, RENAMED, "Troisième")
    assert change.inverse is not None
    now = {REQ: Naming("Export PDF du Gantt", "Troisième")}
    assert undo_refusal(change.inverse, False, now) is None
    undo = undo_change(change.inverse, now)
    assert undo.writes == {REQ: "Export PDF et PNG"}
    assert undo.after == {"REQ-34": RENAMED.as_json()} and undo.inverse is None


def test_undo_is_refused_with_its_reason() -> None:
    change = rename_change(REQ, GENERATED, "Export PDF et PNG")
    inverse = change.inverse
    as_left = {REQ: RENAMED}
    assert undo_refusal(None, False, as_left) == "not_undoable"  # an undo is not undone in turn
    assert undo_refusal(inverse, True, as_left) == "already_undone"
    assert undo_refusal(inverse, False, {REQ: None}) == "target_gone"
    assert undo_refusal(inverse, False, {}) == "target_gone"
    later = {REQ: Naming("Export PDF du Gantt", "Renommée depuis")}
    assert undo_refusal(inverse, False, later) == "changed_since"
    # A rerun that regenerated the title leaves the PO's own as the entry left it: undo still applies.
    assert undo_refusal(inverse, False, {REQ: Naming("Titre régénéré", "Export PDF et PNG")}) is None


@pytest.mark.parametrize(
    ("message", "decision"),
    [
        ("oui", "apply"),
        ("Oui !", "apply"),
        ("OK.", "apply"),
        ("vas-y", "apply"),
        ("D'accord", "apply"),
        ("non", "reject"),
        ("Non merci", "reject"),
        ("ignore", "reject"),
        ("oui, et renomme REQ-34 en « Export »", None),  # more than a decision: René reads it
        ("pourquoi ?", None),
        ("", None),
    ],
)
def test_a_typed_decision_is_a_closed_list(message: str, decision: str | None) -> None:
    assert typed_decision(message) == decision
