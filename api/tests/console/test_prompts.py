"""Console "Prompts" (TC.8): the files, where they are used, the call log through a fake reader. Offline."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.console.prompt_usage import USAGES
from app.console.prompts import CallMatch, CallRef, PromptCalls, SqlPromptLogReader, get_prompt_log_reader
from app.core.prompts import load_prompt
from app.db.models import LlmCall, Run
from app.main import app

AT = datetime(2026, 12, 4, 9, 30, tzinfo=UTC)


class FakeLog:
    """Three calls of `read_feedback` in run 61, the last a retry; nothing else."""

    def __init__(self) -> None:
        self.matches: list[tuple[CallMatch, int]] = []

    async def calls(self, match: CallMatch, recent: int) -> PromptCalls:
        self.matches.append((match, recent))
        if ("analyze", "read_feedback") in match.pairs:
            refs = [
                CallRef(call_id=9 - n, run_id=61, graph="analyze", node="read_feedback", seq=3 - n, at=AT)
                for n in range(3)
            ]
            return PromptCalls(total=3, recent=refs[:recent])
        if match.opening and match.opening.startswith("Ta réponse précédente"):
            ref = CallRef(call_id=9, run_id=61, graph="analyze", node="read_feedback", seq=3, at=AT)
            return PromptCalls(total=1, recent=[ref])
        return PromptCalls(total=0, recent=[])


@pytest.fixture
def log() -> Iterator[FakeLog]:
    fake = FakeLog()
    app.dependency_overrides[get_prompt_log_reader] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_prompt_log_reader, None)


def test_the_list_has_every_prompt_in_pipeline_order_with_its_use_and_calls(log: FakeLog) -> None:
    body = TestClient(app).get("/console/prompts").json()
    assert [p["name"] for p in body] == [u.prompt for u in USAGES]
    extract = body[0]
    read = load_prompt("read_feedback")
    assert extract["name"] == "read_feedback" and extract["version"] == read.version
    assert extract["history"] == list(read.history) and extract["history"][0].startswith("v1 ")
    assert (extract["graph"], extract["nodes"], extract["schema_name"]) == (
        "analyze",
        ["read_feedback"],
        "FeedbackReading",
    )
    assert (extract["matched_by"], extract["calls"]) == ("node", 3)
    assert extract["last_call"] == {
        "call_id": 9,
        "run_id": 61,
        "graph": "analyze",
        "node": "read_feedback",
        "seq": 3,
        "at": "2026-12-04T09:30:00Z",
    }
    assert all(recent == 1 for _, recent in log.matches)  # the list asks for the last call only


def test_prompts_outside_the_log_or_sent_as_messages_say_so(log: FakeLog) -> None:
    body = {p["name"]: p for p in TestClient(app).get("/console/prompts").json()}
    retry, baseline, nudge = body["retry_invalid_output"], body["baseline_agent"], body["assistant_nudge"]
    assert (retry["scope"], retry["version"], retry["matched_by"], retry["calls"]) == (
        "shared",
        None,
        "message",
        1,
    )
    assert (baseline["scope"], baseline["matched_by"], baseline["calls"], baseline["last_call"]) == (
        "eval",
        None,
        None,
        None,
    )
    assert (nudge["sent_as"], nudge["matched_by"], nudge["calls"], nudge["last_call"]) == (
        "message",
        "message",
        0,
        None,
    )


def test_the_detail_has_the_texts_the_slots_the_schema_and_the_last_calls(log: FakeLog) -> None:
    body = TestClient(app).get("/console/prompts/draft_story").json()
    assert body["system"].startswith("Tu ") and "<!--" not in body["system"] + body["user"]
    assert "<demande>\n{demande}\n</demande>" in body["user"]
    slots = {s["name"]: s for s in body["slots"]}
    assert slots["modules"] == {
        "name": "modules",
        "part": "system",
        "untrusted": False,
        "customer": False,
        "source": None,
        "delimiter": None,
    }
    assert (slots["demande"]["untrusted"], slots["demande"]["customer"], slots["demande"]["delimiter"]) == (
        True,
        True,
        "demande",
    )
    assert slots["retours"]["delimiter"] == "retour_client"  # rendered by code, not in the file
    assert (
        body["output_schema"]["title"] == "StoryDraft"
        and "acceptance_criteria" in body["output_schema"]["properties"]
    )
    assert body["recent_calls"] == []
    assert log.matches[-1] == (CallMatch(pairs=(("stories", "draft"),)), 10)


def test_the_detail_lists_the_last_calls_newest_first(log: FakeLog) -> None:
    body = TestClient(app).get("/console/prompts/read_feedback").json()
    assert [c["seq"] for c in body["recent_calls"]] == [3, 2, 1]


def test_the_retry_is_one_message_with_no_instructions(log: FakeLog) -> None:
    body = TestClient(app).get("/console/prompts/retry_invalid_output").json()
    assert body["system"] is None and "{error}" in body["user"] and body["output_schema"] is None
    assert [(s["name"], s["untrusted"], s["customer"]) for s in body["slots"]] == [("error", True, False)]


def test_an_unknown_prompt_is_404(log: FakeLog) -> None:
    assert TestClient(app).get("/console/prompts/nope").status_code == 404


def sql(match: CallMatch) -> str:
    query = select(LlmCall.id).join(Run, Run.id == LlmCall.run_id).where(SqlPromptLogReader._where(match))
    return str(query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_calls_are_matched_by_graph_and_node_or_by_a_human_message_opening() -> None:
    by_node = sql(CallMatch(pairs=(("analyze", "read_feedback"),)))
    assert "(run.graph, llm_call.node) IN (('analyze', 'read_feedback'))" in by_node
    by_message = sql(CallMatch(opening="Tu n'as appelé aucun outil."))
    assert "jsonb_array_elements(llm_call.messages)" in by_message
    assert "(m.value ->> 'role') = 'human'" in by_message
    assert "starts_with(m.value ->> 'content', 'Tu n''as appelé aucun outil.')" in by_message
