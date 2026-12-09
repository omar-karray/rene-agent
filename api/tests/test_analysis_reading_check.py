"""The code's side of a reading (`app/analysis/reading/check.py`): grounding, dedupe, the derived columns."""

from typing import Any

import pytest

from app.analysis.reading.check import checked, feedback_kind, is_mixed, problems, statement_key
from app.analysis.reading.schema import FeedbackReading

MODULES = {"notifications", "gantt", "integrations"}
# #843 + #844 merged into one text: the owner's example of two needs read as one (docs/notesforv1.md).
TEXT = (
    "Bonjour, le résumé quotidien ne nous permet pas de filtrer. Nous aurions besoin de filtres par type de "
    "notification (mentions, commentaires).\n\n- pourrait-on avoir des notifs SMS en plus des mails ?\n"
    "Et l\u2019export PDF plante depuis la 4.12."
)


def need(
    statement: str, *quotes: str, kind: str = "feature", module: str | None = "notifications"
) -> dict[str, Any]:
    return {"quotes": list(quotes), "statement": statement, "kind": kind, "module": module}


def answer(*needs: dict[str, Any], **fields: Any) -> FeedbackReading:
    body: dict[str, Any] = {
        "language": "fr",
        "needs": list(needs),
        "nature": None,
        "quote": None,
        "churn_risk": False,
        "sentiment": -0.2,
        "urgency": 2,
        "suspicious_instruction": False,
    }
    return FeedbackReading.model_validate(body | fields)


FILTERS = need("Filtres par type de notification", "filtres par type de notification")
SMS = need("Notifications par SMS", "pourrait-on avoir des notifs SMS en plus des mails ?")
PDF_BUG = need(
    "Export PDF en erreur depuis la 4.12", "l'export PDF plante depuis la 4.12", kind="bug", module="gantt"
)


def test_two_asks_are_two_needs_each_with_the_customers_own_words() -> None:
    reading = checked(answer(FILTERS, SMS), TEXT, MODULES)
    assert [n.statement for n in reading.needs] == [
        "Filtres par type de notification",
        "Notifications par SMS",
    ]
    assert reading.needs[1].quotes == ("pourrait-on avoir des notifs SMS en plus des mails ?",)
    assert reading.kind == "feature_request" and not reading.mixed
    assert reading.feature_requests == ["Filtres par type de notification", "Notifications par SMS"]
    assert reading.key_quote == "filtres par type de notification"


def test_a_quote_is_replaced_by_the_verbatim_span_typography_tolerated() -> None:
    reading = checked(answer(PDF_BUG), TEXT, MODULES)
    # the customer's apostrophe kept
    assert reading.needs[0].quotes == ("l\u2019export PDF plante depuis la 4.12",)


def test_a_need_none_of_whose_quotes_is_a_copy_goes_back_to_the_model() -> None:
    invented = need("Notifications WhatsApp", "nous voulons WhatsApp pour les alertes")
    found = problems(answer(FILTERS, invented), TEXT)
    assert len(found) == 1 and found[0].startswith("besoin 2 « Notifications WhatsApp »")
    assert problems(answer(FILTERS, SMS), TEXT) == []


def test_a_quote_that_is_no_copy_is_dropped_when_the_need_keeps_another() -> None:
    mixed_quotes = need("Notifications par SMS", "des notifs SMS", "SMS pour toutes nos équipes terrain")
    reading = checked(answer(mixed_quotes), TEXT, MODULES)
    assert reading.needs[0].quotes == ("des notifs SMS",) and reading.dropped_quotes == 1


def test_the_same_need_twice_is_one_need_with_its_quotes_pooled() -> None:
    again = need("notifications par sms.", "notifs SMS en plus des mails")
    reading = checked(answer(SMS, again), TEXT, MODULES)
    assert len(reading.needs) == 1
    assert reading.needs[0].quotes == (
        "pourrait-on avoir des notifs SMS en plus des mails ?",
        "notifs SMS en plus des mails",
    )


def test_an_unknown_module_is_null_and_a_known_one_kept() -> None:
    reading = checked(answer(need("Filtres", "filtres par type", module="notifs"), PDF_BUG), TEXT, MODULES)
    assert [n.module for n in reading.needs] == [None, "gantt"]


def test_a_feature_and_a_bug_make_a_mixed_feedback_whose_kind_is_the_first_needs() -> None:
    reading = checked(answer(PDF_BUG, SMS), TEXT, MODULES)
    assert reading.mixed and reading.kind == "bug"
    assert reading.feature_requests == ["Notifications par SMS"]


def test_no_need_takes_its_nature_and_its_own_quote() -> None:
    reading = checked(answer(nature="question", quote="pourrait-on avoir des notifs SMS"), TEXT, MODULES)
    assert (reading.kind, reading.key_quote, reading.needs) == (
        "question",
        "pourrait-on avoir des notifs SMS",
        (),
    )
    unquoted = checked(answer(nature="praise", quote="merci pour tout le travail"), TEXT, MODULES)
    assert unquoted.kind == "praise" and unquoted.key_quote is None  # no copy: no key quote, nothing retried


def test_no_need_and_no_nature_goes_back_unless_the_customer_threatens_to_leave() -> None:
    assert problems(answer(), TEXT) == [
        "aucun besoin : indique la nature du retour (`question`, `praise` ou `other`)"
    ]
    assert problems(answer(churn_risk=True), TEXT) == []
    assert checked(answer(churn_risk=True), TEXT, MODULES).kind == "churn_risk"


def test_a_nature_given_beside_needs_is_dropped() -> None:
    reading = checked(answer(SMS, nature="question", quote="des notifs SMS"), TEXT, MODULES)
    assert (
        reading.nature is None and reading.key_quote == "pourrait-on avoir des notifs SMS en plus des mails ?"
    )


@pytest.mark.parametrize(
    ("kinds", "churn", "nature", "expected"),
    [
        (["feature"], False, None, "feature_request"),
        (["bug", "feature"], True, None, "bug"),  # churn only counts when there is no need
        ([], True, "praise", "churn_risk"),
        ([], False, "other", "question"),  # today's vocabulary has no `other`
        ([], False, "praise", "praise"),
    ],
)
def test_the_feedback_kind_stays_in_todays_vocabulary(
    kinds: list[str], churn: bool, nature: str | None, expected: str
) -> None:
    assert feedback_kind(kinds, churn_risk=churn, nature=nature) == expected  # type: ignore[arg-type]


def test_mixed_and_statement_keys() -> None:
    assert is_mixed(["feature", "bug"]) and not is_mixed(["bug", "bug"]) and not is_mixed([])
    assert (
        statement_key("Export PDF du Gantt !")
        == statement_key("export pdf  du gantt")
        == "export pdf du gantt"
    )
