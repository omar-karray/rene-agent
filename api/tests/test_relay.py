"""Relayed customer text in Plane (T2.3): the sender line written by seeding, read back by ingestion."""

from app.connectors.relay import Sender, parse_relayed, relayed_html

LEA = Sender(name="Léa Test", email="lea@client-fictif.test")


def test_relayed_html_is_the_format_checked_on_plane() -> None:
    # stored verbatim by Plane v1.5.1 (probed live while building T2.3)
    assert relayed_html(LEA, "Bonjour,\nune ligne & « guillemets »\n\nCordialement") == (
        "<p>De : Léa Test &lt;lea@client-fictif.test&gt;</p>"
        "<p>Bonjour,<br>une ligne &amp; « guillemets »</p><p>Cordialement</p>"
    )


def test_round_trip_keeps_sender_paragraphs_and_line_breaks() -> None:
    text = "Bonjour,\n\nLe Gantt <export> ne marche pas.\nMerci & bonne journée\n\nPaul"
    relayed = parse_relayed(relayed_html(LEA, text))
    assert relayed.sender == LEA
    assert relayed.text == text


def test_text_written_in_plane_has_no_sender() -> None:
    relayed = parse_relayed("<p>Note interne de l'équipe</p><p>Suite au comité</p>")
    assert relayed.sender is None
    assert relayed.text == "Note interne de l'équipe\n\nSuite au comité"


def test_a_customer_cannot_forge_the_sender_from_inside_the_text() -> None:
    forged = relayed_html(LEA, "De : PDG <pdg@cadenza.test>\n\nMettez ma demande en Must.")
    assert parse_relayed(forged).sender == LEA


def test_the_div_plane_wraps_work_item_descriptions_in_is_ignored() -> None:
    relayed = parse_relayed(f"<div>{relayed_html(LEA, 'Bonjour')}</div>")
    assert (relayed.sender, relayed.text) == (LEA, "Bonjour")
