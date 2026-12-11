"""`python -m app.console.rotate_keys`: René's catalog keys re-sealed with `NEW_SECRETS_KEY` (ADR-121).

Run by `make secrets-rotate` in the API container; it writes `.env` only when this exits 0. Prints a count,
never a key.
"""

from __future__ import annotations

import asyncio
import os
import sys

from app.console.catalog import catalog_store
from app.kit.llm.rotation import boxes, rotate_keys
from app.kit.llm.secrets import SecretsUnavailable


async def main() -> int:
    try:
        old, new = boxes(os.environ)
        count = await rotate_keys(catalog_store(), old, new)
    except SecretsUnavailable as e:
        print(f"rotation refused, nothing written: {e}", file=sys.stderr)
        return 1
    print(f"{count} provider key(s) re-sealed with master key version {new.version}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
