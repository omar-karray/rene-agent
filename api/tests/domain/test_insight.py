"""`FeedbackInsight` schema and the code check that grounds `key_quote` in the customer text (rules 2, 5)."""

from typing import Any, get_args

import pytest
from pydantic import ValidationError

from app.analysis.reading.check import grounded
from app.domain.insight import FeedbackInsight, ground_quote, locate_quote, snap_quote
from app.domain.vocabulary import FEEDBACK_KINDS

TEXT = (
    "Bonjour,\n\nDepuis la mise à jour 4.12, les  téléphones Android ne reçoivent plus\n"
    "aucune notification push. L\u2019équipe terrain rate des interventions.\n"
    "Bilan : le comité attend le « Gantt complet » en PDF !"
)


def insight(**overrides: Any) -> dict[str, Any]:
    return {
        "language": "fr",
        "key_quote": "les téléphones Android ne reçoivent plus aucune notification push",
        "kind": "bug",
        "sentiment": -0.6,
        "urgency": 3,
        "feature_requests": [],
        "suspicious_instruction": False,
        **overrides,
    }


# ── schema ───────────────────────────────────────────────────────────────────────


def test_a_valid_insight_parses() -> None:
    parsed = FeedbackInsight.model_validate(insight())

    assert (parsed.kind, parsed.urgency, parsed.sentiment) == ("bug", 3, -0.6)


def test_kind_is_the_shared_vocabulary() -> None:
    assert get_args(FeedbackInsight.model_fields["kind"].annotation) == FEEDBACK_KINDS


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "complaint"},
        {"sentiment": 1.5},
        {"sentiment": -1.01},
        {"urgency": 0},
        {"urgency": 4},
        {"language": "français"},
        {"key_quote": "court"},
        {"feature_requests": ["x" * 200]},
        {"feature_requests": ["a b c"] * 6},
    ],
)
def test_out_of_range_values_are_invalid(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        FeedbackInsight.model_validate(insight(**overrides))


def test_every_field_is_required_so_the_model_cannot_skip_one() -> None:
    schema = FeedbackInsight.model_json_schema()

    assert set(schema["required"]) == set(FeedbackInsight.model_fields)
    assert all(field.get("description") for field in schema["properties"].values())


# ── the quote is located in the text by code ──────────────────────────────────────


def test_an_exact_quote_is_found() -> None:
    assert locate_quote("L\u2019équipe terrain rate des interventions", TEXT) == (
        "L\u2019équipe terrain rate des interventions"
    )


@pytest.mark.parametrize(
    "quote",
    [
        "les téléphones Android ne reçoivent plus aucune notification push",  # source: double space, newline
        "L'équipe terrain rate des interventions",  # straight apostrophe for the typographic one
        "« depuis la mise à jour 4.12 »",  # wrapped in quotes, case changed
        "Depuis la mise à jour 4.12, les téléphones Android…",  # trailing ellipsis
        "Bilan: le comité attend",  # French space before a colon dropped by the copy
        "le «\u00a0Gantt complet\u00a0» en PDF !",  # spaces inside guillemets and before "!" kept
        'le "Gantt complet" en PDF!',  # ... or dropped
    ],
)
def test_harmless_differences_still_locate_the_verbatim_span(quote: str) -> None:
    span = locate_quote(quote, TEXT)

    assert span is not None
    assert span in TEXT  # what we store is the customer's own characters, not the model's


@pytest.mark.parametrize(
    "quote",
    [
        "les notifications Android ne marchent plus",  # paraphrase
        "Depuis la mise à jour … notification push",  # elided middle
        "…",
        "",
    ],
)
def test_a_quote_that_is_not_in_the_text_is_not_found(quote: str) -> None:
    assert locate_quote(quote, TEXT) is None


def test_grounding_replaces_the_quote_with_the_verbatim_span() -> None:
    parsed = FeedbackInsight.model_validate(insight(key_quote="L'équipe terrain rate des interventions"))

    grounded = ground_quote(parsed, TEXT)

    assert grounded.key_quote == "L\u2019équipe terrain rate des interventions"
    assert grounded.model_dump(exclude={"key_quote"}) == parsed.model_dump(exclude={"key_quote"})


def test_grounding_a_paraphrase_fails_with_a_message_the_model_can_act_on() -> None:
    parsed = FeedbackInsight.model_validate(insight(key_quote="les notifications ne marchent plus"))

    with pytest.raises(ValueError, match="mot pour mot") as error:
        ground_quote(parsed, TEXT)
    assert "les notifications ne marchent plus" in str(error.value)


# ── list markers are layout, like line breaks (feedback 609 = FB-0309) ─────────────────────────────

LIST = (
    "Constaté :\n"
    "- des événements de tâche n'arrivent jamais sur notre adresse de réception ;\n"
    "- d'autres arrivent avec plusieurs heures de retard.\n\n"
    "Pour reproduire :\n"
    "1. ouvrir la tâche\n"
    "2) changer le statut\n"
    "  • rien ne part\n"
    "La synchro - celle des sinistres - casse."
)


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        (  # the answer the model gave twice for FB-0309: two bullet lines, the dashes dropped
            "des événements de tâche n'arrivent jamais sur notre adresse de réception ;\n"
            "d'autres arrivent avec plusieurs heures de retard.",
            "des événements de tâche n'arrivent jamais sur notre adresse de réception ;\n"
            "- d'autres arrivent avec plusieurs heures de retard",  # the final "." trimmed like any quote's
        ),
        (
            "- d'autres arrivent avec plusieurs heures de retard",
            "d'autres arrivent avec plusieurs heures de retard",
        ),
        ("ouvrir la tâche changer le statut", "ouvrir la tâche\n2) changer le statut"),
        ("changer le statut rien ne part", "changer le statut\n  • rien ne part"),
    ],
)
def test_a_copy_that_drops_or_keeps_list_markers_is_still_a_copy(quote: str, expected: str) -> None:
    assert locate_quote(quote, LIST) == expected  # the span is the customer's characters, markers included


# ── Markdown emphasis is markup: a copy drops it (a generated feedback, read invalid twice) ────────────

BOLD = "nous aurions besoin de pouvoir l'activer ou le désactiver **par projet**. Merci, __vraiment__ !"


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        (
            "nous aurions besoin de pouvoir l'activer ou le désactiver par projet",
            "nous aurions besoin de pouvoir l'activer ou le désactiver **par projet",
        ),
        ("le désactiver **par projet**", "le désactiver **par projet"),  # kept by the model: still a copy
        ("par projet. Merci, vraiment !", "par projet**. Merci, __vraiment__ !"),
    ],
)
def test_a_copy_that_drops_markdown_emphasis_is_still_a_copy(quote: str, expected: str) -> None:
    assert locate_quote(quote, BOLD) == expected


def test_a_lone_star_or_underscore_stays_content() -> None:
    assert locate_quote("version 2 disponible", "version*2 disponible") is None
    assert locate_quote("le fichier export final", "le fichier export_final") is None


@pytest.mark.parametrize(
    "quote",
    [
        "La synchro celle des sinistres casse",  # a dash inside a sentence is content, not layout
        "des événements n'arrivent jamais sur notre adresse",  # a word dropped is still not a copy
    ],
)
def test_list_markers_are_layout_only_at_the_start_of_a_line(quote: str) -> None:
    assert locate_quote(quote, LIST) is None


# L3.5: a near-copy whose spelling the model corrected (measured on FB-467) snaps back to the customer's
# words.
SLOPPY = (
    "Chaque semaine on perd des changement dans le planning partagé, et personne ne sait qui a modifié quoi."
)


def test_a_quote_whose_spelling_the_model_corrected_snaps_to_the_customers_words() -> None:
    quote = "on perd du changement dans le planning partagé"
    assert locate_quote(quote, SLOPPY) is None  # the strict copy refuses it
    assert snap_quote(quote, SLOPPY) == "on perd des changement dans le planning partagé"


def test_a_snapped_quote_keeps_the_customers_characters_and_drops_the_trailing_point() -> None:
    quote = "« Personne ne sait qui a modifie quoi. »"  # accent dropped by the model
    assert snap_quote(quote, SLOPPY) == "personne ne sait qui a modifié quoi"


@pytest.mark.parametrize(
    "quote",
    [
        "on perd du changement",  # too short to snap: four words match too easily
        "on perd des modifications dans le planning commun",  # two words of eight changed: a paraphrase
        "les changements disparaissent du planning partagé chaque semaine",  # reworded
        "on perd des changement dans le planning partagé",  # an exact copy is locate_quote's, not a snap
    ],
)
def test_a_paraphrase_a_short_quote_or_an_exact_copy_does_not_snap(quote: str) -> None:
    assert snap_quote(quote, SLOPPY) is None


def test_the_reading_check_keeps_a_snapped_quote_as_evidence() -> None:
    assert grounded("on perd du changement dans le planning partagé", SLOPPY) == (
        "on perd des changement dans le planning partagé"
    )
