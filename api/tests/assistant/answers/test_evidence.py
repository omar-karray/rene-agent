"""An answer's evidence (`app/assistant/answers/evidence.py`): a name glued to its key is written as the
link it means."""

from tests.assistant.support.canon import CanonData
from tests.assistant.support.chat import STOP, Chat
from tests.support.fakes import answer_json, tool_call


# ── « Nom(ACC-05) » (item 5) ────────────────────────────────────────────────────────────────────────
def test_a_name_glued_to_its_key_is_shown_as_its_link() -> None:
    """Bench s32 to s38: « Logistique Varenne(ACC-05) », half a chip. Code knows the account's name from the
    list's rows and writes the link; the check had already passed on the key."""
    chat = Chat(
        tool_call("list_items", type="account", segment="enterprise", limit=3),
        STOP,
        answer_json("Le plus actif : Groupe Hexalis(ACC-01), 4 retours."),
        data=CanonData(),
    )
    chat.ask("Quel compte enterprise est le plus actif ?")

    [answer] = chat.answers()
    assert answer["fallback"] is False
    assert answer["text"] == "Le plus actif : [Groupe Hexalis](ACC-01), 4 retours."
