"""What René's prompts are given by code (`app/assistant/views.py`): the system prompt names the set's
reader, the no-tool reminder lists every read tool of the bound set with what it answers, and the
skill the PO started reaches the answer call."""

from datetime import UTC, datetime

from app.assistant.checks.scoring import QUESTION_TOOLS
from app.assistant.tools.sets.v2 import V2
from app.assistant.views import NUDGE, system_text
from tests.assistant.support.chat import STOP, Chat
from tests.support.fakes import answer_json


# ── The flag ─────────────────────────────────────────────────────────────────────────────────────────
def test_the_instructions_name_the_set_s_reader() -> None:
    v2 = system_text(datetime(2026, 12, 4, tzinfo=UTC), V2)
    assert (
        "lu avec `get_items` avant toi" in v2
        and "`refs` de `get_items` est toujours une liste de clés (" in v2
    )
    assert "get_object" not in v2


# ── The skill the PO started reaches the answer call ─────────────────────────────────────────────────
def test_point_du_jour_s_method_reaches_the_answer_call_which_lists_the_drafts_by_key() -> None:
    chat = Chat(STOP, STOP, answer_json("Rien de nouveau."))  # no tool: the reminder, then the answer
    chat.ask("/point")
    answer_system = str(chat.model.seen[-1][0].content)
    assert "« Point du jour » (/point, version 4)" in answer_system
    assert "chacune par sa clé, `[US-<n>](US-<n>)`" in answer_system

    plain = Chat(STOP, STOP, answer_json("Bonjour."))
    plain.ask("Bonjour")
    assert "Compétence en cours" in str(plain.model.seen[-1][0].content)
    assert "Point du jour" not in str(plain.model.seen[-1][0].content)


# ── The no-tool reminder (item 12) ───────────────────────────────────────────────────────────────────
def test_the_reminder_names_every_read_tool_of_the_bound_set_and_no_other() -> None:
    """Golden after: the reminder named five readers by hand, never the wiki, the docs, the method or the
    backlog; Gemma ignored it in all 13 runs it was sent. Now code writes the bound set's readers in."""
    reminder = NUDGE.render_user(lecteurs=V2.readers())
    for name in V2.reads:
        assert f"`{name}`" in reminder, name
    others = set(QUESTION_TOOLS) - set(V2.reads)  # the retired v1 names (TC.35)
    assert not [n for n in others if f"`{n}`" in reminder]
    assert "question sur toi" not in reminder  # a question on René's method or docs is read, not guessed
