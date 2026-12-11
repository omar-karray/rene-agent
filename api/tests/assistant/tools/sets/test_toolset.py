"""A tool set (`app/assistant/tools/sets/toolset.py`): what it binds with writes off and on, and a set
whose reminder lines miss a reader fails to build."""

from dataclasses import replace

import pytest

from app.assistant.tools.sets.toolset import SKILL_TOOLS
from app.assistant.tools.sets.v2 import V2


# ── Tool budget ──────────────────────────────────────────────────────────────────────────────────────
def test_the_base_set_binds_eight_tools_and_thirteen_with_writes_on() -> None:
    """ADR-112: the base proposals are a rename, a priority, a need placed, a request created and (rev 2 layer
    5) a feedback taken out of the analysis or brought back."""
    assert len(V2.bound(False)) == 8 and "simulate_ranking" in V2.bound(False)
    assert set(V2.bound(True)) - set(V2.bound(False)) == {
        "propose_rename",
        "propose_priority",
        "propose_place",
        "propose_create",
        "propose_feedback_change",
    }
    assert not set(SKILL_TOOLS) & set(V2.bound(True))  # merge, theme, need, bug…: inside a skill only


def test_a_tool_set_with_a_reader_the_reminder_does_not_name_fails_to_build() -> None:
    gists = {k: v for k, v in V2.gists.items() if k != "search"}
    with pytest.raises(ValueError, match="one gist per read tool"):
        replace(V2, gists=gists)
