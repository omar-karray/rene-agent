"""Customer text relayed into Plane: the sender travels on the first line, the way a helpdesk forwards a mail.

Plane cannot carry the sender itself (checked live on v1.5.1, T2.3): an intake's `source_email` is ignored on
create, and a comment's actor is always the API key's user. So relayed text starts with one fixed paragraph,
`<p>De : Name &lt;email&gt;</p>`, which Plane stores verbatim in intake and comments (a work item's
description comes back wrapped in a `<div>`). `relayed_html` writes it (seeding, simulation);
`parse_relayed` reads it back (ingestion) from `description_html` / `comment_html`. Plane's
`description_stripped` is no substitute: it drops the paragraph breaks.
"""

import re
from html import escape, unescape

from pydantic import BaseModel, ConfigDict

SENDER_LABEL = "De :"
_SENDER = re.compile(rf"^<p>{SENDER_LABEL} (?P<name>[^<]*?) &lt;(?P<email>[^&<\s]+)&gt;</p>")
_PARAGRAPH = re.compile(r"<p>(.*?)</p>", re.DOTALL)


class Sender(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    email: str


class Relayed(BaseModel):
    model_config = ConfigDict(frozen=True)

    sender: Sender | None  # None: written in Plane by a person, not relayed
    text: str  # paragraphs separated by a blank line, as the customer wrote them


def relayed_html(sender: Sender, text: str) -> str:
    """The sender paragraph, then one `<p>` per paragraph of `text` (single newlines become `<br>`)."""
    head = f"<p>{SENDER_LABEL} {escape(sender.name)} &lt;{escape(sender.email)}&gt;</p>"
    paragraphs = (p.strip() for p in text.split("\n\n"))
    return head + "".join(f"<p>{escape(p).replace('\n', '<br>')}</p>" for p in paragraphs if p)


def parse_relayed(html: str) -> Relayed:
    """The sender (if the first line is ours) and the text, paragraphs and line breaks kept."""
    html = html.removeprefix("<div>").removesuffix("</div>")  # Plane wraps a work item's description
    match = _SENDER.match(html)
    sender = Sender(name=unescape(match["name"]), email=unescape(match["email"])) if match else None
    body = html[match.end() :] if match else html
    paragraphs = [unescape(p.replace("<br>", "\n")) for p in _PARAGRAPH.findall(body)]
    return Relayed(sender=sender, text="\n\n".join(paragraphs))
