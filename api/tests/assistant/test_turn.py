"""A chat turn's run row: the prompts its calls sent, by name and version (`stats.prompts`)."""

from app.assistant.views import ANSWER, NUDGE, SYSTEM
from tests.assistant.support.chat import STOP, Chat
from tests.support.fakes import answer_json, tool_call


# ── The prompts a run sent (item 7 of E3, « before/after by data ») ──────────────────────────────────
def test_a_run_records_the_versions_of_the_prompts_its_calls_sent() -> None:
    plain = Chat(
        tool_call("search", scope="feedback", query="Gantt"), STOP, answer_json("Voir [FB-101](FB-101).")
    )
    outcome = plain.ask("Quels retours sur le Gantt ?")
    assert plain.runs.runs[outcome.run_id]["stats"]["prompts"] == {
        SYSTEM.name: SYSTEM.version,
        ANSWER.name: ANSWER.version,
    }
    reminded = Chat(STOP, STOP, answer_json("Bonjour."))
    outcome = reminded.ask("Bonjour")
    assert reminded.runs.runs[outcome.run_id]["stats"]["prompts"] == {
        SYSTEM.name: SYSTEM.version,
        NUDGE.name: NUDGE.version,
        ANSWER.name: ANSWER.version,
    }
