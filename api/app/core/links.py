"""Links a browser can open to where a feedback came from (T7.1): its Mailpit message, Plane intake item or
comment, and a Plane work item's page (T7.6). Built here and nowhere else.

They use the public URLs (`PLANE_PUBLIC_URL`, `MAILPIT_PUBLIC_URL`, default `*.localhost` through Traefik),
never the API's own `plane_base_url` / `mailpit_url`, which are docker-internal and mean nothing to a browser.

A channel's URL shape is filled in `SOURCE_URLS` only once it has been opened on the running instance: Plane's
routes have changed across versions (AGENTS rule 8), and Mailpit's message view takes its own id, not the
Message-ID we keep as `source_ref`. Until then the link is null and the screen shows the channel's reference.
"""

from collections.abc import Mapping
from urllib.parse import quote

from pydantic import BaseModel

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


# A Plane work item's page, by its reference (`CAD-12`: the project identifier and the sequence id), T7.6.
# Checked on the running instance (lane A2, 2026-12-05): Plane's web app is a single-page app that answers
# 200 for any path, so a GET proves nothing; its route manifest (`/assets/manifest-*.js`) declares the route
# `:workspaceSlug/browse/:workItem` (page `(all)/[workspaceSlug]/(projects)/browse/[workItem]`), the link
# Plane's own « copy link » gives since the work-items rename. If a Plane upgrade moves it, change this one
# template (rule 8): every screen and René's chips link a work item through it.
WORK_ITEM_URL = "{plane}/{workspace}/browse/{ref}/"


def work_item_url(ref: str, settings: Settings, template: str = WORK_ITEM_URL) -> str:
    """The browser URL of the work item `ref` (e.g. CAD-12) on Plane's public host."""
    return template.format(
        plane=settings.plane_public_url.rstrip("/"),
        workspace=quote(settings.plane_workspace_slug, safe=""),
        ref=quote(ref, safe=""),
    )


# The tools themselves, as the Flux page opens them (TU.10): Mailpit's inbox, and Plane's workspace on its
# projects (the route `:workspaceSlug/projects` of the same manifest; a project's own page needs its UUID,
# which the settings do not hold, so the backlog is one click away).
MAILPIT_URL = "{mailpit}/"
PLANE_URL = "{plane}/{workspace}/projects/"


class ToolLinks(BaseModel):
    """Where a browser opens each tool; None when its public URL is not set (production may lack Mailpit)."""

    mailpit: str | None
    plane: str | None


def tool_links(settings: Settings) -> ToolLinks:
    """The customers' inbox and the backlog's workspace, on their public hosts."""
    mailpit = settings.mailpit_public_url.strip().rstrip("/")
    plane = settings.plane_public_url.strip().rstrip("/")
    workspace = quote(settings.plane_workspace_slug, safe="")
    return ToolLinks(
        mailpit=MAILPIT_URL.format(mailpit=mailpit) if mailpit else None,
        plane=PLANE_URL.format(plane=plane, workspace=workspace) if plane else None,
    )
