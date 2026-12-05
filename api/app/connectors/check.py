"""`make connectors-check` and the console's connectors check (TC.9): a read-only round of both clients on
the live stack. Plane: the projects, then each one's work items and intake; Mailpit: the customer mails in the
support inbox (Plane's own notification mails excluded)."""

import asyncio

from app.connectors.mailpit import MailpitClient, support_query
from app.connectors.plane import PlaneClient
from app.core.checks import CheckLine, timed
from app.core.settings import Settings


async def _plane(settings: Settings) -> str:
    async with PlaneClient.from_settings(settings) as plane:
        projects = await plane.projects()
        parts = [f"{len(projects)} project(s): {', '.join(p.identifier for p in projects) or '-'}"]
        for project in projects:
            items, intake = await asyncio.gather(plane.work_items(project.id), plane.intake_items(project.id))
            parts.append(f"{project.identifier}: {len(items)} work items, {len(intake)} intake")
        return "; ".join(parts)


async def _mailpit(settings: Settings) -> str:
    async with MailpitClient.from_settings(settings) as mailpit:
        support = await mailpit.search(support_query(settings.support_inbox))
        return f"{len(support)} customer mail(s) in {settings.support_inbox}"


async def connectors_check(settings: Settings) -> list[CheckLine]:
    return [
        await timed("plane", lambda: _plane(settings)),
        await timed("mailpit", lambda: _mailpit(settings)),
    ]
