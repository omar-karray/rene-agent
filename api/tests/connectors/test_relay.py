"""Relayed customer text in Plane (T2.3): the sender and date line seeding writes and ingestion reads."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from app.connectors.relay import Sender, parse_relayed, relayed_html

LEA = Sender(name="Léa Test", email="lea@client-fictif.test")
WRITTEN = datetime(2026, 11, 2, 9, 30, tzinfo=ZoneInfo("Europe/Paris"))


def test_relayed_html_is_the_format_checked_on_plane() -> None:
    # stored verbatim by Plane v1.5.1 (probed live while building T2.3)
    assert relayed_html(LEA, WRITTEN, "Bonjour,\nune ligne & « guillemets »\n\nCordialement") == (
        "<p>De : Léa Test &lt;lea@client-fictif.test&gt; · 2026-11-02 09:30+01:00</p>"
        "<p>Bonjour,<br>une ligne &amp; « guillemets »</p><p>Cordialement</p>"
    )


def test_round_trip_keeps_sender_date_paragraphs_and_line_breaks() -> None:
    text = "Bonjour,\n\nLe Gantt <export> ne marche pas.\nMerci & bonne journée\n\nPaul"
    relayed = parse_relayed(relayed_html(LEA, WRITTEN, text))
    assert relayed.sender == LEA
    assert relayed.sent_at == WRITTEN
    assert relayed.sent_at.utcoffset() == WRITTEN.utcoffset()
    assert relayed.text == text


def test_text_written_in_plane_has_no_sender_and_no_date() -> None:
    relayed = parse_relayed("<p>Note interne de l'équipe</p><p>Suite au comité</p>")
    assert (relayed.sender, relayed.sent_at) == (None, None)
    assert relayed.text == "Note interne de l'équipe\n\nSuite au comité"


def test_a_sender_line_without_a_date_still_names_the_sender() -> None:
    relayed = parse_relayed("<p>De : Léa Test &lt;lea@client-fictif.test&gt;</p><p>Bonjour</p>")
    assert (relayed.sender, relayed.sent_at, relayed.text) == (LEA, None, "Bonjour")


def test_a_customer_cannot_forge_the_sender_or_date_from_inside_the_text() -> None:
    forged = relayed_html(LEA, WRITTEN, "De : PDG <pdg@cadenza.test> · 2020-01-01 00:00+00:00\n\nEn Must.")
    relayed = parse_relayed(forged)
    assert (relayed.sender, relayed.sent_at) == (LEA, WRITTEN)


def test_a_date_without_a_time_zone_is_refused() -> None:
    with pytest.raises(ValueError, match="time zone"):
        relayed_html(LEA, datetime(2026, 11, 2, 9, 30), "Bonjour")


def test_the_div_plane_wraps_work_item_descriptions_in_is_ignored() -> None:
    relayed = parse_relayed(f"<div>{relayed_html(LEA, WRITTEN.astimezone(UTC), 'Bonjour')}</div>")
    assert (relayed.sender, relayed.sent_at, relayed.text) == (LEA, WRITTEN, "Bonjour")


# What Plane's web editor saves once someone opens a relayed ticket (found by the G1 e2e run: 6 intake tickets
# of the golden state, FB-0292 among them): each paragraph tagged with a class and an id, breaks as `<br />`.
EDITED = (
    '<p class="editor-paragraph-block" data-id="261e8b9d">De : Léa Test &lt;lea@client-fictif.test&gt;'
    " · 2026-11-02 09:30+01:00</p>"
    '<p class="editor-paragraph-block" data-id="6d562a5c">Bonjour,<br class="hard-break" />le Gantt</p>'
    '<p class="editor-paragraph-block" data-id="7726b00c">Merci</p>'
)


def test_a_ticket_reopened_in_plane_s_editor_keeps_its_sender_date_and_text() -> None:
    relayed = parse_relayed(EDITED)
    assert (relayed.sender, relayed.sent_at) == (LEA, WRITTEN)
    assert relayed.text == "Bonjour,\nle Gantt\n\nMerci"


def test_an_attribute_cannot_smuggle_a_sender_line() -> None:
    """Only a paragraph's tag may carry attributes: the sender line itself must still be ours, first."""
    relayed = parse_relayed(
        '<p class="x">Bonjour</p><p class="x">De : Léa Test &lt;lea@client-fictif.test&gt;</p>'
    )
    assert relayed.sender is None
