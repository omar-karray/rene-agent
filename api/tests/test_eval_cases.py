"""The multi-need cases (`app/analysis/reading/cases.py`, `evals/analysis/cases.yaml`, ADR-057): scored by
code, so tested."""

from pathlib import Path
from types import ModuleType

import pytest

from app.analysis.reading import cases as cases_module
from app.analysis.reading.check import CheckedNeed, Reading

CASES_YAML = Path(__file__).resolve().parents[2] / "evals" / "analysis" / "cases.yaml"


@pytest.fixture(scope="module")
def cases() -> ModuleType:
    return cases_module


def reading(*needs: tuple[str, str, str], nature: str | None = None) -> Reading:
    """Needs as (kind, statement, quote)."""
    checked = tuple(CheckedNeed(k, s, (q,), None) for k, s, q in needs)  # type: ignore[arg-type]
    return Reading("fr", 0.0, 1, False, False, checked, nature, None)  # type: ignore[arg-type]


def test_the_cases_file_loads_with_the_owners_examples(cases: ModuleType) -> None:
    loaded = cases.load_cases(CASES_YAML)
    assert 10 <= len(loaded) <= 20
    ids = {c.id for c in loaded}
    assert {"filters-and-sms", "asana-three-limits", "drive-exists", "api-tokens-one-need"} <= ids
    assert all(c.text and c.channel in ("email", "intake", "comment", "inapp") for c in loaded)
    assert any(c.parent_title for c in loaded)  # a comment read under its work item


def test_two_needs_read_apart_pass_and_one_merged_need_fails(cases: ModuleType) -> None:
    case = next(c for c in cases.load_cases(CASES_YAML) if c.id == "filters-and-sms")
    apart = reading(
        ("feature", "Filtres par type de notification dans le résumé", "filtres par type de notification"),
        ("feature", "Notifications par SMS", "des notifs SMS en plus des mails"),
    )
    merged = reading(("feature", "Filtres et notifications par SMS", "des notifs SMS en plus des mails"))

    assert cases.score_case(case, apart).passed
    score = cases.score_case(case, merged)
    assert not score.passed
    assert (
        "need « filters » not found" in score.problems
    )  # the merged need mentions SMS: not the filters need


def test_matching_folds_accents_and_case_and_checks_the_kind(cases: ModuleType) -> None:
    expected = cases.ExpectedNeed("attachments", ("piece|joint", "asana"), "feature", ("drive",))
    assert cases.matches(expected, "feature", "Reprise des PIÈCES jointes à l'import Asana", [])
    assert not cases.matches(expected, "bug", "Reprise des pièces jointes à l'import Asana", [])
    assert not cases.matches(expected, "feature", "Pièces jointes Asana et Google Drive", [])


def test_a_how_to_reads_as_its_optional_need_or_as_a_question(cases: ModuleType) -> None:
    case = next(c for c in cases.load_cases(CASES_YAML) if c.id == "drive-exists")
    assert cases.score_case(case, reading(nature="question")).passed
    drive = reading(("feature", "Joindre un fichier Google Drive", "Google Drive"))
    assert cases.score_case(case, drive).passed
    assert not cases.score_case(case, reading(nature="praise")).passed
    assert cases.score_case(case, None).problems == ("no valid reading",)
    (drive,) = case.needs
    assert drive.optional and drive.resolutions == ("exists",) and drive.cites


def test_a_question_case_wants_no_need(cases: ModuleType) -> None:
    case = cases.Case("q", "test", "email", "Où est ma facture ?", (), nature="question")
    wrong = cases.score_case(case, reading(("feature", "Facture", "facture")))
    assert wrong.problems == ("1 need(s) read where none is expected",)


def test_a_resolution_is_one_of_the_vocabulary(cases: ModuleType) -> None:
    assert cases.parse_resolutions("defect|exists") == ("defect", "exists")
    with pytest.raises(ValueError):
        cases.parse_resolutions("limit")


def test_too_many_needs_fail_and_the_summary_counts_by_code(cases: ModuleType) -> None:
    loaded = cases.load_cases(CASES_YAML)
    sms = next(c for c in loaded if c.id == "sms-in-app")
    split = reading(
        ("feature", "Notifications par SMS", "notifs SMS"), ("feature", "SMS en plus des mails", "mails")
    )
    scored = [cases.score_case(sms, split), cases.score_case(sms, reading(("feature", "SMS", "notifs SMS")))]
    assert [s.passed for s in scored] == [False, True]
    assert cases.summary(scored, loaded) == {
        "cases": 2,
        "passed": 1,
        "needs_found": [2, 2],
        "pairs_separated": [0, 0],
        "no_need_cases_clean": [0, 0],
    }
