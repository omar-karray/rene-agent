"""The guided cleanup in René's chat (LT 5c, rev 2 layer 4b), offline on the cleanup's in-memory world
(`tests/cleanup/support.py`) with the router and the proposals on.

« fais le ménage dans le backlog » (the router's `cleanup`) loads « Organiser les demandes » and opens the
cleanup by code: the entry, then the first card, no model writing the answer. Then each card is answered by
its buttons or, inside the skill, by a typed word, one card at a time, through the cleanup's own session.
"""

import asyncio
from dataclasses import replace
from typing import Any

from app.assistant.checkpoint import read_focus, write_skill
from app.assistant.cleanup.port import CleanupPort
from app.assistant.graph.guide import guided_step, skill_context
from app.assistant.graph.state import AssistantContext
from app.assistant.guided.lines import BUSY_BY
from app.assistant.guided.moves import GuidedButton
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.sets.v2 import V2
from app.assistant.turn import TurnOutcome, run_turn
from app.cleanup import session
from app.cleanup.graph import CleanupContext
from app.runtime.guided.steps import BusyWhat
from tests.assistant.graph.test_tools_per_intent import intent_json
from tests.assistant.support.chat import THREAD, Chat
from tests.cleanup.support import World


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


class CleanupChat(Chat):
    """René's chat with the cleanup session of `world`, the router and the proposals on; `busy`: another run's
    reason."""

    def __init__(self, world: World, *script: Any) -> None:
        super().__init__(*script)
        self.world = world
        self.busy: BusyWhat | None = None

    def context(self) -> AssistantContext:
        async def opened() -> CleanupContext:
            return self.world.ctx

        port = CleanupPort(opened, lambda: self.busy)
        return replace(super().context(), cleanup=port, intent=True, writes=True)

    def press(self, text: str, **button: Any) -> TurnOutcome:
        pressed = GuidedButton(flow="cleanup", **button)
        return asyncio.run(run_turn(self.context(), THREAD, text, button=pressed))

    def step(self) -> dict[str, Any]:
        cleanup: dict[str, Any] = self.answers()[-1]["guided"]
        return cleanup

    def told(self) -> list[str]:
        return [t["line"] for t in self.step()["told"]]

    def text(self) -> str:
        return str(self.answers()[-1]["text"])

    def on_screen(self) -> int | None:
        view = run(session.session_view(self.world.ctx))
        return None if view.proposal_id is None else int(view.proposal_id)


def opened(world: World | None = None, *script: Any) -> CleanupChat:
    """A chat where the PO asked « fais le ménage dans le backlog »: the cleanup open on its first card."""
    chat = CleanupChat(world or World(), intent_json("change", action="cleanup"), *script)
    chat.ask("fais le ménage dans le backlog")
    return chat


def test_fais_le_menage_loads_organiser_and_opens_the_cleanup_by_code() -> None:
    chat = opened()

    assert run(read_focus(chat.saver, THREAD)).skill == "organiser"
    assert len(chat.model.seen) == 1  # the router's read only: code wrote the answer
    assert chat.step()["move"] == "open" and chat.told() == ["entry", "card"]
    assert chat.text().startswith("Je fais le ménage dans le backlog : 6 points à revoir (1 doublon, ")
    assert "Point 1 sur 6 · REQ-35 et REQ-34 disent la même chose" in chat.text()
    assert {"type": "request", "id": 35} in chat.answers()[-1]["refs"]


def test_a_typed_oui_applies_the_card_on_screen_and_shows_the_next() -> None:
    chat = opened()
    chat.ask("oui")

    assert chat.told() == ["decided", "card"] and len(chat.model.seen) == 1  # no model call for the step
    assert "C'est fait : REQ-35 a rejoint REQ-34." in chat.text()
    assert "Point 2 sur 6 · REQ-36 ne porte qu'un seul besoin" in chat.text()
    assert 35 not in {r.id for r in chat.world.memory.tables.requests.rows}


def test_a_typed_oui_on_a_pas_une_demande_card_asks_the_needs_fate_then_plus_tard_applies_it() -> None:
    chat = opened()
    chat.ask("oui")  # the merge
    chat.ask("oui")  # REQ-36's card: the PO chooses its need's fate

    assert chat.step()["refused"] == "choose" and chat.told() == []
    assert chat.text() == "Pour REQ-36, choisissez le sort de son besoin : « Sans suite » ou « Plus tard » ?"
    chat.ask("plus tard")
    assert "C'est fait : REQ-36 est retirée, son besoin gardé pour plus tard." in chat.text()
    assert 4 in chat.world.memory.tables.later


def test_the_buttons_answer_their_card_ignorer_is_remembered_passer_is_not() -> None:
    chat = opened()
    first = chat.on_screen()
    chat.press("Ignorer", action="reject", proposal_id=first)
    assert "Entendu, je laisse tout en l'état : rien n'a changé." in chat.text()

    second = chat.on_screen()
    chat.press("Passer", action="skip", proposal_id=second)
    assert "Point passé : il reviendra au prochain ménage." in chat.text()
    view = run(session.session_view(chat.world.ctx))
    assert (view.tally["rejected"], view.tally["skipped"]) == (1, 1)


def test_a_button_on_a_card_no_longer_on_screen_decides_nothing() -> None:
    chat = opened()
    first = chat.on_screen()
    chat.ask("oui")
    chat.press("Appliquer", action="apply", proposal_id=first)

    assert chat.step()["refused"] == "not_on_screen"
    assert chat.text().startswith("Cette carte n'est plus celle à l'écran")


def test_arreter_then_a_typed_reprendre_goes_back_to_the_card() -> None:
    chat = opened()
    card = chat.on_screen()
    chat.press("Arrêter", action="stop", proposal_id=card)
    assert chat.told() == ["stopped"]
    assert chat.text() == "Je m'arrête là : il reste 6 points. « Reprendre » revient où vous en étiez."

    chat.ask("reprendre")
    assert chat.told() == ["resumed", "card"]
    assert chat.text().startswith("Je reprends le ménage : point 1 sur 6.")
    assert chat.on_screen() == card


def test_reprendre_with_nothing_stopped_is_said() -> None:
    chat = opened()
    chat.press("Reprendre", action="resume")
    assert chat.step()["refused"] == "not_paused"
    assert chat.text() == "Le ménage n'est pas arrêté : rien à reprendre."


def test_a_step_while_another_run_rewrites_the_analysis_is_refused() -> None:
    chat = opened()
    chat.busy = "prioritize"
    chat.ask("oui")
    assert chat.step()["refused"] == "busy" and chat.on_screen() is not None
    assert chat.text() == BUSY_BY["prioritize"]


def test_the_whole_walk_ends_on_the_tally_and_the_cleanup_leaves_the_screen() -> None:
    chat = opened()
    for _ in range(10):
        if chat.on_screen() is None:
            break
        chat.press("Passer", action="skip", proposal_id=chat.on_screen())

    assert chat.told()[-1] == "done"
    assert "Le ménage est fait. Vos décisions : 6 passés." in chat.text()
    state = {"question": "oui", "guided_button": None, "focus": {"skill": "organiser"}, "cleanup_shown": None}
    assert guided_step(state, V2) is None  # a « oui » after the end is René's again


def test_nothing_to_tidy_is_said() -> None:
    world = World()
    world.memory.tables.requests.needs = []
    world.memory.tables.requests.rows = []
    world.memory.tables.themes.rows = []
    world.memory.tables.later.clear()
    chat = opened(world)
    assert chat.told() == ["nothing"]
    assert chat.text() == "Je ne vois rien à ranger : le backlog est en ordre."


def test_fais_le_menage_again_while_a_card_waits_shows_the_card_in_course() -> None:
    chat = opened()
    card = chat.on_screen()
    chat.model.script.append(intent_json("change", action="cleanup"))
    chat.ask("fais le ménage")
    assert chat.told() == ["current", "card"] and chat.on_screen() == card


def test_in_another_skill_fais_le_menage_switches_to_organiser_and_opens_the_cleanup() -> None:
    """No pin holds a skill (ADR-127 (2)): the cleanup asked in « Le point » loads « Organiser »."""
    chat = CleanupChat(World(), intent_json("change", action="cleanup"))
    run(write_skill(chat.context(), THREAD, "point"))
    chat.ask("fais le ménage dans le backlog")
    assert "guided" in chat.answers()[-1]
    assert run(read_focus(chat.saver, THREAD)).skill == "organiser"
    assert run(session.session_view(chat.world.ctx)).status != "idle"


def test_no_session_here_is_said() -> None:
    chat = CleanupChat(World())
    context = replace(chat.context(), cleanup=None)
    run(
        run_turn(context, THREAD, "Passer", button=GuidedButton(action="skip", proposal_id=1, flow="cleanup"))
    )
    assert chat.step()["refused"] == "unavailable"
    assert chat.text() == "Le ménage guidé n'est pas disponible ici."


def test_a_free_question_while_a_card_waits_is_told_where_the_cleanup_stands() -> None:
    chat = opened()
    notes, refs = run(skill_context(None, SKILLS["organiser"], chat.context().cleanup))
    assert notes == [
        "le ménage guidé du backlog attend la décision de la PO sur le point 1 sur 6 : REQ-35 et REQ-34 "
        "disent "
        "la même chose (proches à 95 %) : je propose de fusionner REQ-35 dans REQ-34."
    ]
    assert refs == {"request": [35, 34]}


def test_typed_words_inside_organiser_are_steps_only_while_a_cleanup_card_is_on_screen() -> None:
    on = {"question": "Passer", "guided_button": None, "focus": {"skill": "organiser"}, "cleanup_shown": 7}
    step = guided_step(on, V2)
    assert step is not None and (step.move, step.flow) == ("skip", "cleanup")
    assert guided_step({**on, "question": "Réanalyser"}, V2) is None  # the analysis's word, not the cleanup's
    assert guided_step({**on, "question": "Pourquoi cette fusion ?"}, V2) is None
    assert guided_step({**on, "cleanup_shown": None}, V2) is None


def test_a_crash_is_seen_and_reprendre_runs_the_cleanup_on() -> None:
    world = World()
    propose = world.changes.propose
    calls = {"n": 0}

    async def dying(*args: Any, **kwargs: Any) -> Any:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("the database went away")
        return await propose(*args, **kwargs)

    world.changes.propose = dying  # type: ignore[method-assign]
    chat = opened(world)
    assert chat.told() == ["crashed"]
    assert "« Reprendre » repart du même point" in chat.text()

    chat.press("Reprendre", action="resume")
    assert chat.told() == ["resumed", "card"] and chat.on_screen() is not None
