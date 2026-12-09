"""The `clarify` node: asks, by key and with no model call, which object a bare number names (ADR-060)."""

from app.assistant.graph.events import say
from app.assistant.graph.state import AssistantState, Context


async def clarify(state: AssistantState, runtime: Context) -> AssistantState:
    """The PO's bare number names several objects (« #382 »: a feedback and a request): code asks which, by
    key, with no model call (ADR-060). The candidates are the answer's refs, so the PO can open each."""
    asked = state["clarify"]
    assert asked is not None  # `prepare` routes here only with a question to ask
    shown = {
        "text": asked["text"],
        "refs": asked["refs"],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        "clarify": True,  # written by code: the web shows it without the model's colour
    }
    return await say(runtime.context, state["turn"], shown, None)
