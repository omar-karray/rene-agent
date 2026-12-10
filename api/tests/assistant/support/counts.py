"""Helpers other test files import, first written for `tests/assistant/tools/readers/test_counts.py`."""

import re
from typing import Any

from tests.screens.support.feed import sql


def where(query: Any) -> str:
    """The WHERE clause of a compiled statement, up to its GROUP BY / ORDER BY / LIMIT."""
    text = sql(query)
    return re.split(r"\b(?:GROUP BY|ORDER BY|LIMIT)\b", re.split(r"\sWHERE\s", text, maxsplit=1)[1])[
        0
    ].strip()


class Recorder:
    """An `async_sessionmaker` stand-in: records every statement, answers from a script."""

    def __init__(self, *answers: Any) -> None:
        self.statements: list[str] = []
        self.answers = list(answers)

    def __call__(self) -> "Recorder":
        return self

    async def __aenter__(self) -> "Recorder":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def execute(self, statement: Any) -> "Recorder":
        self.statements.append(sql(statement))
        self.answer = self.answers.pop(0)
        return self

    def scalar_one(self) -> Any:
        return self.answer

    def tuples(self) -> "Recorder":
        return self

    def all(self) -> Any:
        return self.answer
