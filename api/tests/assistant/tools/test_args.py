"""Tool arguments (`app/assistant/tools/args.py`): compact schemas that keep what the model reads, `ref`
read as `request` on the tools acting on one request (ADR-100), and an invalid call told in French by
its place, with the fields accepted."""

from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from app.assistant.tools.args import CompactArgs, compact_schema, invalid_args
from app.assistant.tools.readers.simulate import SimulateRankingArgs
from app.assistant.tools.sets.v2 import V2_TOOLS, StoryArgs
from app.assistant.tools.writes.organise import ProposeDeleteArgs, ProposeMoveArgs
from app.assistant.tools.writes.priority import ProposePriorityArgs

# ── A refused call, said plainly; `ref` read for `request` (ADR-100) ───────────────────────────────
# Each tool acting on one request, with its other required arguments (any valid value).
SINGLE_REQUEST: dict[str, tuple[type[BaseModel], dict[str, Any]]] = {
    "propose_priority": (ProposePriorityArgs, {"moscow": "must", "note": "Urgent pour un client."}),
    "draft_story": (StoryArgs, {}),
    "propose_move": (ProposeMoveArgs, {"theme": "TH-1"}),
}


# ── The schemas: compact, and what they cost ────────────────────────────────────────────────────────
def test_a_compact_schema_keeps_what_the_model_reads_and_drops_the_rest() -> None:
    class Args(CompactArgs):
        title: str | None = None  # a field named « title » is a field, not a schema title
        days: int | None = None
        kind: str = "bug"

    schema = Args.model_json_schema()
    assert "title" not in schema and set(schema["properties"]) == {"title", "days", "kind"}
    assert schema["properties"]["days"] == {"type": "integer"}  # no `anyOf null`, no `default: null`
    assert schema["properties"]["kind"] == {"type": "string", "default": "bug"}  # a real default stays
    assert compact_schema({"anyOf": [{"type": "string"}, {"type": "null"}], "title": "X"}) == {
        "type": "string"
    }
    with pytest.raises(ValidationError):
        Args.model_validate({"other": 1})  # still strict


@pytest.mark.parametrize("name", sorted(SINGLE_REQUEST))
def test_a_tool_on_one_request_reads_ref_as_request_and_its_schema_still_says_request(name: str) -> None:
    args, others = SINGLE_REQUEST[name]
    properties = args.model_json_schema()["properties"]
    assert "request" in properties and "ref" not in properties
    assert args.model_validate({"ref": "REQ-240", **others}) == args.model_validate(
        {"request": "REQ-240", **others}
    )


def test_a_delete_names_a_request_or_a_theme_as_ref_and_still_reads_request() -> None:
    properties = ProposeDeleteArgs.model_json_schema()["properties"]
    assert "ref" in properties and "request" not in properties
    assert ProposeDeleteArgs.model_validate({"request": "REQ-240"}).ref == "REQ-240"
    assert ProposeDeleteArgs.model_validate({"ref": "TH-3"}).ref == "TH-3"


def test_a_what_if_s_change_reads_ref_as_request_gemma_s_call_of_session_136() -> None:
    gemma = SimulateRankingArgs.model_validate({"changes": [{"effort_points": 2, "ref": "REQ-240"}]})
    assert gemma.changes[0].request == 240
    change = SimulateRankingArgs.model_json_schema()["$defs"]["HypotheticalChange"]["properties"]
    assert "request" in change and "ref" not in change


def test_an_invalid_call_is_told_in_french_which_field_is_missing_unknown_and_accepted() -> None:
    args = V2_TOOLS["simulate_ranking"].spec.args
    with pytest.raises(ValidationError) as e:
        args.model_validate({"changes": [{"effort_points": 2, "req": "REQ-240"}]})
    assert invalid_args(args, e.value) == (
        "champ manquant : changes.0.request (la demande, REQ-<n>) ; champ inconnu : changes.0.req ; "
        "champs acceptés (changes : request, impact_level, effort_points, moscow)"
    )


def test_an_invalid_value_is_told_by_its_place_and_lists_no_fields() -> None:
    class Top(BaseModel):
        top: int

    with pytest.raises(ValidationError) as e:
        Top.model_validate({"top": "beaucoup"})
    said = invalid_args(Top, e.value)
    assert said.startswith("top : ") and "champs acceptés" not in said and "pydantic.dev" not in said
