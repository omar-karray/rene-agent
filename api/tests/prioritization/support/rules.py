"""Helpers other test files import, first written for `tests/prioritization/rules/test_scoring.py`."""

from __future__ import annotations

from app.prioritization.rules.scoring import (
    ConfidenceRules,
    ImpactStep,
    MoscowRules,
    ScoringRules,
)

RULES = ScoringRules(
    impact_scale=(
        ImpactStep(level="minimal", value=0.25, label="Minimal", rubric="r"),
        ImpactStep(level="low", value=0.5, label="Faible", rubric="r"),
        ImpactStep(level="medium", value=1, label="Moyen", rubric="r"),
        ImpactStep(level="high", value=2, label="Fort", rubric="r"),
        ImpactStep(level="massive", value=3, label="Massif", rubric="r"),
    ),
    confidence=ConfidenceRules(
        min_items=5,
        min_channels=2,
        min_agreement=0.7,
        neutral_band=0.2,
        values={"low": 0.5, "medium": 0.8, "high": 1.0},
    ),
    effort_tshirt_points={"XS": 1, "S": 2, "M": 5, "L": 8, "XL": 13},
    moscow=MoscowRules(must=0.6, should=0.8, could=1.0),
)
