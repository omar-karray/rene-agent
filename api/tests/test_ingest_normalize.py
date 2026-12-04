"""Ingest normalisation (T3.2): one `feedback` row per channel payload, and the sender's account."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.connectors.mailpit import Mail
from app.connectors.plane import Comment, IntakeItem, WorkItem
from app.connectors.relay import Sender, relayed_html
from app.graphs.ingest_normalize import (
    AccountDirectory,
    InappDrop,
    content_hash,
    from_comment,
    from_drop,
    from_intake,
    from_mail,
    is_staff,
    named_account,
    staff_domain,
)

PARIS_WINTER = timezone(timedelta(hours=1))
WRITTEN = datetime(2026, 11, 2, 9, 30, tzinfo=PARIS_WINTER)  # when the customer wrote it
SEEDED = datetime(2026, 12, 3, 14, 0, tzinfo=UTC)  # when Plane stored it (cannot be backdated)
LEA = Sender(name="Léa Fontaine", email="lea.fontaine@varenne-logistique.test")
ACCOUNTS = AccountDirectory({"ACC-05": "varenne-logistique.test", "ACC-01": "hexalis.test"})


def _mail(sender: str = LEA.email, text: str = "Le Gantt ne s'exporte pas.\n") -> Mail:
    return Mail.model_validate(
        {
            "ID": "mp-1",
            "MessageID": "fb-0001@varenne-logistique.test",
            "From": {"Name": "Léa Fontaine", "Address": sender},
            "To": [{"Address": "support@cadenza.test"}],
            "Subject": "Export Gantt",
            "Date": WRITTEN.isoformat(),
            "Text": text,
            "Tags": [],
        }
    )


def _intake(html: str) -> IntakeItem:
    detail = WorkItem(
        id="wi-1",
        project="p",
        sequence_id=1,
        name="Export PDF du Gantt",
        description_html=html,
        created_at=SEEDED,
    )
    return IntakeItem(id="in-1", issue="wi-1", status=-2, issue_detail=detail, created_at=SEEDED)


def _comment(html: str) -> Comment:
    return Comment(id="c-1", issue="wi-9", comment_html=html, created_at=SEEDED)


def _drop(**overrides: object) -> InappDrop:
    drop = {
        "id": "FB-0042",
        "submitted_at": WRITTEN.isoformat(),
        "account": {"id": "ACC-05", "name": "Logistique Varenne"},
        "user": {"name": LEA.name, "email": LEA.email},
        "message": "Mode hors ligne svp",
    }
    return InappDrop.model_validate(drop | overrides)


# ── Account matching ────────────────────────────────────────────────────────────────────────────────


def test_a_sender_is_matched_to_the_account_of_their_domain() -> None:
    assert ACCOUNTS.match("lea.fontaine@varenne-logistique.test") == "ACC-05"
    assert ACCOUNTS.match("Someone.New@Hexalis.TEST") == "ACC-01"  # a colleague not in the canon, any case


def test_an_internal_author_never_gets_an_account() -> None:
    """A Cadenza sales rep relaying for a customer: the account they speak for is a claim, not a fact."""
    assert ACCOUNTS.match("julien.mercier@cadenza.test") is None


def test_an_unknown_or_malformed_sender_gets_no_account() -> None:
    assert ACCOUNTS.match("someone@gmail.test") is None
    assert ACCOUNTS.match("not-an-address") is None
    assert ACCOUNTS.match(None) is None


def test_the_in_app_widget_account_wins_when_we_know_it() -> None:
    """The widget knows who is logged in, in which account: better than guessing from a domain."""
    assert ACCOUNTS.match("julien.mercier@cadenza.test", known_account="ACC-01") == "ACC-01"
    assert ACCOUNTS.match(LEA.email, known_account="ACC-99") == "ACC-05"  # unknown id: by domain


# ── E-mail ──────────────────────────────────────────────────────────────────────────────────────────


def test_mail_is_keyed_by_message_id_and_dated_by_its_date_header() -> None:
    row = from_mail(_mail(), ACCOUNTS)

    assert (row.channel, row.source_ref) == ("email", "fb-0001@varenne-logistique.test")
    assert row.received_at == WRITTEN
    assert row.author == "Léa Fontaine <lea.fontaine@varenne-logistique.test>"
    assert row.account_id == "ACC-05"


def test_mail_text_is_the_subject_then_the_body() -> None:
    assert from_mail(_mail(), ACCOUNTS).raw_text == "Export Gantt\n\nLe Gantt ne s'exporte pas."


# ── Plane intake ────────────────────────────────────────────────────────────────────────────────────


def test_intake_takes_sender_and_date_from_the_relay_line_not_from_plane() -> None:
    row = from_intake(_intake(relayed_html(LEA, WRITTEN, "Il nous faut un export PDF.")), ACCOUNTS)

    assert (row.channel, row.source_ref) == ("intake", "in-1")
    assert row.received_at == WRITTEN  # not SEEDED: Plane cannot keep the customer's date
    assert row.author == "Léa Fontaine <lea.fontaine@varenne-logistique.test>"
    assert row.account_id == "ACC-05"
    assert row.raw_text == "Export PDF du Gantt\n\nIl nous faut un export PDF."


def test_intake_written_in_plane_by_the_team_is_kept_with_plane_date_and_no_author() -> None:
    """The intake queue is feedback by definition, whoever typed it; only the sender is unknown."""
    row = from_intake(_intake("<p>Appel client : besoin d'un export PDF.</p>"), ACCOUNTS)

    assert (row.received_at, row.author, row.account_id) == (SEEDED, None, None)
    assert row.raw_text.endswith("Appel client : besoin d'un export PDF.")


# ── Plane comments ──────────────────────────────────────────────────────────────────────────────────


def test_relayed_comment_is_a_customer_voice() -> None:
    row = from_comment(_comment(relayed_html(LEA, WRITTEN, "Toujours bloquant chez nous.")), ACCOUNTS)

    assert row is not None
    assert (row.channel, row.source_ref, row.received_at) == ("comment", "c-1", WRITTEN)
    assert (row.account_id, row.raw_text) == ("ACC-05", "Toujours bloquant chez nous.")


def test_comment_without_relay_line_is_the_team_talking_and_is_skipped() -> None:
    assert from_comment(_comment("<p>Je regarde ça demain.</p>"), ACCOUNTS) is None


# ── In-app drops ────────────────────────────────────────────────────────────────────────────────────


def test_drop_is_keyed_by_its_id_and_dated_when_submitted() -> None:
    row = from_drop(_drop(), ACCOUNTS)

    assert (row.channel, row.source_ref, row.received_at) == ("inapp", "FB-0042", WRITTEN)
    assert (row.account_id, row.raw_text) == ("ACC-05", "Mode hors ligne svp")


def test_drop_needs_an_aware_date() -> None:
    with pytest.raises(ValidationError):
        _drop(submitted_at="2026-11-02T09:30:00")


# ── Dedupe hash ─────────────────────────────────────────────────────────────────────────────────────


def test_same_author_same_words_hash_alike_across_channels() -> None:
    """A mail relayed into Plane by support: same sender, same body, other subject and spacing."""
    mail = from_mail(_mail(text="Le Gantt ne\ns'exporte pas."), ACCOUNTS)
    ticket = from_intake(_intake(relayed_html(LEA, WRITTEN, "le gantt ne s'exporte pas.")), ACCOUNTS)

    assert mail.content_hash == ticket.content_hash


def test_hash_tells_authors_apart() -> None:
    assert content_hash("a@x.test", "+1") != content_hash("b@x.test", "+1")
    assert content_hash(None, "+1") == content_hash(None, "  +1 ")


def test_the_raw_payload_is_kept_for_the_archive_but_not_written_to_the_row() -> None:
    row = from_drop(_drop(), ACCOUNTS)

    assert row.raw["message"] == "Mode hors ligne svp"
    assert "raw" not in row.model_dump()


# ── Relayed by Cadenza staff: the account a sales e-mail speaks for (TT.3, ADR-040) ─────────────────

NAMES = {"ACC-01": "Groupe Hexalis", "ACC-05": "Varenne Logistique", "ACC-12": "Plume et Pixel"}


@pytest.mark.parametrize(
    "text",
    [
        "Je sors d'un échange avec Claire Vasseur, la directrice PMO de Groupe Hexalis.",
        "le compte GROUPE HEXALIS veut Teams",  # any case
        "chez Groupe\nHexalis, tout passe par Teams",  # a line break inside the name
        "la demande de « Groupe Hexalis » est urgente",  # between guillemets
        "le renouvellement de l\u2019offre de Groupe Hexalis.",  # typographic apostrophe nearby
    ],
)
def test_a_staff_text_naming_exactly_one_account_speaks_for_it(text: str) -> None:
    assert named_account(text, NAMES) == "ACC-01"


def test_accents_and_case_do_not_hide_a_name() -> None:
    assert named_account("rendez-vous chez varenne logistique demain", NAMES) == "ACC-05"
    assert named_account("PLUME ET PIXEL demande un export", NAMES) == "ACC-12"


@pytest.mark.parametrize(
    "text",
    [
        # a short name is not the account's name: unlinked
        "Hexalis : intégration Teams, à passer en priorité",
        "Un client grand compte demande Teams.",  # no account named
        "Groupe Hexalis et Varenne Logistique demandent la même chose.",  # two accounts: not one voice
        "le Groupe Hexalisation du marché",  # part of another word
    ],
)
def test_no_name_or_several_names_link_nothing(text: str) -> None:
    assert named_account(text, NAMES) is None


def test_staff_are_the_addresses_of_the_support_inbox_domain() -> None:
    domain = staff_domain("support@cadenza.test")
    assert domain == "cadenza.test"
    assert is_staff("Julien Mercier <julien.mercier@cadenza.test>", domain)
    assert is_staff("JULIEN.MERCIER@Cadenza.TEST", domain)
    assert not is_staff("Claire Vasseur <claire.vasseur@hexalis.test>", domain)
    assert not is_staff("Someone <someone@notcadenza.test>", domain)  # a domain that only ends the same way
    assert not is_staff(None, domain)
