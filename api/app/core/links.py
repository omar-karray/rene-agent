"""Links a browser can open to where a feedback came from (T7.1): its Mailpit message, Plane intake item or
comment. Built here and nowhere else.

They use the public URLs (`PLANE_PUBLIC_URL`, `MAILPIT_PUBLIC_URL`, default `*.localhost` through Traefik),
never the API's own `plane_base_url` / `mailpit_url`, which are docker-internal and mean nothing to a browser.

A channel's URL shape is filled in `SOURCE_URLS` only once it has been opened on the running instance: Plane's
routes have changed across versions (AGENTS rule 8), and Mailpit's message view takes its own id, not the
Message-ID we keep as `source_ref`. Until then the link is null and the screen shows the channel's reference.
"""

from collections.abc import Mapping
from urllib.parse import quote

from app.core.settings import Settings
from app.domain.vocabulary import Channel

# Placeholders: {plane}, {mailpit} (public base URLs, no trailing slash), {workspace}, {ref} (URL-escaped).
SOURCE_URLS: Mapping[Channel, str | None] = {
    "email": None,
    "intake": None,
    "comment": None,
    "inapp": None,  # in-app drops have no page of their own
}


def source_url(
    channel: Channel, ref: str, settings: Settings, templates: Mapping[Channel, str | None] = SOURCE_URLS
) -> str | None:
    """The page of this feedback in its source tool, or None while the channel's URL shape is unchecked."""
    template = templates.get(channel)
    if template is None:
        return None
    return template.format(
        plane=settings.plane_public_url.rstrip("/"),
        mailpit=settings.mailpit_public_url.rstrip("/"),
        workspace=settings.plane_workspace_slug,
        ref=quote(ref, safe=""),
    )
