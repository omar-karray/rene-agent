"""The database's enums mirror the domain vocabularies (app/domain/vocabulary.py): one meaning, two forms."""

from enum import StrEnum

import pytest

from app.db import models
from app.domain import vocabulary


@pytest.mark.parametrize(
    ("enum", "values"),
    [
        (models.Segment, vocabulary.SEGMENTS),
        (models.Channel, vocabulary.CHANNELS),
        (models.FeedbackKind, vocabulary.FEEDBACK_KINDS),
        (models.NeedKind, vocabulary.NEED_KINDS),
        (models.Resolution, vocabulary.RESOLUTIONS),
        (models.ChangeOperation, vocabulary.CHANGE_OPERATIONS),
        (models.ProposalStatus, vocabulary.PROPOSAL_STATUSES),
        (models.ChangeActor, vocabulary.CHANGE_ACTORS),
        (models.ChangeVia, vocabulary.CHANGE_VIAS),
        (models.BenchSlot, vocabulary.BENCH_SLOTS),
        (models.BenchMode, vocabulary.BENCH_MODES),
        (models.BenchStatus, vocabulary.BENCH_STATUSES),
        (models.BenchVerdict, vocabulary.BENCH_VERDICTS),
        (models.ActivityType, vocabulary.ACTIVITY_TYPES),
        (models.ActivityActor, vocabulary.ACTIVITY_ACTORS),
    ],
)
def test_database_enum_matches_the_domain(enum: type[StrEnum], values: tuple[str, ...]) -> None:
    assert tuple(m.value for m in enum) == values


def test_a_graph_is_assigned_one_of_the_model_providers() -> None:
    """ADR-062: the assignable providers are exactly `core.llm.ModelProvider` (`replay` stays global)."""
    from typing import get_args

    from app.core.llm import ModelProvider

    assert tuple(m.value for m in models.AssignedProvider) == get_args(ModelProvider)
