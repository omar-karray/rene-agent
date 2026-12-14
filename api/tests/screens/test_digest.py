"""The digest mail (T8.3, `app/screens/digest.py`) and its SMTP sender (`connectors/smtp.py`): rendering,
headers, the recipient guard, and the proof that ingest never reads the digest back as feedback. Offline."""

import smtplib
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from email.utils import getaddresses, parsedate_to_datetime
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

import pytest

from app.connectors.mailpit import support_query
from app.connectors.smtp import SmtpError, SmtpSender
from app.core.settings import Settings
from app.domain.news import Arrival, BugFacts, LastRuns, ThemeFacts, build_news
from app.screens.digest import Links, check_recipient, day, message, render

PARIS = ZoneInfo("Europe/Paris")
AT = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)
SINCE = AT - timedelta(days=7)
LINKS = Links.under("http://copilot.localhost/")
EMPTY_RUNS = LastRuns(
    analysis=None,
    themes=0,
    requests=0,
    bugs=0,
    prioritize=None,
    ranked=0,
    stories={"draft": 0, "approved": 0, "pushed": 0, "set_aside": 0},
)


def news(**overrides: Any) -> Any:
    items = [
        Arrival(
            feedback_id=1,
            channel="intake",
            account_id="ACC-01",
            account_name="Un",
            segment="smb",
            received_at=AT,
            suspicious=False,
        )
    ]
    themes = [
        ThemeFacts(
            theme_id=1,
            label="Gantt & PDF",
            request_id=1,
            dates=(AT - timedelta(days=30), AT),
            recent=23,
            previous=9,
            spike=True,
        )
    ]
    bugs = [
        BugFacts(
            request_id=2,
            title="Push Android",
            theme_id=None,
            severity="S1",
            accounts=6,
            report_dates=(datetime(2026, 11, 12, 23, 30, tzinfo=UTC), AT),
        )
    ]
    args: dict[str, Any] = {
        "items": items,
        "themes": themes,
        "bugs": bugs,
        "last_runs": EMPTY_RUNS,
    } | overrides
    return build_news(args["items"], args["themes"], args["bugs"], args["last_runs"], since=SINCE, at=AT)


def test_the_text_says_what_home_says() -> None:
    digest = render(news(), LINKS, PARIS)

    assert digest.subject == "René · depuis le 27 nov. 2026 : 1 retour, 0 nouveau thème, 1 bug S1/S2"
    assert "Depuis votre dernière visite, du 27 nov. 2026 au 4 déc. 2026" in digest.text
    assert "- 1 nouveau retour (Ticket Plane 1), de 1 compte." in digest.text
    assert "- Gantt & PDF : 23 retours ces 14 derniers jours, contre 9 avant" in digest.text
    # first report on 12 Nov 23:30 UTC is 13 Nov in Paris: dates are the PO's
    assert "- [S1] Push Android : 6 comptes touchés, premier signalement le 13 nov. 2026" in digest.text
    assert "- Aucun nouveau thème." in digest.text
    assert "Aucune analyse pour l'instant." in digest.text
    # TU.7: each page at its own address, no redirect on the way
    assert "Analyse : http://copilot.localhost/analyse" in digest.text
    assert "Demandes : http://copilot.localhost/demandes" in digest.text
    assert "Priorisation : http://copilot.localhost/priorisation" in digest.text
    assert "Bugs S1 et S2 : http://copilot.localhost/priorisation?tab=bugs" in digest.text
    assert "User stories : http://copilot.localhost/stories" in digest.text
    assert "/insights" not in digest.text and "/themes" not in digest.text


def test_the_html_escapes_titles() -> None:
    html = render(news(), LINKS, PARIS).html

    assert "Gantt &amp; PDF" in html and "Gantt & PDF" not in html


def test_the_subject_holds_no_generated_text() -> None:
    hostile = ThemeFacts(
        theme_id=9,
        label="Nouveau\r\nBcc: tous@example.com",
        request_id=None,
        dates=(AT,),
        recent=1,
        previous=0,
        spike=False,
    )
    digest = render(news(themes=[hostile]), LINKS, PARIS)

    assert "Bcc" not in digest.subject and "\n" not in digest.subject
    assert digest.subject.endswith("1 nouveau thème, 1 bug S1/S2")


def test_the_message_is_text_with_an_html_alternative_dated_on_the_demo_clock() -> None:
    mail = message(render(news(), LINKS, PARIS), sender="copilot@cadenza.test", to="po@cadenza.test", at=AT)

    assert mail.get_content_type() == "multipart/alternative"
    assert [p.get_content_type() for p in mail.iter_parts()] == ["text/plain", "text/html"]
    assert parsedate_to_datetime(mail["Date"]) == AT
    assert mail["From"] == "René <copilot@cadenza.test>"
    assert mail["Message-ID"].endswith("@cadenza.test>")


def test_a_day_is_written_in_french_in_the_pos_time_zone() -> None:
    assert day(datetime(2026, 2, 28, 23, 30, tzinfo=UTC), PARIS) == "1 mars 2026"


@pytest.mark.parametrize("to", ["po@cadenza.test", "Camille.Moreau@cadenza.test"])
def test_a_fictional_address_is_accepted(to: str) -> None:
    check_recipient(to, "support@cadenza.test")


@pytest.mark.parametrize(
    "to", ["support@cadenza.test", "SUPPORT@cadenza.test", "po@cadenza.fr", "po@gmail.com", "nobody"]
)
def test_the_support_inbox_and_real_domains_are_refused(to: str) -> None:
    with pytest.raises(ValueError):
        check_recipient(to, "support@cadenza.test")


# ── Ingest never reads the digest ───────────────────────────────────────────────────────────────────


def mailpit_matches(query: str, mail: EmailMessage, tags: tuple[str, ...] = ()) -> bool:
    """Mailpit's search on the two terms ingest uses: `to:` (an address contains the value) and `-tag:`."""
    recipients = [a.lower() for _, a in getaddresses(mail.get_all("To", []) + mail.get_all("Cc", []))]
    for term in query.split():
        if term.startswith("to:") and not any(term[3:].lower() in r for r in recipients):
            return False
        if term.startswith("-tag:") and term[5:] in tags:
            return False
    return True


def test_ingest_never_reads_the_digest_back() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    query = support_query(settings.support_inbox)  # what `ingest/graph.py` searches Mailpit with
    digest = message(render(news(), LINKS, PARIS), sender=settings.digest_from, to=settings.digest_to, at=AT)
    customer = EmailMessage()
    customer["To"] = settings.support_inbox  # a seeded customer mail: the positive control

    assert mailpit_matches(query, customer)
    assert not mailpit_matches(query, digest)
    assert digest["Cc"] is None and digest["Bcc"] is None


# ── SMTP sender ─────────────────────────────────────────────────────────────────────────────────────


class FakeSmtpServer:
    sent: ClassVar[list[EmailMessage]] = []
    refuse: ClassVar[bool] = False

    def __init__(self, host: str, port: int, timeout: float) -> None:
        if self.refuse:
            raise ConnectionRefusedError(61, "Connection refused")
        self.address = (host, port)

    def __enter__(self) -> "FakeSmtpServer":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def send_message(self, message: EmailMessage) -> None:
        self.sent.append(message)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_the_sender_delivers_through_smtplib(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSmtpServer.sent, FakeSmtpServer.refuse = [], False
    monkeypatch.setattr(smtplib, "SMTP", FakeSmtpServer)
    mail = EmailMessage()

    await SmtpSender("mailpit", 1025).send(mail)

    assert FakeSmtpServer.sent == [mail]


@pytest.mark.anyio
async def test_the_sender_wraps_a_refused_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSmtpServer.refuse = True
    monkeypatch.setattr(smtplib, "SMTP", FakeSmtpServer)

    with pytest.raises(SmtpError, match="mailpit:1025"):
        await SmtpSender("mailpit", 1025).send(EmailMessage())
