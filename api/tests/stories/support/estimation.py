"""Helpers other test files import, first written for `tests/stories/estimation/test_estimation.py`."""

import json
from typing import Any

from langchain_core.messages import AIMessage

from app.stories.estimation.estimate import RELATION_OF

RELATIONS_AT = {  # one consistent set of relations per estimate the tests use
    5: {"BL-01": "plus_grosse", "BL-02": "plus_grosse", "BL-03": "comparable", "BL-04": "plus_petite"},
    8: {"BL-01": "plus_grosse", "BL-02": "plus_grosse", "BL-03": "plus_grosse", "BL-04": "comparable"},
    13: {"BL-01": "plus_grosse", "BL-02": "plus_grosse", "BL-03": "plus_grosse", "BL-04": "plus_grosse"},
    21: {"BL-01": "plus_grosse", "BL-02": "plus_grosse", "BL-03": "plus_grosse", "BL-04": "plus_grosse"},
}


RELATIONS_AT[5]["BL-05"] = RELATIONS_AT[8]["BL-05"] = "plus_petite"


RELATIONS_AT[13]["BL-05"] = "comparable"


RELATIONS_AT[21]["BL-05"] = "plus_grosse"


SAID = {v: k for k, v in RELATION_OF.items()}  # the model's words for a stored relation


def estimate_answer(points: int = 5, **changes: Any) -> AIMessage:
    value: dict[str, Any] = {
        "comparisons": [
            {"reference_id": rid, "relation": SAID[rel], "why": "Le même genre de travail, plus ou moins."}
            for rid, rel in RELATIONS_AT[points].items()
        ],
        "points": points,
        "rationale": (
            "La story reprend une vue qui existe déjà. Elle reste en dessous de BL-04, qui créait une vue."
        ),
        "drivers": [{"area": "interface", "why": "Un nouveau rendu de la vue Gantt."}],
        "split": [],
    }
    return AIMessage(json.dumps(value | changes, ensure_ascii=False))
