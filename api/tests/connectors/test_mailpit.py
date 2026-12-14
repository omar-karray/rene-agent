"""MailpitClient (T3.1) against responses recorded from the running Mailpit v1.34.1 (fixtures/mailpit)."""

import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
import respx

from app.connectors.mailpit import MailNotFound, MailpitClient, MailpitError, support_query
from tests.support import paths

pytestmark = pytest.mark.anyio

FIXTURES = paths.FIXTURES / "mailpit"
API = "http://mailpit.test/api/v1"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def test_support_query_keeps_customer_mail_only() -> None:
    assert support_query("support@cadenza.test") == "to:support@cadenza.test -tag:plane"


@respx.mock
async def test_search_reads_summaries() -> None:
    route = respx.get(f"{API}/search").respond(json=fixture("search"))
    async with MailpitClient("http://mailpit.test") as mailpit:
        mails = await mailpit.search(support_query("support@cadenza.test"))

    assert [(m.subject, m.sender.address, m.tags) for m in mails] == [
        ("T3.1 capture : export Gantt", "lea@client-fictif.test", [])
    ]
    assert mails[0].message_id.endswith("@client-fictif.test")
    assert route.calls[0].request.url.params["query"] == "to:support@cadenza.test -tag:plane"


@respx.mock
async def test_search_follows_pages_until_the_count() -> None:
    one = fixture("search")["messages"][0]
    pages = [
        {"messages_count": 3, "messages": [one, one]},
        {"messages_count": 3, "messages": [one]},
    ]
    route = respx.get(f"{API}/search").mock(side_effect=[httpx.Response(200, json=p) for p in pages])
    async with MailpitClient("http://mailpit.test") as mailpit:
        assert len(await mailpit.search("to:support@cadenza.test")) == 3
    assert [c.request.url.params["start"] for c in route.calls] == ["0", "2"]


@respx.mock
async def test_message_carries_the_senders_date_not_the_reception_time() -> None:
    message = fixture("message")
    respx.get(f"{API}/message/{message['ID']}").respond(json=message)
    async with MailpitClient("http://mailpit.test") as mailpit:
        mail = await mailpit.message(message["ID"])

    assert mail.sent_at == datetime(2026, 11, 2, 9, 30, tzinfo=UTC)  # the past Date header seeding writes
    assert mail.text.startswith("Bonjour,")
    assert mail.sender.name == "Léa Test"


@respx.mock
async def test_missing_message_and_failures_are_mailpit_errors() -> None:
    respx.get(f"{API}/message/nope").respond(404, text="not found")
    respx.get(f"{API}/search").mock(side_effect=httpx.ConnectTimeout("slow"))
    async with MailpitClient("http://mailpit.test") as mailpit:
        with pytest.raises(MailNotFound):
            await mailpit.message("nope")
        with pytest.raises(MailpitError, match="ConnectTimeout"):
            await mailpit.search("to:support@cadenza.test")


@respx.mock
async def test_delete_all_accepts_mailpits_plain_text_answer() -> None:
    route = respx.delete(f"{API}/messages").respond(200, text="ok", headers={"content-type": "text/plain"})
    async with MailpitClient("http://mailpit.test") as mailpit:
        await mailpit.delete_all()
    assert route.called


@respx.mock
async def test_count_reads_the_mailbox_total_whatever_the_page() -> None:
    """`GET /messages` answers the summary `search` does (recorded): `total` is the whole mailbox, Plane's
    own mails included, which the fresh start empties."""
    summary = fixture("search") | {"total": 412, "messages_count": 412}
    route = respx.get(f"{API}/messages", params={"limit": 1}).respond(json=summary)
    async with MailpitClient("http://mailpit.test") as mailpit:
        assert await mailpit.count() == 412
    assert route.called
