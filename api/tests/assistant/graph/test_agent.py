"""The agent step (`app/assistant/graph/agent.py`): the tools a turn binds, a what-if steered to
`simulate_ranking` alone in its first round, and the no-tool reminder, kept when the prefetch read
only a module named in passing."""

from app.assistant.graph.agent import steered
from app.assistant.graph.binding import UNSURE, bound_tools
from app.assistant.tools.sets.v2 import V2
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.wiki_canon import LIMITS_ID, PORTAL, WikiCanon
from tests.support.fakes import answer_json, tool_call


# ── The tools a turn binds ──────────────────────────────────────────────────────────────────────────────
def test_a_turn_binds_v2_and_tells_the_model_its_reader() -> None:
    chat = Chat(STOP, STOP, answer_json("Bonjour !"))
    chat.ask("Bonjour")

    assert [t["function"]["name"] for t in chat.model.tools[0]] == list(V2.reads)
    assert "`get_items` avant toi" in chat.system_seen(0) and "get_object" not in chat.system_seen(0)
    reminder = str(chat.model.seen[1][-1].content)
    assert "Tu n'as appelé aucun outil" in reminder and "list_items" in reminder


def test_a_what_if_offers_simulate_ranking_alone_in_its_first_round_then_every_tool() -> None:
    """Golden rebench of 2026-12-08 (132 q12): with the note alone, Gemma read the method four times and
    computed the move itself, refused twice. LM Studio ignores `tool_choice`, so code offers the one tool."""
    question = "Si l'effort de REQ-12 tombait à 1 point, passerait-elle dans le prochain sprint ?"
    chat = Chat(tool_call("simulate_ranking", changes=[{"request": "REQ-12", "effort_points": 1}]), STOP)
    chat.model.script.append(answer_json("Oui : [SSO SAML](REQ-12) entrerait dans le prochain sprint."))
    outcome = chat.ask(question)
    offered = [[t["function"]["name"] for t in tools] for tools in chat.model.tools]
    assert offered[0] == ["simulate_ranking"]  # the first round: the what-if's tool alone
    assert offered[1] == list(V2.reads)  # once it ran, every tool is back
    assert chat.runs.runs[outcome.run_id]["stats"]["steered"] == "simulate_ranking"


def test_a_message_that_is_not_a_what_if_is_offered_every_tool() -> None:
    chat = Chat(STOP, answer_json("[SSO SAML](REQ-12) est 2e."))
    outcome = chat.ask("Où en est REQ-12 dans le plan ?")
    assert [t["function"]["name"] for t in chat.model.tools[0]] == list(V2.reads)
    assert chat.runs.runs[outcome.run_id]["stats"]["steered"] is None


def test_the_steering_needs_simulate_ranking_bound_and_a_first_round() -> None:
    question = "Et si REQ-12 passait en Must ?"
    with_it = bound_tools(V2, False, None, UNSURE)
    assert list(steered(with_it, {"question": question, "rounds": 0})) == ["simulate_ranking"]
    assert steered(with_it, {"question": question, "rounds": 1}) == with_it  # after a round: all of them
    without = {k: v for k, v in with_it.items() if k != "simulate_ranking"}  # a skill without the tool
    assert steered(without, {"question": question, "rounds": 0}) == without


def test_a_module_read_for_a_word_of_the_question_keeps_the_reminder() -> None:
    """Golden after (run 1251): a word of the question prefetched a module, the reminder was skipped, and the
    answer came from the module's lines with no wiki search, missing the offer's quota. A module: context."""
    told = f"Le portail est en lecture seule ([{PORTAL.name} : limites connues](wiki:{LIMITS_ID}))."
    chat = Chat(STOP, STOP, answer_json(told), data=WikiCanon())

    chat.ask(f"Le {PORTAL.name.lower()} permet-il de modifier une tâche ?")

    assert [e["args"] for e in chat.events if e["type"] == "tool_call"] == [{"refs": [f"module:{PORTAL.id}"]}]
    reminder = str(chat.model.seen[1][-1].content)
    assert (
        reminder.startswith("Tu n'as appelé aucun outil")
        and "`search` : " in reminder
        and "`scope=wiki`" in reminder
    )
    assert chat.answers()[0]["fallback"] is False
