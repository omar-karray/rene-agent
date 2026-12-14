"""The database's enums mirror the domain vocabularies (app/domain/vocabulary.py): one meaning, two forms."""

from enum import StrEnum

import pytest

from app.assistant.graph.proposals import PROPOSAL_STATUS
from app.db import models
from app.domain import vocabulary
from app.domain.activity import PROPOSAL_DONE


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
        (models.BenchMode, vocabulary.BENCH_MODES),
        (models.BenchStatus, vocabulary.BENCH_STATUSES),
        (models.ActivityType, vocabulary.ACTIVITY_TYPES),
        (models.ActivityActor, vocabulary.ACTIVITY_ACTORS),
        (models.StoryStatus, vocabulary.STORY_STATUSES),
        (models.StoryKind, vocabulary.STORY_KINDS),
        (models.NeedOrigin, vocabulary.NEED_ORIGINS),
        (models.Severity, vocabulary.SEVERITIES),
        (models.BugStatus, vocabulary.BUG_STATUSES),
        (models.WorkKind, vocabulary.WORK_KINDS),
        (models.WorkPhase, vocabulary.WORK_PHASES),
    ],
)
def test_database_enum_matches_the_domain(enum: type[StrEnum], values: tuple[str, ...]) -> None:
    assert tuple(m.value for m in enum) == values


def test_a_graph_is_assigned_one_of_the_model_providers() -> None:
    """ADR-062: the assignable providers are exactly `core.llm.ModelProvider`."""
    from typing import get_args

    from app.core.llm import ModelProvider

    assert tuple(m.value for m in models.AssignedProvider) == get_args(ModelProvider)


# ── Rev 2 (ADR-113 to ADR-119): lists extended by appending, never by renaming ─────────────────────────

# The names before rev 2, in their order: the change log, the activity feed and LangGraph's checkpoints keep
# them, so a value is never renamed or moved (rev 2 plan §5, checkpoint safety).
OPERATIONS_BEFORE_REV2 = ("rename", "merge", "move", "delete", "place", "reanalyse", "reprioritize", "create")
ACTIVITY_BEFORE_REV2 = (
    "feedback.ingested",
    "run.started",
    "run.finished",
    "run.failed",
    "run.interrupted",
    "ranking.updated",
    "change.applied",
    "change.undone",
    "story.drafted",
    "story.rejected",
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
)


def test_rev2_appends_to_the_lists_it_extends() -> None:
    assert vocabulary.CHANGE_OPERATIONS[: len(OPERATIONS_BEFORE_REV2)] == OPERATIONS_BEFORE_REV2
    assert vocabulary.ACTIVITY_TYPES[: len(ACTIVITY_BEFORE_REV2)] == ACTIVITY_BEFORE_REV2


def test_rev2_adds_the_operations_of_the_one_action_set() -> None:
    """ADR-117's list: feedback in and out, a need released, the theme, need and bug operations."""
    added = set(vocabulary.CHANGE_OPERATIONS) - set(OPERATIONS_BEFORE_REV2)
    assert added == {
        "exclude",
        "include",
        "release",
        "create_theme",
        "merge_theme",
        "delete_theme",
        "edit_need",
        "split_need",
        "merge_needs",
        "add_need",
        "delete_need",
        "bug_status",
        "bug_severity",
        "reclassify",
        "judge_need",  # the two-step analysis (ADR-127, 0039)
    }


def test_rev2_adds_the_activity_kinds_rene_hears() -> None:
    added = set(vocabulary.ACTIVITY_TYPES) - set(ACTIVITY_BEFORE_REV2)
    platform = {"provider.added", "provider.key_set", "model.verified", "model.assigned"}  # ADR-121
    platform |= {"provider.deleted", "model.deleted"}  # the providers seal pass
    assert added - platform == {
        "proposal.decided",
        "story.edited",
        "story.deleted",
        "story.push_failed",
        "story.restored",  # layer 2
        "story.set_aside",  # ADR-127 (0038): « Laisser de côté » and « Reprendre »
        "story.taken_back",
    }


def test_layer_2_adds_the_card_the_po_did_on_a_page() -> None:
    """ADR-117 (5): a card closes « déjà fait par vous » (`done`), distinct from « périmée » (`stale`)."""
    assert vocabulary.PROPOSAL_STATUSES[:5] == ("waiting", "applied", "rejected", "stale", "done")


def test_layer_4a_adds_the_guided_card_rene_replaced() -> None:
    """ADR-113 (the owner's decision 4): René's own card closes the guided analysis's « remplacée », not
    « ignorée »; appended, so every older status keeps its place."""
    assert vocabulary.PROPOSAL_STATUSES == ("waiting", "applied", "rejected", "stale", "done", "replaced")


def test_every_proposal_status_has_its_words_for_rene_and_the_feed() -> None:
    """A card's status is said to the model (`PROPOSAL_STATUS`) and in the activity digest (`PROPOSAL_DONE`,
    every decided one): a status added without its words would fail a turn or a digest."""
    decided = set(vocabulary.PROPOSAL_STATUSES) - {"waiting"}
    assert set(PROPOSAL_STATUS) == set(vocabulary.PROPOSAL_STATUSES)
    assert set(PROPOSAL_DONE) == decided


@pytest.mark.parametrize(
    "values",
    [
        vocabulary.CHANGE_OPERATIONS,
        vocabulary.ACTIVITY_TYPES,
        vocabulary.NEED_ORIGINS,
        vocabulary.NEED_STATUSES,
        vocabulary.NEED_ASIDES,
        vocabulary.FEEDBACK_STATUSES,
        vocabulary.SEVERITIES,
        vocabulary.BUG_STATUSES,
        vocabulary.BUG_LIVES,
        vocabulary.STORY_KINDS,
        vocabulary.STORY_STATUSES,
    ],
)
def test_a_vocabulary_names_each_value_once(values: tuple[str, ...]) -> None:
    assert len(set(values)) == len(values)


def test_the_columns_hold_every_name_without_widening() -> None:
    """The operation columns are VARCHAR(12) since 0022 and the activity type VARCHAR(17) since 0019: rev 2's
    names fit, so its migrations only swap the CHECKs (a longer name would need the column widened too)."""
    assert max(len(v) for v in vocabulary.CHANGE_OPERATIONS) == 12
    assert max(len(v) for v in vocabulary.ACTIVITY_TYPES) == 17


@pytest.mark.parametrize(
    "enum",
    [models.ChangeOperation, models.ActivityType, models.StoryKind, models.NeedOrigin, models.BugStatus],
)
def test_a_stored_value_reads_back_as_its_member(enum: type[StrEnum]) -> None:
    for member in enum:
        assert enum(member.value) is member
        assert str(member) == member.value


def test_a_set_aside_need_is_later_or_excluded_both_of_them_statuses() -> None:
    assert set(vocabulary.NEED_ASIDES) < set(vocabulary.NEED_STATUSES)


def test_the_story_store_reads_the_story_statuses_of_the_vocabulary() -> None:
    """`app/stories/store.Status` is a third spelling of the list: kept equal until it imports this one."""
    from typing import get_args

    from app.stories.store import Status

    assert get_args(Status) == vocabulary.STORY_STATUSES


def test_triage_and_the_override_share_one_severity_list() -> None:
    from app.prioritization.rules import triage

    assert triage.Severity is vocabulary.Severity
