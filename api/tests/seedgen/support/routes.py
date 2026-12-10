"""Helpers other test files import, moved out of `tests/test_seedgen_routes.py` (TQ pass)."""

import json
from collections.abc import Sequence
from email.message import EmailMessage

import httpx
import respx

from app.connectors.mailpit import MailpitClient
from tests.support import paths

MAILPIT = paths.FIXTURES / "mailpit"


class RecordedMailpit:
    """Mailpit's search as recorded (`search.json`), with state: a message sent is found after."""

    def __init__(self) -> None:
        self.router = respx.Router(assert_all_mocked=True, base_url="http://mailpit.test/api/v1")
        self.page = json.loads((MAILPIT / "search.json").read_text(encoding="utf-8"))
        self.sent: list[EmailMessage] = []
        self.router.get("/search").mock(side_effect=self._search)

    def client(self) -> MailpitClient:
        return MailpitClient("http://mailpit.test", transport=httpx.MockTransport(self.router.handler))

    def send(self, host: str, port: int, messages: Sequence[EmailMessage]) -> None:
        self.sent.extend(messages)

    def _search(self, request: httpx.Request) -> httpx.Response:
        template = self.page["messages"][0]
        found = [template] + [template | {"MessageID": m["Message-ID"].strip("<>")} for m in self.sent]
        start = int(request.url.params["start"])
        page = self.page | {"messages": found[start:], "messages_count": len(found), "total": len(found)}
        return httpx.Response(200, json=page)
