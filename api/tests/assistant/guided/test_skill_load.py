"""« Analyser les retours » loaded by code (rev 2 L6.2), offline on the guided session's in-memory world
(`test_guided.py`) with the router and the proposals on.

An analysis asked in words (« analyse FB-5 », the router's `analyse` or `reanalyse`) loads the skill and
opens the session itself, as `/analyser FB-5` does: `guide` answers by code, no model writes it. No change
says a line (ADR-127 (1)) and no skill is pinned: in another skill, the analysis switches. A skill code loads
on another action gets the skill's state in the same turn, before its tools are bound
(`guide.skill_context`), as when the PO started it themselves.
"""

import asyncio
from dataclasses import replace
from typing import Any

import pytest

from app.analysis.guided import session
from app.assistant.checkpoint import read_entries, read_focus, write_skill
from app.assistant.graph.state import AssistantContext
from app.assistant.skills.registry import SKILLS
from tests.analysis.support.guided import SMS, TWO, World
from tests.assistant.graph.test_tools_per_intent import intent_json
from tests.assistant.guided.test_guided import GuidedChat, set_subject
from tests.assistant.support.chat import STOP, THREAD
from tests.assistant.support.skills import shipped
from tests.support.fakes import answer_json

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


class RoutedGuidedChat(GuidedChat):
    """The guided session of `world`, with the router (`ASSISTANT_INTENT`) and the proposals on."""

    def context(self) -> AssistantContext:
        return replace(super().context(), intent=True, writes=True)

    def skills(self) -> list[str | None]:
        """The skill entries' names, in order (an entry has no line, ADR-127 (1))."""
        entries = [e for e in run(read_entries(self.saver, THREAD)) if e["kind"] == "skill"]
        assert all("line" not in e for e in entries)
        return [e["name"] for e in entries]

    def intent(self) -> dict[str, Any]:
        return next(e for e in self.events if e["type"] == "intent")


def test_analyse_fb_n_in_words_loads_the_skill_and_opens_the_session_on_it_by_code() -> None:
    chat = RoutedGuidedChat(World(), intent_json("change", action="analyse"))
    chat.ask("analyse FB-5 stp")  # the newest: opened first, as `/analyser FB-5` would

    view = run(session.session_view(chat.world.ctx))
    assert (view.status, view.feedback_id) == ("waiting", 5)
    assert run(read_focus(chat.saver, THREAD)).skill == "analyser"
    assert chat.skills() == ["analyser"]
    assert len(chat.model.seen) == 1  # the router's read only: code wrote the answer
    assert chat.step()["move"] == "open" and "FB-5" in chat.text()
    assert (chat.intent()["action"], chat.intent()["route"]) == ("analyse", "guided")


def test_lance_l_analyse_opens_the_session_on_its_own_queue() -> None:
    chat = RoutedGuidedChat(World(TWO, SMS), intent_json("change", action="analyse"))
    chat.ask("vas-y, on attaque les retours")

    view = run(session.session_view(chat.world.ctx))
    assert view.status == "waiting" and len(chat.model.seen) == 1


def test_an_analysis_read_inside_the_skill_opens_the_session_with_no_switch() -> None:
    chat = RoutedGuidedChat(World(TWO, SMS), intent_json("change", action="reanalyse"))
    run(write_skill(chat.context(), THREAD, "analyser"))
    chat.ask("relis FB-1 stp")

    assert chat.skills() == [] and chat.step()["move"] == "open"


def test_in_another_skill_an_analysis_in_words_switches_and_opens_the_session() -> None:
    """No pin holds a skill (ADR-127 (2)): « analyse FB-1 » in « Organiser » loads the analysis skill."""
    chat = RoutedGuidedChat(World(TWO, SMS), intent_json("change", action="analyse"))
    run(write_skill(chat.context(), THREAD, "organiser"))
    chat.ask("analyse FB-1 stp")

    assert run(session.session_view(chat.world.ctx)).status == "waiting"
    assert run(read_focus(chat.saver, THREAD)).skill == "analyser"
    assert chat.skills() == ["analyser"] and chat.intent()["route"] == "guided"


def test_an_unclear_or_low_read_opens_nothing() -> None:
    for answer in (intent_json("change", action="unclear"), intent_json("change", "low", action="analyse")):
        chat = RoutedGuidedChat(World(TWO, SMS), answer, STOP, answer_json("Que voulez-vous en faire ?"))
        chat.ask("et FB-1 alors")

        assert run(session.session_view(chat.world.ctx)).status == "idle"
        assert run(read_focus(chat.saver, THREAD)).skill is None and chat.skills() == []


def test_a_skill_code_loads_gives_rene_the_session_s_state_in_the_same_turn() -> None:
    """Point 4 (owner, 2026-12-11), on a copy of the skill loaded by an action that opens no session (the
    shipped one loads on an analysis only, which `guide` answers)."""
    with shipped(replace(SKILLS["analyser"], loads_on=("exclude",))):
        chat = RoutedGuidedChat(
            World(TWO, SMS),
            intent_json("change", action="exclude"),
            STOP,
            answer_json("Je regarde ce retour avec vous."),
        )
        chat.ask("/analyser")  # a card waits
        run(write_skill(chat.context(), THREAD, None))  # the PO left the skill; the session waits
        chat.ask("sors FB-101 de l'analyse")

        assert run(read_focus(chat.saver, THREAD)).skill == "analyser"
        note = chat.screen_seen(1)  # the agent's call, after the router's read
        assert "le code a chargé la compétence « Analyser les retours »" in note
        assert "analyse guidée" in note and "Retour 1 sur 2 · FB-1" in note


def test_an_analysis_in_words_naming_no_feedback_starts_on_the_subject_s() -> None:
    """René logic 2 (the owner's thread): the feedback they chose as the subject first, then the queue."""
    chat = RoutedGuidedChat(World(), intent_json("change", action="analyse"))
    set_subject(chat, 5)
    chat.ask("vas-y, on attaque les retours")
    view = run(session.session_view(chat.world.ctx))
    assert (view.status, view.feedback_id) == ("waiting", 5)
    assert view.progress is not None and view.progress.total == 5  # the rest of the queue after it
    assert chat.step()["asked"] is None
