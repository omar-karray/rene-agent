"""The answer check (`app/assistant/answers/check.py`): links to objects no tool read this turn are
dropped, their words kept."""

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import unlink_unread


# ── Owner rule B: links to unread objects dropped; a failing turn ends on a question ─────────────────
def test_unread_links_are_dropped_their_words_kept_and_the_rest_untouched() -> None:
    seen = {"request": [11], "wiki": [7]}
    answer = Answer(reponse="[Export](REQ-11), [SSO](REQ-12) et [la FAQ](wiki:8).", refs=["REQ-11", "REQ-12"])
    kept, dropped = unlink_unread(answer, seen)
    assert kept.reponse == "[Export](REQ-11), SSO et la FAQ." and kept.refs == ["REQ-11"]
    assert dropped == ["REQ-12", "wiki:8"]
    same, none = unlink_unread(Answer(reponse="[Export](REQ-11).", refs=[]), seen)
    assert none == [] and same.reponse == "[Export](REQ-11)."
