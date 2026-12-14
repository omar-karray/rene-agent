"""Mailpit HTTP client (T3.1): the support inbox, read for ingestion and emptied by the demo reset.

Facts this client is built on, checked against the running Mailpit v1.34.1:
- `GET /api/v1/search?query=…&start=…&limit=…` pages through summaries. The query language takes `to:`,
  `tag:` and `-tag:` (exclusion), so "the support inbox without Plane's own mails" is one query
  (`support_query`).
- Summaries carry `Created` (when Mailpit received the mail). The message's own `Date` header, which seeding
  sets in the past, is only in `GET /api/v1/message/{ID}`.
- `MessageID` is the sender's Message-ID: stable across a demo reset, so it is the feedback's `source_ref`.
Sending is not here: seeding speaks SMTP, which controls every header (T2.3).
"""

from datetime import datetime
from typing import Any, Self

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.core.settings import Settings

PAGE_SIZE = 200
TIMEOUT = httpx.Timeout(10.0, connect=3.0)


class MailpitError(Exception):
    """Mailpit refused or failed the call."""


class MailNotFound(MailpitError):
    pass


def support_query(inbox: str, *, skip_tag: str = "plane") -> str:
    """Customer mail only: to the support inbox, without the tag Mailpit puts on Plane's own mails."""
    return f"to:{inbox} -tag:{skip_tag}"


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)


class Address(_Model):
    name: str = Field("", alias="Name")
    address: str = Field(alias="Address")


class MailSummary(_Model):
    id: str = Field(alias="ID")
    message_id: str = Field(alias="MessageID")
    sender: Address = Field(alias="From")
    to: list[Address] = Field(alias="To")
    subject: str = Field(alias="Subject")
    received_at: datetime = Field(alias="Created")
    tags: list[str] = Field(alias="Tags")


class Mail(_Model):
    id: str = Field(alias="ID")
    message_id: str = Field(alias="MessageID")
    sender: Address = Field(alias="From")
    to: list[Address] = Field(alias="To")
    subject: str = Field(alias="Subject")
    sent_at: datetime = Field(alias="Date")  # the Date header, as the sender wrote it
    text: str = Field(alias="Text")
    html: str = Field("", alias="HTML")
    tags: list[str] = Field(alias="Tags")


class MailpitClient:
    """Use as `async with MailpitClient.from_settings(settings) as mailpit:`."""

    def __init__(self, base_url: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._http = httpx.AsyncClient(
            base_url=f"{base_url.rstrip('/')}/api/v1", timeout=TIMEOUT, transport=transport
        )

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs: Any) -> Self:
        return cls(settings.mailpit_url, **kwargs)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._http.aclose()

    async def search(self, query: str) -> list[MailSummary]:
        """Every summary matching `query`, newest first (Mailpit's order), following the pages."""
        summaries: list[MailSummary] = []
        while True:
            page = await self._json(
                "GET", "/search", params={"query": query, "start": len(summaries), "limit": PAGE_SIZE}
            )
            summaries.extend(MailSummary.model_validate(m) for m in page["messages"])
            if not page["messages"] or len(summaries) >= page["messages_count"]:
                return summaries

    async def message(self, mail_id: str) -> Mail:
        return Mail.model_validate(await self._json("GET", f"/message/{mail_id}"))

    async def count(self) -> int:
        """How many messages the mailbox holds, every tag and recipient (`total` of `GET /messages`)."""
        page = await self._json("GET", "/messages", params={"limit": 1})
        return int(page["total"])

    async def delete_all(self) -> None:
        """Empties the inbox (demo reset before seeding, the fresh start)."""
        await self._json("DELETE", "/messages")

    async def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = await self._http.request(method, path, **kwargs)
        except httpx.HTTPError as e:
            raise MailpitError(f"{method} {path}: {type(e).__name__}") from e
        if response.status_code == 404:
            raise MailNotFound(f"{method} {path}: not found")
        if response.is_error:
            raise MailpitError(f"{method} {path}: HTTP {response.status_code}")
        is_json = response.headers.get("content-type", "").startswith("application/json")
        return response.json() if is_json else None  # DELETE answers a plain "ok"
