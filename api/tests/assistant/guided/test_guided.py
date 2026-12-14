"""« Analyser les retours » (TC.37): the guided analysis as a René skill driven by code, offline.

The chat runs on a scripted chat model (`Chat`); the guided session is the real one (graph, session layer,
change service) on the fake analysis world of `tests/analysis/guided/test_guided.py` (five unread feedback,
fake reading and writing models, an in-memory checkpointer). What a test checks: which messages code runs as a
step with no chat-model call, what the step leaves in the thread (the text code wrote, the data the chat
draws), the session's state, and that the Flux panel's routes and the chat move one session.
"""

import asyncio
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage

from app.analysis.guided import session
from app.analysis.guided.graph import GuidedContext
from app.analysis.guided.routes import get_guided_context, refuse_while_busy
from app.assistant.checkpoint import read_focus, read_thread, write_skill
from app.assistant.graph.build import GRAPH, compiled, thread_config
from app.assistant.graph.state import AssistantContext
from app.assistant.guided.lines import BUSY_BY
from app.assistant.guided.moves import GuidedButton, Step, session_word, step_of
from app.assistant.guided.port import SessionPort
from app.assistant.memory.focus import Focus
from app.assistant.memory.history import CODE_SAID
from app.assistant.refs import ObjectRef
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2
from app.assistant.turn import TurnOutcome, run_turn
from app.runtime.guided.steps import BUSY_DETAIL, BusyWhat
from tests.analysis.support.guided import FLAGGED, PRAISE, SMS, TWO, World
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.support.fakes import answer_json

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


class GuidedChat(Chat):
    """René's chat with the guided session of `world` (the Flux panel's), and `busy`: another run's reason."""

    def __init__(self, world: World, *script: Any) -> None:
        super().__init__(*script)
        self.world = world
        self.busy: BusyWhat | None = None

    def context(self) -> AssistantContext:
        async def opened() -> GuidedContext:
            return self.world.ctx

        return replace(super().context(), guided=SessionPort(opened, lambda: self.busy))

    def press(self, text: str, **button: Any) -> TurnOutcome:
        """A button of a guided entry: the message's words and the button's step."""
        context = self.context()
        return asyncio.run(run_turn(context, THREAD, text, button=GuidedButton(**button)))

    def step(self) -> dict[str, Any]:
        """The last answer's guided data, as the chat draws it."""
        guided: dict[str, Any] = self.answers()[-1]["guided"]
        return guided

    def text(self) -> str:
        return str(self.answers()[-1]["text"])


def chat_on(*texts: str, script: tuple[Any, ...] = ()) -> GuidedChat:
    return GuidedChat(World(*texts), *script)


def set_subject(chat: GuidedChat, feedback_id: int) -> None:
    """The thread's subject, as the PO's chip or the panel they opened sets it (René logic 2)."""
    focus = Focus(primary=ObjectRef("feedback", feedback_id))
    graph = compiled(chat.saver)
    asyncio.run(graph.aupdate_state(thread_config(THREAD), {"focus": focus.to_state()}, as_node="answer"))


# ── What a message asks: code reads it, never the model ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("message", "in_skill", "move"),
    [
        ("/analyser", False, "open"),
        ("/analyser", True, "open"),
        ("/analyser FB-3", False, "open"),
        ("oui", True, "apply"),
        ("Oui !", True, "apply"),
        ("non", True, "reject"),
        ("Passer", True, "skip"),
        ("Arrêter", True, "stop"),
        ("reprendre", True, "resume"),
        ("oui", False, None),  # outside the skill, a « oui » is René's (his own proposals, his offer)
        ("Passer", False, None),
        ("Pourquoi ce besoin irait dans cette demande ?", True, None),  # a question: René answers
        ("Oui, mais pourquoi ?", True, None),  # a decision is the whole message
    ],
)
def test_a_step_is_the_command_or_inside_the_skill_a_whole_typed_word(
    message: str, in_skill: bool, move: str | None
) -> None:
    command = message.startswith("/analyser")
    step = step_of(message, None, command=command, in_skill=in_skill)
    assert (None if step is None else step.move) == move


def test_the_feedback_keys_after_the_command_are_the_whole_queue_in_order() -> None:
    """Rev 2 layer 4a: the named feedback only, in order, each once."""
    one = Step(move="open", first=412, named=[412])
    assert step_of("/analyser FB-412", None, command=True, in_skill=False) == one
    two = step_of("/analyser FB-17 FB-412 FB-17", None, command=True, in_skill=False)
    assert two == Step(move="open", first=17, named=[17, 412])
    assert step_of("/analyser", None, command=True, in_skill=False) == Step(move="open")
    not_feedback = step_of("/analyser CAD-12", None, command=True, in_skill=False)
    assert not_feedback == Step(move="open")  # a backlog key is not a feedback


def test_a_button_names_its_card_and_only_edit_carries_a_title() -> None:
    assert step_of(
        "Appliquer", GuidedButton(action="apply", proposal_id=4), command=False, in_skill=False
    ) == (Step(move="apply", proposal_id=4))
    assert GuidedButton(action="resume").proposal_id is None
    for bad in (
        {"action": "apply"},  # which card?
        {"action": "resume", "proposal_id": 4},
        {"action": "edit", "proposal_id": 4},  # an edit without its title
        {"action": "reject", "proposal_id": 4, "title": "x"},
    ):
        with pytest.raises(ValueError):
            GuidedButton(**bad)
    assert session_word("On reprend") == "resume" and session_word("passer ce retour, svp") is None


def test_the_skill_binds_its_need_tools_and_the_base_proposals_and_the_graph_routes_its_steps_to_code() -> (
    None
):
    """ADR-112 (amends ADR-103's « read tools only »): inside `/analyser` René corrects a need, and keeps the
    base proposals (place a need, create a request, take a feedback out…); the PO decides each card."""
    skill = SKILLS["analyser"]
    assert skill.title == "Analyser les retours"
    assert set(skill.tools) & set(SKILL_TOOLS) == {"propose_need_change"}
    assert "propose_feedback_change" in WRITE_TOOLS  # a base proposal since rev 2 layer 5
    bound = V2.bound(True, skill.tools)
    assert set(WRITE_TOOLS) <= set(bound) and list(bound)[: len(skill.tools)] == list(skill.tools)
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert {("prepare", "guide"), ("guide", "__end__")} <= edges


# ── The command, the typed decisions, a question in between ────────────────────────────────────────


def test_the_command_with_a_key_starts_the_session_on_that_feedback() -> None:
    chat = chat_on()
    chat.ask("/analyser FB-5")  # the newest: without the key, it would be read last

    view = run(session.session_view(chat.world.ctx))
    assert (view.status, view.feedback_id) == ("waiting", 5)
    assert view.progress is not None and view.progress.taken == 1
    assert chat.model.seen == []


def test_the_command_starts_the_session_by_code_with_no_chat_model_call() -> None:
    chat = chat_on()
    outcome = chat.ask("/analyser")

    assert chat.model.seen == []  # no chat-model call: code started it
    view = run(session.session_view(chat.world.ctx))
    assert (view.status, view.feedback_id) == ("waiting", 1)
    step = chat.step()
    assert (step["move"], step["refused"], step["view"]["proposal_id"]) == ("open", None, view.proposal_id)
    assert "seen" not in step["view"]  # the panel's list, not the thread's
    assert chat.text().startswith(
        "J'analyse les 5 nouveaux retours.\nJ'ai analysé FB-1 : j'y trouve 1 besoin.\nRetour 1 sur 5 · FB-1"
    )
    assert "En attente de votre décision : créer la demande « Notifications par SMS »" in chat.text()
    answer = chat.answers()[-1]
    assert (answer["provider"], answer["fallback"], answer["refs"]) == (
        None,
        False,
        [{"type": "feedback", "id": 1}],
    )
    focus = run(read_focus(chat.saver, THREAD))
    assert (focus.skill, focus.primary) == ("analyser", ObjectRef("feedback", 1))
    stats = chat.runs.runs[outcome.run_id]["stats"]
    assert stats["guided"]["move"] == "open" and stats["guided"]["status"] == "waiting"
    assert stats["guided"]["run_id"] == step["view"]["run_id"] == 1  # the step's own run, in the console
    assert 1 in chat.world.runs.runs
    # a status line while the step runs (the chat says René is at work): no tool chip, no model
    assert {"type": "status", "phase": "tool", "tool": "guided_analysis"} in chat.events


def test_oui_applies_the_proposal_on_screen_through_the_session_then_the_next_one_waits() -> None:
    chat = chat_on()
    chat.ask("/analyser")
    chat.ask("oui")

    assert chat.model.seen == []
    assert chat.world.titles() == {"Notifications par SMS": chat.world.need_of(1)}
    (entry,) = chat.world.changes_store.entries
    assert (entry.actor, entry.via, entry.operation) == ("rene", "screen", "create")  # the session applied it
    assert chat.text().startswith(
        "C'est fait : la demande « Notifications par SMS » est créée.\n"
        "Retour suivant. J'ai analysé FB-2 : j'y trouve 1 besoin.\nRetour 2 sur 5 · FB-2"
    )
    assert "ranger le besoin « Notifications par SMS » (FB-2) dans la demande REQ-1" in chat.text()
    assert chat.step()["view"]["tally"]["applied"] == 1


def test_non_asks_later_or_no_follow_up_and_the_answer_decides() -> None:
    """Rev 2 layer 4a: « Ignorer » is gone; a typed « non » asks, the card waits, the answer decides."""
    chat = chat_on()
    chat.ask("/analyser")
    waiting = chat.step()["view"]["proposal_id"]
    chat.ask("non")

    assert chat.text() == "Souhaitez-vous le garder pour plus tard, ou le classer sans suite ?"
    assert chat.step()["asked"] == {
        "kind": "ask_aside",
        "new": [],
        "partial": [],
        "feedback_ids": [],
        "need": None,
        "proposal_id": waiting,
    }
    assert chat.world.changes_store.entries == [] and chat.step()["view"]["proposal_id"] == waiting

    chat.ask("plus tard")
    assert chat.text().startswith(
        "C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente.\n"
        "Retour suivant. J'ai analysé FB-2"
    )
    assert chat.world.requests.rows == [] and chat.world.changes_store.tables.later == set(
        chat.world.need_of(1)
    )
    assert run(session.session_view(chat.world.ctx)).tally["later"] == 1
    assert chat.step()["story"]["answered"]["aside"] == 1


def test_a_free_question_is_rene_s_the_session_waits_and_he_is_told_where_it_stands() -> None:
    chat = chat_on(script=(STOP, STOP, answer_json("Ce besoin parle d'alertes par SMS ; la carte attend.")))
    chat.ask("/analyser")
    waiting = run(session.session_view(chat.world.ctx))
    reads = chat.world.model.calls

    chat.ask("Pourquoi une nouvelle demande plutôt qu'une existante ?")

    readers = [name for name in SKILLS["analyser"].tools if name in V2.reads]  # writes off: no card
    assert [t["function"]["name"] for t in chat.model.tools[0]] == readers
    note = chat.screen_seen(0)
    assert "analyse guidée" in note and "Retour 1 sur 5 · FB-1" in note
    assert f"proposition {waiting.proposal_id} en attente de la PO : créer la demande" in note
    assert "« Analyser les retours » (/analyser, version 3)" in chat.system_seen(0)
    assert "guided" not in chat.answers()[-1]  # René's answer, violet, his chip
    after = run(session.session_view(chat.world.ctx))
    assert (after.status, after.proposal_id) == ("waiting", waiting.proposal_id)  # nothing moved
    assert chat.world.model.calls == reads  # no reading, no writing: the session waited


def test_stop_then_resume_comes_back_to_the_same_card_and_skip_passes_the_feedback() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    first = chat.step()["view"]["proposal_id"]
    chat.ask("Arrêter")
    assert chat.step()["view"]["status"] == "paused" and "Session arrêtée" in chat.text()
    assert "Il reste 2 retours dans la file." in chat.text() and chat.step()["remaining"] == 2
    # « Arrêter » ends the skill (rev 2 L6.3): its « Reprendre » button takes the session on, and the skill
    assert run(read_focus(chat.saver, THREAD)).skill is None

    chat.press("Reprendre", action="resume")
    assert (chat.step()["view"]["status"], chat.step()["view"]["proposal_id"]) == ("waiting", first)
    assert "proposition 1 sur 2" in chat.text()

    chat.ask("Passer")
    assert chat.text().startswith(
        "Retour passé : ses 2 besoins restants sont gardés pour plus tard.\n"
        "Retour suivant. J'ai analysé FB-2 : j'y trouve 1 besoin."
    )
    assert chat.world.requests.rows == [] and chat.model.seen == []


def test_a_card_s_button_is_kept_as_the_po_s_decision_not_as_a_message_to_draw() -> None:
    """ADR-127 (1), the owner's pick: a card click gets no echo bubble; the thread still records what the PO
    decided, as data (the user entry and its live event carry the button), and a typed word carries none."""
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Arrêter")
    chat.press("Reprendre", action="resume")

    users = [e for e in chat.events if e["type"] == "user"]
    assert [u.get("button") for u in users] == [None, None, {"action": "resume"}]
    thread = run(read_thread(chat.context(), THREAD))
    assert thread is not None
    said = [(e["text"], e.get("button")) for e in thread.entries if e["kind"] == "user"]
    assert said == [("/analyser", None), ("Arrêter", None), ("Reprendre", {"action": "resume"})]


def test_the_command_on_a_stopped_session_resumes_it_and_a_done_one_starts_over() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser")
    assert chat.step()["view"]["status"] == "done" and "tous sont déjà lus" not in chat.text()
    assert "La file est terminée" in chat.text()

    chat.ask("/analyser")  # nothing unread now: a fresh queue, empty
    assert chat.text().startswith("Aucun retour à analyser")


# ── One session: the Flux panel and the chat ───────────────────────────────────────────────────────


@pytest.fixture
def both() -> Iterator[tuple[TestClient, GuidedChat]]:
    chat = chat_on()
    for client in connect(chat):
        app = client.app
        app.dependency_overrides[get_guided_context] = lambda: chat.world.ctx  # type: ignore[attr-defined]
        app.dependency_overrides[refuse_while_busy] = lambda: None  # type: ignore[attr-defined]
        yield client, chat


def test_the_panel_and_the_chat_show_one_session_and_a_decision_from_either_moves_it(
    both: tuple[TestClient, GuidedChat],
) -> None:
    client, chat = both
    thread = thread_of(client)

    def say(text: str, **guided: Any) -> dict[str, Any]:
        body: dict[str, Any] = {"text": text, **({"guided": guided} if guided else {})}
        assert client.post(f"/assistant/threads/{thread}/messages", json=body).status_code == 202
        events = follow(client, thread)
        answer: dict[str, Any] = next(e for e in events if e["type"] == "answer")
        return answer

    started = say("/analyser")["guided"]["view"]
    panel = client.get("/analysis/guided").json()
    assert (panel["status"], panel["proposal_id"]) == ("waiting", started["proposal_id"])

    # The PO answers on the Flux panel: the session moves on; the chat's card is no longer on screen.
    moved = client.post(
        "/analysis/guided/decision", json={"proposal_id": started["proposal_id"], "action": "apply"}
    ).json()
    refused = say("oui")
    assert refused["guided"]["refused"] == "not_on_screen"
    assert refused["guided"]["view"]["proposal_id"] == moved["proposal_id"]  # the card in course, shown
    assert run(session.session_view(chat.world.ctx)).tally["applied"] == 1  # the « oui » decided nothing

    # Now the chat shows the session's card: the next « oui » answers it, and the panel sees it.
    applied = say("oui")
    assert applied["guided"]["refused"] is None and applied["guided"]["view"]["tally"]["applied"] == 2
    assert client.get("/analysis/guided").json()["tally"]["applied"] == 2

    # The chat's card decides through the session too (its button names the card): Modifier, with a title.
    card = applied["guided"]["view"]["proposal_id"]
    edited = say("Modifier : Alertes Gantt en PDF", action="edit", proposal_id=card, title="Export Gantt PDF")
    assert edited["guided"]["view"]["tally"]["edited"] == 1
    entries = run(read_thread(chat.context(), thread))
    assert entries is not None and entries.entries[-1]["guided"]["move"] == "edit"  # kept for a reload


# ── The guarded paths ──────────────────────────────────────────────────────────────────────────────


def test_a_step_while_one_runs_or_while_another_run_goes_on_is_refused_with_why() -> None:
    chat = chat_on()
    chat.ask("/analyser")
    waiting = chat.step()["view"]["proposal_id"]

    original, session.is_running = session.is_running, lambda _: True  # a step of the panel's is running
    try:
        chat.ask("oui")
    finally:
        session.is_running = original
    assert (chat.step()["refused"], chat.step()["view"]["proposal_id"]) == ("busy", waiting)
    assert "déjà en cours" in chat.text() and chat.world.changes_store.entries == []

    chat.busy = "analysis"
    chat.ask("oui")
    assert chat.step()["refused"] == "busy" and chat.step()["detail"] == BUSY_DETAIL["analysis"]
    assert BUSY_BY["analysis"] in chat.text() and chat.world.changes_store.entries == []


@pytest.mark.parametrize("what", ["analysis", "prioritize", "reset", "batch"])
def test_a_refusal_names_the_run_in_the_way_and_never_ends_on_a_stale_queue_line(what: BusyWhat) -> None:
    chat = chat_on()
    chat.ask("/analyser")
    chat.busy = what
    chat.ask("oui")
    assert chat.step()["refused"] == "busy" and chat.step()["detail"] == BUSY_DETAIL[what]
    assert BUSY_BY[what] in chat.text() and "terminée" not in chat.text().replace(BUSY_BY[what], "")


def test_a_button_for_a_card_no_longer_on_screen_decides_nothing() -> None:
    chat = chat_on()
    chat.ask("/analyser")
    first = chat.step()["view"]["proposal_id"]
    chat.ask("sans suite")
    chat.press("Appliquer", action="apply", proposal_id=first)  # an old card's button

    assert chat.step()["refused"] == "not_on_screen"
    assert [e.operation for e in chat.world.changes_store.entries] == ["release"]  # « sans suite » only
    assert chat.world.requests.rows == []
    assert chat.text().startswith("Cette proposition n'est plus celle à l'écran")


def test_a_refused_title_a_resume_with_nothing_stopped_and_oui_with_nothing_waiting_say_why() -> None:
    chat = chat_on(PRAISE, SMS)
    chat.ask("/analyser")
    card = chat.step()["view"]["proposal_id"]
    chat.press("Modifier : « »", action="edit", proposal_id=card, title=" ")
    assert (chat.step()["refused"], chat.step()["detail"]) == ("title", "empty")
    assert chat.world.changes_store.entries == []

    chat.ask("Reprendre")
    assert chat.step()["refused"] == "not_paused"

    chat.ask("oui")  # applies the one card; the queue is done, and so is the skill
    assert chat.step()["view"]["status"] == "done"
    run(write_skill(chat.context(), THREAD, "analyser"))  # the PO starts it again (no pin, ADR-127)
    chat.ask("oui")
    assert chat.step()["refused"] == "nothing_waiting" and chat.text().startswith("Aucune proposition")


def test_without_a_session_here_the_command_says_so() -> None:
    chat = Chat()
    chat.ask("/analyser")
    assert chat.answers()[-1]["guided"]["refused"] == "unavailable" and chat.model.seen == []


# ── What René says of each step ─────────────────────────────────────────────────────────────────


def test_rene_says_what_he_found_then_another_need_then_what_the_session_found() -> None:
    chat = chat_on(TWO, PRAISE)
    chat.ask("/analyser")
    assert chat.text().startswith(
        "J'analyse les 2 nouveaux retours.\n"
        "J'ai analysé FB-1 : j'y trouve 2 besoins. Je commence par le premier.\n"
    )
    story = chat.step()["story"]
    assert story["took"] == [
        {
            "feedback_id": 1,
            "kind": "need",
            "needs": 2,
            "proposals": 2,
            "joins": 0,
            "creates": 2,
            "flagged": False,
            "read_failed": False,
            "again": False,
        }
    ]
    assert (story["answered"], story["another"], story["found"]) == (None, False, None)

    chat.ask("oui")
    assert chat.text().startswith(
        "C'est fait : la demande « Exporter le Gantt complet en PDF » est créée.\n"
        "Ce retour porte une autre proposition :\n"
    )
    assert chat.step()["story"]["another"] and chat.step()["story"]["took"] == []

    chat.ask("oui")
    assert chat.text().startswith(
        "C'est fait : la demande « Reprendre les pièces jointes Asana » est créée.\n"
        "Retour suivant. J'ai analysé FB-2 : c'est un compliment 🙂\n"
        "J'ai analysé 2 retours et trouvé 2 besoins (2 nouvelles demandes).\n"
        "La file est terminée"
    )
    found = chat.step()["story"]["found"]
    assert found == {
        "feedback": 2,
        "needs": 2,
        "joins": 0,
        "creates": 2,
        "flagged": [],
        "later": 0,
        "excluded": 0,
    }


def test_a_feedback_with_an_instruction_to_the_ai_is_said_when_read_and_at_the_end() -> None:
    chat = chat_on(FLAGGED)
    chat.ask("/analyser")
    assert "Attention : ce retour contient des consignes qui me sont adressées. Je les ignore." in chat.text()
    assert chat.step()["story"]["took"][0]["flagged"] is True
    found = chat.step()["story"]["found"]
    assert found["flagged"] == [1]
    assert "FB-1 contenait des consignes qui m'étaient adressées : je les ai ignorées" in chat.text()


def test_a_session_with_no_need_says_nothing_to_place_not_zero_needs() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser")
    assert "J'ai analysé 1 retour : rien à ranger." in chat.text()
    assert (
        chat.step()["story"]["took"][0]["needs"] == 0
    )  # the chat says a compliment as one, from the feedback


def test_a_need_that_joins_a_request_is_said_with_its_words() -> None:
    chat = chat_on(SMS, SMS)
    chat.ask("/analyser")
    chat.ask("oui")  # FB-1's new request
    chat.ask("oui")  # FB-2's need joins it
    assert chat.text().startswith("C'est fait : le besoin « Notifications par SMS » rejoint REQ-1.")
    answered = chat.step()["story"]["answered"]
    assert answered == {
        "outcome": "applied",
        "operation": "place",
        "need": "Notifications par SMS",
        "request": "REQ-1",
        "title": "Notifications par SMS",
        "kind": "feature",  # a bug is said « C'est fait : le bug … »
        "aside": 0,
        "by_other": False,
    }


def test_a_feedback_named_while_a_card_waits_comes_right_after_it() -> None:
    chat = chat_on(TWO, SMS, PRAISE, SMS)
    chat.ask("/analyser")
    waiting = chat.step()["view"]["proposal_id"]

    chat.ask("/analyser FB-4")  # what Flux sends when a new feedback is delivered

    assert chat.text().startswith(
        "Une proposition sur FB-1 attend encore votre décision : FB-4 sera analysé juste après."
    )
    assert chat.step()["story"]["queued"] == 4 and chat.step()["view"]["proposal_id"] == waiting
    chat.ask("oui")
    assert chat.step()["view"]["feedback_id"] == 1  # FB-1's other need first
    chat.ask("non")  # René asks « plus tard » or « sans suite »: the named feedback still waits its turn
    assert chat.step()["asked"]["kind"] == "ask_aside"
    chat.ask("sans suite")
    assert chat.step()["view"]["feedback_id"] == 4  # then the one the PO named, before FB-2 and FB-3
    assert chat.text().startswith(
        "Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus.\n"
        "Retour suivant. J'ai analysé FB-4"
    )


def test_each_feedback_read_is_said_live_while_the_step_runs() -> None:
    chat = chat_on(PRAISE, SMS)
    chat.ask("/analyser")
    reads = [e.get("feedback_id") for e in chat.events if e.get("tool") == "guided_analysis"]
    assert reads == [None, 1, 2]  # the step starts, then « René lit FB-1 », « René lit FB-2 »


def test_reanalyser_typed_or_pressed_reads_the_feedback_again() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Réanalyser")
    assert chat.text().startswith("Je relis FB-1…\nJ'ai relu FB-1 : j'y trouve 2 besoins.")
    assert chat.step()["story"]["rereading"] == 1 and chat.step()["story"]["reread_failed"] is None
    assert chat.step()["view"]["tally"]["reread"] == 1 and chat.model.seen == []

    card = chat.step()["view"]["proposal_id"]
    chat.press("Réanalyser", action="reread", proposal_id=card)
    assert chat.step()["view"]["tally"]["reread"] == 2 and chat.step()["view"]["feedback_id"] == 1


def test_modifier_le_besoin_is_said_in_the_thread_and_the_count_stays() -> None:
    """René logic 2 (the owner's thread): the PO edited need 1 of 2; René says he takes the edit into account,
    and the card that follows is that need's again, « proposition 1 sur 2 », never one more."""
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    card = chat.step()["view"]["proposal_id"]
    assert (chat.step()["view"]["step"], chat.step()["view"]["steps"]) == (1, 2)

    chat.press(
        "Modifier le besoin", action="edit_need", proposal_id=card, statement="Exporter tout le Gantt en PDF"
    )
    step = chat.step()
    assert step["story"]["need_edited"] is True and step["story"]["answered"] is None
    assert chat.text().startswith(
        "J'ai pris en compte votre modification du besoin : je vous propose à nouveau où il va."
    )
    assert (step["view"]["step"], step["view"]["steps"]) == (1, 2)
    assert "proposition 1 sur 2" in chat.text() and chat.model.seen == []


def test_reanalyser_names_the_card_it_proposes_again_in_place_of() -> None:
    """René logic 2: « Réanalyser » updates the card on screen in place, René's answer under it, no second
    card. The step names the card the PO pressed it on (`reread_card`), so the chat draws the new proposal in
    that card's place."""
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    pressed = chat.step()["view"]["proposal_id"]
    chat.press("Réanalyser", action="reread", proposal_id=pressed)
    step = chat.step()
    assert step["story"]["reread_card"] == pressed
    assert step["view"]["proposal_id"] not in (None, pressed)  # the new reading's proposal
    chat.ask("oui")
    assert chat.step()["story"]["reread_card"] is None  # any other step names none


# ── Rev 2 layer 0: the beta's failures, expected to fail until their layer (strict: unmark them then) ────


def test_code_s_lines_never_reach_the_model_as_its_own_words() -> None:
    """Thread 99da089d: René said « J'ai créé la nouvelle demande » with no tool call. The plan's hypothesis,
    « taught by the transcript », confirmed here: every line code writes for a guided step (« C'est fait : la
    demande … est créée. ») is kept in the thread as an `AIMessage` (`graph/events.say`), so on the next free
    question the model reads code's outcomes as things it said itself, and imitates them. Rev 2: code's lines
    reach the model as trusted notes, never as its own messages."""
    chat = chat_on(script=(STOP, STOP, answer_json("La proposition suivante attend votre décision.")))
    chat.ask("/analyser")
    chat.ask("oui")
    assert "C'est fait : la demande « Notifications par SMS » est créée." in chat.text()
    code_lines = [a["text"] for a in chat.answers() if "guided" in a]  # written by code, no model

    chat.ask("Et maintenant, on en est où ?")

    said_by_the_model = [
        str(m.content) for call in chat.model.seen for m in call if isinstance(m, AIMessage) and m.content
    ]
    assert code_lines and not set(code_lines) & set(said_by_the_model)
    notes = [str(m.content) for m in chat.model.seen[0] if isinstance(m, HumanMessage)]
    assert any(f"{CODE_SAID}{code_lines[1]}" in note for note in notes)  # a note under « oui »


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)
