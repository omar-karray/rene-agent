"""Helpers other test files import, first written for `tests/stories/review/test_review.py`."""

import json
from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import Field

from app.seed.world import load_world
from app.stories.model import Criterion, UserStory
from app.stories.review.invest import INVEST_KEYS
from tests.support.calls import JsonChatModel

WORLD = load_world()


OK_REASON = "La story est claire et livrable seule."


class RecordingModel(JsonChatModel):
    """The structured fake of `tests/runtime/test_calls.py`, keeping each list of messages it was sent."""

    sent: list[list[BaseMessage]] = Field(default_factory=list)

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Runnable[Any, Any]:
        def record(messages: Sequence[BaseMessage]) -> Sequence[BaseMessage]:
            self.sent.append(list(messages))
            return messages

        return RunnableLambda(record) | super().with_structured_output(schema, **kwargs)


def story(**changes: Any) -> UserStory:
    values: dict[str, Any] = {
        "title": "Exporter le Gantt en PDF",
        "persona_id": "sophie",
        "as_a": "cheffe de projet",
        "i_want": "exporter le Gantt en PDF",
        "so_that": "je puisse l'envoyer à mon client",
        "acceptance_criteria": [Criterion(given="un projet", when="j'exporte", then="un PDF")] * 2,
        "evidence_ids": ["11"],
    }
    return UserStory.model_validate(values | changes)


def critique(**levels: Any) -> AIMessage:
    """The model's answer: every letter `ok` unless given, as a level or a full check."""
    checks: dict[str, Any] = {}
    for key in INVEST_KEYS:
        given = levels.get(key, "ok")
        if isinstance(given, dict):
            checks[key] = given
        elif given == "ok":
            checks[key] = {"level": "ok", "reason": OK_REASON, "fix": None}
        else:
            checks[key] = {
                "level": given,
                "reason": f"Le critère {key} n'est pas tenu.",
                "fix": f"Corriger {key} : un résultat observable.",
            }
    return AIMessage(json.dumps(checks, ensure_ascii=False))
