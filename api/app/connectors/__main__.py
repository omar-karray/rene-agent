"""`python -m app.connectors` (make connectors-check): read-only round of both clients on the live stack."""

import asyncio
import sys
import time

from app.connectors.mailpit import MailpitClient, MailpitError, support_query
from app.connectors.plane import PlaneClient, PlaneError
from app.core.settings import get_settings

SUPPORT_INBOX = "support@cadenza.test"


async def _plane() -> str:
    async with PlaneClient.from_settings(get_settings()) as plane:
        projects = await plane.projects()
        parts = [f"{len(projects)} project(s): {', '.join(p.identifier for p in projects) or '-'}"]
        for project in projects:
            items, intake = await asyncio.gather(plane.work_items(project.id), plane.intake_items(project.id))
            parts.append(f"{project.identifier}: {len(items)} work items, {len(intake)} intake")
        return "; ".join(parts)


async def _mailpit() -> str:
    async with MailpitClient.from_settings(get_settings()) as mailpit:
        support = await mailpit.search(support_query(SUPPORT_INBOX))
        return f"{len(support)} customer mail(s) in {SUPPORT_INBOX} (Plane's own mails excluded)"


async def _check() -> int:
    failed = False
    for name, probe in (("plane", _plane), ("mailpit", _mailpit)):
        started = time.perf_counter()
        try:
            summary = await probe()
        except (PlaneError, MailpitError) as e:
            summary, failed = f"FAILED: {e}", True
        print(f"{name:8} {summary} ({time.perf_counter() - started:.2f} s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_check()))
