"""Helpers other test files import, moved out of `tests/test_seedgen_loader.py` (TQ pass)."""

from collections.abc import Sequence
from datetime import datetime
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")


CLOCK = datetime(2026, 12, 4, 9, 0, tzinfo=PARIS)  # the golden state's DEMO_NOW


class Accounts:
    def __init__(self) -> None:
        self.rows: dict[object, dict[str, object]] = {}

    async def insert(self, rows: Sequence[dict[str, object]]) -> int:
        new = [r for r in rows if r["id"] not in self.rows]
        self.rows.update({r["id"]: r for r in new})
        return len(new)

    async def ids_by_domain(self) -> dict[str, str]:
        return {str(r["domain"]).lower(): str(i) for i, r in self.rows.items()}
