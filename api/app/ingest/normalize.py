"""Ingest normalisation (T3.2): each channel's payload becomes one `feedback` row. Pure functions, no I/O.

One rule per field, whatever the channel:
- `source_ref` is the channel's own stable id: the mail's Message-ID, Plane's intake and comment ids, the
  drop's `id`. With `channel` it is the row's natural key (unique in the database).
- `received_at` is when the customer wrote it: the mail's `Date` header, the relay line's date for Plane
  (Plane cannot store a past date, `app/connectors/relay.py`), the drop's `submitted_at`.
- `raw_text` is the customer's words, after the subject or ticket title when there is one.
- `account_id` comes from the sender's e-mail domain (`AccountDirectory`). Cadenza's own staff match no
  account; the ingest graph's `attribute_relayed` step then links a staff message to the one account it names
  (`is_staff`, `named_account`, TT.3, ADR-040).
- `content_hash` identifies "the same author saying the same words" across channels (the dedupe node).
- `raw` is the payload as fetched, archived to storage, never written to the row.

A Plane comment without a relay line was typed in Plane by the Cadenza team: it is not customer feedback, so
`from_comment` returns None. An intake ticket without one is kept: the intake queue holds feedback by
definition, only its sender is unknown.
"""

import hashlib
import re
import unicodedata
from collections.abc import Mapping
from datetime import datetime
from email.utils import parseaddr
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.connectors.mailpit import Mail
from app.connectors.plane import Comment, IntakeItem
from app.connectors.relay import Sender, parse_relayed
from app.domain.vocabulary import Channel


class NewFeedback(BaseModel):
    """A `feedback` row before insertion: `model_dump()` gives the columns, `raw` stays out of it."""

    model_config = ConfigDict(frozen=True)

    channel: Channel
    source_ref: str
    account_id: str | None
    author: str | None
    received_at: AwareDatetime
    raw_text: str
    content_hash: str
    raw: dict[str, Any] = Field(exclude=True, repr=False)


INAPP_PREFIX = "drops/inapp/"  # where the in-app widget drops one JSON file per message


class _Drop(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class DropAccount(_Drop):
    id: str
    name: str = ""


class DropUser(_Drop):
    name: str = ""
    email: str


class InappDrop(_Drop):
    """What the in-app widget writes under `drops/inapp/` (shape of `app.seed.load.inapp_drop`)."""

    id: str
    submitted_at: AwareDatetime
    account: DropAccount | None = None
    user: DropUser
    message: str


class AccountDirectory:
    """Sender address → customer account, by the account's e-mail domain.

    Domain rather than a contact list: a customer's new colleague writing to support is still that customer,
    and the canon guarantees one domain per account. Cadenza's own domain belongs to no account, so a sales
    rep relaying for a customer stays unmatched here: the account they speak for is a claim in their text,
    read afterwards by `named_account`, for staff only (ADR-040).
    """

    def __init__(self, domains: Mapping[str, str]) -> None:
        """`domains`: account id → e-mail domain, as the `account` table holds them."""
        self._ids = set(domains)
        self._by_domain = {domain.lower(): account_id for account_id, domain in domains.items()}

    def match(self, email: str | None, *, known_account: str | None = None) -> str | None:
        """`known_account`: an id the source vouches for (the in-app widget's logged-in account)."""
        if known_account in self._ids:
            return known_account
        if not email or "@" not in email:
            return None
        return self._by_domain.get(email.rsplit("@", 1)[1].lower())


def staff_domain(support_inbox: str) -> str:
    """Cadenza's own e-mail domain: the support inbox's (`support@cadenza.test` → `cadenza.test`)."""
    return support_inbox.rsplit("@", 1)[-1].lower()


def is_staff(author: str | None, domain: str) -> bool:
    """`author` ("Name <address>" or a bare address) writes from Cadenza's own domain."""
    address = parseaddr(author or "")[1].lower()
    return address.endswith(f"@{domain}")


def _plain(text: str) -> str:
    """Accents and case folded, typographic apostrophes straightened, whitespace runs collapsed."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    letters = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(letters.casefold().split())


def named_account(text: str, names: Mapping[str, str]) -> str | None:
    """The one account whose full name (`account.name`) a staff message names, as whole words; None when it
    names none or several. A lookup in the canon's closed list, not an interpretation (ADR-040): a short
    name ("Hexalis" for "Groupe Hexalis") links nothing, the safe failure, since an unlinked message is still
    listed to the PO."""
    plain = _plain(text)
    named = {
        account_id
        for account_id, name in names.items()
        if re.search(rf"(?<!\w){re.escape(_plain(name))}(?!\w)", plain)
    }
    return named.pop() if len(named) == 1 else None


def content_hash(author_email: str | None, text: str) -> str:
    """Same author, same words (case and spacing aside), whatever the channel and the subject."""
    words = " ".join(text.casefold().split())
    return hashlib.sha256(f"{(author_email or '').casefold()}\n{words}".encode()).hexdigest()


def _author(name: str, email: str) -> str:
    return f"{name} <{email}>" if name else email


def _titled(title: str, text: str) -> str:
    return f"{title.strip()}\n\n{text.strip()}" if title.strip() else text.strip()


def _row(
    channel: Channel,
    source_ref: str,
    *,
    sender: Sender | None,
    received_at: datetime,
    text: str,
    account_id: str | None,
    raw: dict[str, Any],
    title: str = "",
) -> NewFeedback:
    return NewFeedback(
        channel=channel,
        source_ref=source_ref,
        account_id=account_id,
        author=_author(sender.name, sender.email) if sender else None,
        received_at=received_at,
        raw_text=_titled(title, text),
        content_hash=content_hash(sender.email if sender else None, text),
        raw=raw,
    )


def from_mail(mail: Mail, accounts: AccountDirectory) -> NewFeedback:
    sender = Sender(name=mail.sender.name, email=mail.sender.address)
    return _row(
        "email",
        mail.message_id,
        sender=sender,
        received_at=mail.sent_at,
        title=mail.subject,
        text=mail.text,
        account_id=accounts.match(sender.email),
        raw=mail.model_dump(mode="json", by_alias=True),
    )


def from_intake(intake: IntakeItem, accounts: AccountDirectory) -> NewFeedback:
    relayed = parse_relayed(intake.issue_detail.description_html or "")
    return _row(
        "intake",
        intake.id,
        sender=relayed.sender,
        received_at=relayed.sent_at or intake.created_at,
        title=intake.issue_detail.name,
        text=relayed.text,
        account_id=accounts.match(relayed.sender.email if relayed.sender else None),
        raw=intake.model_dump(mode="json"),
    )


def from_comment(comment: Comment, accounts: AccountDirectory) -> NewFeedback | None:
    """None for a comment the team wrote in Plane (no relay line): not customer feedback."""
    relayed = parse_relayed(comment.comment_html)
    if relayed.sender is None:
        return None
    return _row(
        "comment",
        comment.id,
        sender=relayed.sender,
        received_at=relayed.sent_at or comment.created_at,
        text=relayed.text,
        account_id=accounts.match(relayed.sender.email),
        raw=comment.model_dump(mode="json"),
    )


def from_drop(drop: InappDrop, accounts: AccountDirectory) -> NewFeedback:
    sender = Sender(name=drop.user.name, email=drop.user.email)
    return _row(
        "inapp",
        drop.id,
        sender=sender,
        received_at=drop.submitted_at,
        text=drop.message,
        account_id=accounts.match(sender.email, known_account=drop.account.id if drop.account else None),
        raw=drop.model_dump(mode="json"),
    )
