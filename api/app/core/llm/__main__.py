"""`make llm-check`: `python -m app.core.llm` runs every provider's health and one structured call."""

import asyncio
import sys

from app.core.checks import render
from app.core.llm.check import llm_check
from app.core.llm.router import LLMRouter

if __name__ == "__main__":
    sys.exit(render(asyncio.run(llm_check(LLMRouter()))))
