"""Customer text relayed into Plane: the sender travels on the first line, the way a helpdesk forwards a mail.

Plane cannot carry the sender itself (checked live on v1.5.1, T2.3): an intake's `source_email` is ignored on
create, a comment's actor is always the API key's user, and `created_at` cannot be set in the past. So
relayed text starts with one fixed paragraph, `<p>De : Name &lt;email&gt; · 2026-11-02 09:30+01:00</p>`
(when the customer wrote it, with its offset), which Plane stores verbatim in intake and comments (a work
item's description comes back wrapped in a `<div>`; once someone opens the ticket in Plane's web editor, its
paragraphs come back with attributes). Plane shows the seeding time; ingestion stores this date
in our database (owner decision, T2.3). `relayed_html` writes it (seeding, simulation);
`parse_relayed` reads it back (ingestion) from `description_html` / `comment_html`. Plane's
`description_stripped` is no substitute: it drops the paragraph breaks.
"""

import re
from datetime import datetime
from html import escape, unescape

from pydantic import BaseModel, ConfigDict

SENDER_LABEL = "De :"
DATE_SEPARATOR = " · "
# A paragraph tag as seeding writes it (`<p>`) or as Plane's web editor saves it once someone opens the
# ticket (`<p class="editor-paragraph-block" data-id="…">`, found on 6 intake tickets by the G1 e2e run); a
# line break likewise (`<br>`, `<br class="hard-break" />`).
_P = r"<p(?:\s[^>]*)?>"
_BR = re.compile(r"<br(?:\s[^>]*)?/?>")
_SENDER = re.compile(
    rf"^{_P}{SENDER_LABEL} (?P<name>[^<]*?) &lt;(?P<email>[^&<\s]+)&gt;"
    rf"(?:{DATE_SEPARATOR}(?P<sent_at>\d{{4}}-\d{{2}}-\d{{2}} \d{{2}}:\d{{2}}[+-]\d{{2}}:\d{{2}}))?</p>"
)
_PARAGRAPH = re.compile(rf"{_P}(.*?)</p>", re.DOTALL)


class Sender(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    email: str


class Relayed(BaseModel):
    model_config = ConfigDict(frozen=True)

    sender: Sender | None  # None: written in Plane by a person, not relayed
    sent_at: datetime | None  # when the customer wrote it; None: not relayed (use Plane's created_at)
    text: str  # paragraphs separated by a blank line, as the customer wrote them


def relayed_html(sender: Sender, sent_at: datetime, text: str) -> str:
    """The sender paragraph, then one `<p>` per paragraph of `text` (single newlines become `<br>`)."""
    if sent_at.tzinfo is None:
        raise ValueError("sent_at needs a time zone: the relay line carries its offset")
    when = sent_at.isoformat(sep=" ", timespec="minutes")
    head = f"<p>{SENDER_LABEL} {escape(sender.name)} &lt;{escape(sender.email)}&gt;{DATE_SEPARATOR}{when}</p>"
    paragraphs = (p.strip() for p in text.split("\n\n"))
    return head + "".join(f"<p>{escape(p).replace('\n', '<br>')}</p>" for p in paragraphs if p)


def parse_relayed(html: str) -> Relayed:
    """The sender (if the first line is ours) and the text, paragraphs and line breaks kept."""
    html = html.removeprefix("<div>").removesuffix("</div>")  # Plane wraps a work item's description
    match = _SENDER.match(html)
    sender = Sender(name=unescape(match["name"]), email=unescape(match["email"])) if match else None
    sent_at = datetime.fromisoformat(match["sent_at"]) if match and match["sent_at"] else None
    body = html[match.end() :] if match else html
    paragraphs = [unescape(_BR.sub("\n", p)) for p in _PARAGRAPH.findall(body)]
    return Relayed(sender=sender, sent_at=sent_at, text="\n\n".join(paragraphs))
