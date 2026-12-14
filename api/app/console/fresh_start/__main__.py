"""`python -m app.console.fresh_start plan|counts|wipe --yes` (`infra/prod/fresh-start.sh`).

plan          what each store holds and what a fresh start would delete and keep; changes nothing. Exit 3
              when it would be refused (the reasons are printed)
counts        the stores now, in a few lines (after the run)
wipe --yes    the wipe: Plane, Mailpit, storage, then the database in one transaction. The shell script asks
              for the typed confirmation and takes the backup first; `--yes` says it did
"""

import argparse
import asyncio
import sys
from datetime import UTC, datetime

from app.console.fresh_start import Refused
from app.console.fresh_start.plan import read_snapshot, render_counts, render_plan, render_wiped, wipe
from app.core.settings import get_settings
from app.core.storage import Storage
from app.db.session import dispose_engine, get_sessionmaker

REFUSED = 3


async def _main(command: str) -> int:
    settings = get_settings()
    sessions, storage, real_now = get_sessionmaker(), Storage.from_settings(settings), datetime.now(UTC)
    try:
        if command == "wipe":
            try:
                done = await wipe(settings, sessions, storage, real_now)
            except Refused as e:
                print(f"REFUSED, nothing was changed: {e}")
                return REFUSED
            print(render_wiped(done))
            return 0
        snap = await read_snapshot(settings, sessions, storage, real_now)
    finally:
        await dispose_engine()
    if command == "counts":
        print(render_counts(snap, settings.plane_project))
        return 0
    print(render_plan(snap, settings.plane_project))
    return REFUSED if snap.refusals else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="The fresh start: wipe the data, keep the sign-in and settings."
    )
    parser.add_argument("command", choices=("plan", "counts", "wipe"))
    parser.add_argument("--yes", action="store_true", help="wipe: the typed confirmation was given")
    args = parser.parse_args()
    if args.command == "wipe" and not args.yes:
        parser.error("wipe needs --yes (infra/prod/fresh-start.sh run asks for the confirmation)")
    sys.exit(asyncio.run(_main(args.command)))
