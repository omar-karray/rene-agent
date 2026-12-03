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
    ],
)
def test_database_enum_matches_the_domain(enum: type[StrEnum], values: tuple[str, ...]) -> None:
    assert tuple(m.value for m in enum) == values
