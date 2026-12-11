"""`propose_bug_change` (ADR-119, plan LB.1) and `propose_feedback_change` (ADR-113, plan L4.3): a bug's
status, the PO's severity beside code's, « ce n'est pas un bug »; a feedback out of the analysis or back
in. Each is a proposal the PO decides, built as the typed `/changes` args of its operation."""

from typing import Any

import pytest

from app.changes.ops.bug_severity import BugSeverityArgs
from app.changes.ops.bug_status import BugStatusArgs
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.include import IncludeArgs
from app.changes.ops.reclassify import ReclassifyArgs
from tests.assistant.support.proposing import proposing_env, recorded
from tests.assistant.support.turn_tools import refusal, run

NOTE = "Limite connue, documentée dans le wiki"


@pytest.mark.parametrize(
    ("args", "built"),
    [
        ({"op": "status", "status": "to_fix"}, BugStatusArgs(request=14, status="to_fix")),
        (
            {"op": "status", "status": "wont_fix", "note": NOTE},
            BugStatusArgs(request=14, status="wont_fix", note=NOTE),
        ),
        (
            {"op": "severity", "severity": "S1", "note": NOTE},
            BugSeverityArgs(request=14, severity="S1", note=NOTE),
        ),
        ({"op": "reclassify", "kind": "feature"}, ReclassifyArgs(request=14, kind="feature")),
    ],
)
def test_a_bug_change_is_built_as_its_operation_and_waits_for_the_po(
    args: dict[str, Any], built: Any
) -> None:
    tool_env, memory = proposing_env()
    result = run("propose_bug_change", {"request": "REQ-14", **args}, tool_env)
    assert result.proposal_id is not None and result.refs == {"request": [14]}
    assert recorded(memory)[1] == built and memory.entries == []


@pytest.mark.parametrize(
    ("args", "said"),
    [
        ({"request": "REQ-14", "op": "status"}, "status : donne"),
        ({"request": "REQ-14", "op": "status", "status": "wont_fix"}, "la raison de la PO"),
        ({"request": "REQ-14", "op": "reclassify"}, "reclassify : donne"),
        ({"request": "REQ-12", "op": "status", "status": "to_fix"}, "pas un bug"),  # a feature is ranked
    ],
)
def test_a_bug_change_is_refused_in_french(args: dict[str, Any], said: str) -> None:
    tool_env, memory = proposing_env()
    assert said in refusal("propose_bug_change", args, tool_env)
    assert memory.tables.proposals == {}


def test_a_feedback_goes_out_of_the_analysis_and_comes_back() -> None:
    tool_env, memory = proposing_env()
    result = run("propose_feedback_change", {"op": "exclude", "feedback": "FB-101"}, tool_env)
    assert result.data["operation"] == "sortir de l'analyse" and result.refs == {"feedback": [101]}
    assert recorded(memory)[1] == ExcludeArgs(feedback=101)

    memory.tables.out.add(102)
    tool_env, memory = proposing_env(memory)
    memory.tables.proposals.clear()
    run("propose_feedback_change", {"op": "include", "feedback": "FB-102"}, tool_env)
    assert recorded(memory)[1] == IncludeArgs(feedback=102)


def test_a_feedback_she_never_named_is_never_taken_out() -> None:
    tool_env, memory = proposing_env(writable={"request": frozenset({11})})
    assert "FB-101" in refusal("propose_feedback_change", {"op": "exclude", "feedback": "FB-101"}, tool_env)
    assert memory.tables.proposals == {}
