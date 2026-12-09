"""`python -m app.connectors` (make connectors-check): read-only round of both clients on the live stack
(`connectors/check.py`, which the developer console runs too)."""

import asyncio
import sys

from app.connectors.check import connectors_check
from app.core.checks import render
from app.core.settings import get_settings

if __name__ == "__main__":
    sys.exit(render(asyncio.run(connectors_check(get_settings()))))
