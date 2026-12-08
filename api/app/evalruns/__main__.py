"""The step evals from make (TC.32), inside copilot-api:

    python -m app.evalruns run prioritization.assess --provider local --repeat 3   # what `make eval-*` calls
    python -m app.evalruns import                                                  # `make eval-import`

`run` checks the parameters against the catalogue (`kinds.py`), then replaces itself with the runner, the same
command the console launches: its JSON on stdout (make keeps it as the export), its progress on stderr, its
run recorded by the runner (`record.py`). `import` loads the JSON runs kept before the table, once.
"""

import argparse
import asyncio
import os
import sys

from app.core.settings import get_settings
from app.evalruns.kinds import BY_ID, Params, Refused, checked, command, kind_of


def _limit(value: str) -> int | str:
    return value if value == "all" else int(value)


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.evalruns run")
    parser.add_argument("kind", choices=sorted(BY_ID))
    parser.add_argument("--provider", choices=("local", "mistral"))
    parser.add_argument("--repeat", type=int)
    parser.add_argument("--limit", type=_limit)
    args = parser.parse_args(argv)
    try:
        kind = kind_of(args.kind)
        params = checked(kind, Params(provider=args.provider, repeat=args.repeat, limit=args.limit))
    except (Refused, ValueError) as e:
        print(f"eval refused: {e}", file=sys.stderr)
        return 2
    script, *rest = command(kind, params)
    argv_out = [sys.executable, str(get_settings().repo_dir / script), *rest]
    print(f"{kind.id}: {' '.join(argv_out[1:])}", file=sys.stderr, flush=True)
    os.execv(sys.executable, argv_out)  # pragma: no cover - replaces this process


async def import_runs() -> int:  # pragma: no cover - the database: run by the lead
    from app.db.session import dispose_engine, get_sessionmaker
    from app.evalruns.importer import import_kept
    from app.evalruns.store import SqlEvalRunStore

    try:
        found, written = await import_kept(get_settings().repo_dir, SqlEvalRunStore(get_sessionmaker()))
    finally:
        await dispose_engine()
    print(
        f"imported {written} run(s); {len(found.recorded)} already recorded; {len(found.unmapped)} not mapped"
    )
    for row in found.rows:
        print(f"  + {row.kind:<24} {row.export}")
    for path, why in found.unmapped:
        print(f"  ? {path}: {why}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["run"]:
        return run(args[1:])
    if args[:1] == ["import"]:
        return asyncio.run(import_runs())
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
