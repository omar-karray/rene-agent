"""`strip_thought` (ADR-121): Gemma's plain-text `<thought>` removed, whole or streamed in any cut."""

import json

import httpx2
import pytest

from app.core.llm.adapters.openai_compatible import StreamFiltering
from app.core.llm.quirks import ThoughtFilter, stream_stage, strip_thought

ANSWER = '<thought>The PO asks for the tide. I call the tool.</thought>\n\n{"time": "06:42"}'


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def test_a_whole_answer_keeps_only_what_follows_the_thought() -> None:
    assert strip_thought(ANSWER) == '{"time": "06:42"}'
    assert strip_thought("no thought here") == "no thought here"
    assert strip_thought("a <thought>x</thought> b <thought>y</thought>c") == "a b c"
    assert strip_thought("2 < 3 and <thou") == "2 < 3 and <thou"  # never a tag: text after all
    assert strip_thought("answer <thought>cut short") == "answer "


@pytest.mark.parametrize("size", [1, 2, 3, 5, 8, 13])
def test_a_streamed_answer_gives_the_same_text_however_it_is_cut(size: int) -> None:
    f = ThoughtFilter()
    pieces = [ANSWER[i : i + size] for i in range(0, len(ANSWER), size)]

    assert "".join(f.feed(p) for p in pieces) + f.flush() == '{"time": "06:42"}'


@pytest.mark.anyio
async def test_the_transport_strips_a_streamed_answer_cut_inside_its_tags() -> None:
    """Server-sent events as an OpenAI-compatible endpoint streams them, each delta 4 characters."""
    pieces = [ANSWER[i : i + 4] for i in range(0, len(ANSWER), 4)]
    events = [{"choices": [{"index": 0, "delta": {"content": p}, "finish_reason": None}]} for p in pieces]
    events.append({"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
    stream = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"

    def server(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    stage = stream_stage(["strip_thought"])
    assert stage is not None
    async with httpx2.AsyncClient(transport=StreamFiltering(httpx2.MockTransport(server), stage)) as http:
        response = await http.post("http://g.test/v1/chat/completions", json={})
        lines = [line async for line in response.aiter_lines()]

    data = [json.loads(line[5:]) for line in lines if line.startswith("data:") and "[DONE]" not in line]
    text = "".join(c["choices"][0]["delta"].get("content", "") for c in data)
    assert text == '{"time": "06:42"}' and "data: [DONE]" in lines
