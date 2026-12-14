"""Tool-set names (`app/assistant/tools/sets/names.py`, ADR-110): a choice that names a retired set runs
`v2`, an unknown name is refused; a record keeps the name that ran; the set's revision."""

import pytest
from pydantic import ValidationError

from app.assistant.graph.state import AssistantContext
from app.assistant.tools.readers.activity import SPEC as ACTIVITY_SPEC
from app.assistant.tools.readers.activity import get_activity
from app.assistant.tools.sets.names import stored_toolset
from app.assistant.tools.sets.registry import TOOLSETS
from app.assistant.tools.sets.v2 import ACTIVITY, V2
from app.core.settings import Settings


def test_the_flag_runs_v2_and_a_retired_name_chosen_runs_it_too() -> None:
    """TC.35 (ADR-110): v2, the six general tools, is René's one set. A choice that names a retired set
    (`v1`, `classic`, `six`) runs v2, silently; an unknown name is still refused. The graph's own default is
    v2 too."""
    assert Settings.model_fields["assistant_tools"].default == "v2"
    for retired in ("v1", "classic", "six", "v2"):
        assert Settings.model_validate({"assistant_tools": retired}).assistant_tools == "v2", retired
    with pytest.raises(ValidationError):
        Settings.model_validate({"assistant_tools": "nine"})
    assert AssistantContext.__dataclass_fields__["toolset"].default is V2
    assert list(V2.reads) == [
        "get_items",
        "list_items",
        "count_items",
        "search",
        "get_method",
        "get_activity",
        "simulate_ranking",
        "draft_story",
    ]  # René v2.3: eight with writes off, ten with them on (ADR-091)
    assert ACTIVITY.spec is ACTIVITY_SPEC and ACTIVITY.run is get_activity  # P4's tool, shared by both sets


def test_the_env_names_a_set_by_its_old_name_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ASSISTANT_TOOLS", "classic")
    assert Settings().assistant_tools == "v2"  # retired: today's set runs
    monkeypatch.setenv("ASSISTANT_TOOLS", "six")
    assert Settings().assistant_tools == "v2"


def test_the_set_has_its_name_and_its_revision_and_records_keep_theirs() -> None:
    """ADR-084: v2.0 ADR-068's six, v2.1 lane E5's, v2.2 lane v2.2's, v2.3 ADR-091's, v2.4 ADR-099's, v2.5
    its amendment, v2.6 ADR-100, v2.7 ADR-112, v2.8 rev 2 layer 5, v2.9 rev 2 layer 4b, v2.10 ADR-125. v1.0,
    the classic set, is gone (TC.35); records that say it ran keep it."""
    assert [(s.name, s.revision) for s in TOOLSETS.values()] == [("v2", "v2.10")]
    assert all(s.revision.startswith(f"{s.name}.") for s in TOOLSETS.values())
    # a stored record's set (a run's stats, the bench's join): an old name read as what it meant, never v2
    assert [stored_toolset(v) for v in ("v1", "six", "classic", "v2", "", None, "other")] == [
        "v1",
        "v2",
        "v1",
        "v2",
        None,
        None,
        "other",
    ]
