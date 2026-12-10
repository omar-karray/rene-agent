"""A section link worded unlike its section, mended by code on the last attempt (lane E4, ADR-079), offline:
the fake chat model, the knowledge fakes, LangGraph's in-memory checkpointer.

Golden pass of 2026-12-08: right answers fell back to « Je n'ai pas pu formuler une réponse vérifiée » because
a link's words (« documentées ») did not name its section (« Jetons d'API et serveur MCP »), twice. Now:
- the first attempt is still refused with the same reason, so the model may fix its own words;
- on the last attempt, an answer whose ONLY faults are such links is written `mot ([Titre](wiki:<n>))`;
- any other fault beside them (an invented figure, an unseen ref, a key in a label) still falls back."""

from decimal import Decimal

import pytest

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import AnswerCheck, Refused, check_answer
from app.assistant.answers.fallback import FALLBACK
from app.assistant.answers.wording import reword_links
from app.assistant.refs import ObjectRef
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.knowledge import Hits, hit
from tests.support.fakes import answer_json, tool_call

# the fake index's section 172, as in tests/assistant/answers/test_citations.py
HEADING = "Import Trello : user story"
TRELLO = hit(172, excerpt="Une carte Trello devient une user story.", heading=HEADING)
SECTIONS = {ObjectRef("wiki", 172): [HEADING, "Page"]}
SEEN = {"wiki": [172], "request": [12]}
WORDED = "Une carte devient une story, comme [documenté](wiki:172)."
MENDED = f"Une carte devient une story, comme documenté ([{HEADING}](wiki:172))."
WORDING_REASON = f"le lien [documenté](wiki:172) ne nomme pas cette section : wiki:172 est « {HEADING} »"


# ── Pure: the refusal says what is mendable, the rendering keeps the model's words ───────────────────


def test_a_wording_only_refusal_says_so_and_its_message_is_unchanged() -> None:
    with pytest.raises(Refused) as refused:
        check_answer(Answer(reponse=WORDED, refs=[]), SEEN, set(), SECTIONS)
    assert refused.value.wording_only
    assert refused.value.worded == [("documenté", ObjectRef("wiki", 172))]
    assert str(refused.value) == (
        f"{WORDING_REASON} ; écris son titre dans le lien, ou cite la section qui dit ce que tu affirmes"
    )


def test_wording_beside_another_fault_is_not_wording_only() -> None:
    for text in (
        f"{WORDED} Elle compte 42 cartes.",  # a figure no tool gave
        f"{WORDED} Voir [REQ-12](wiki:172).",  # a key in a label that is not its target
        f"{WORDED} Voir FB-9.",  # a ref no tool rendered
    ):
        with pytest.raises(Refused) as refused:
            check_answer(Answer(reponse=text, refs=[]), SEEN, set(), SECTIONS)
        assert refused.value.worded and not refused.value.wording_only, text


def test_reword_links_names_the_link_by_its_heading_and_keeps_the_model_s_words() -> None:
    worded = [("documenté", ObjectRef("wiki", 172))]
    assert reword_links(WORDED, worded, SECTIONS) == MENDED
    honest = f"Voir [{HEADING}](wiki:172) et [documenté](wiki:172)."
    assert reword_links(honest, worded, SECTIONS) == (
        f"Voir [{HEADING}](wiki:172) et documenté ([{HEADING}](wiki:172))."
    )
    bracketed = {ObjectRef("wiki", 172): ["Quotas [API]", "Page"]}
    assert reword_links(WORDED, worded, bracketed).endswith("documenté ([Quotas  API](wiki:172)).")


def test_the_check_mends_only_on_the_last_attempt() -> None:
    checker = AnswerCheck(SEEN, set(), SECTIONS)
    with pytest.raises(Refused):
        checker(Answer(reponse=WORDED, refs=[]))  # the first attempt: refused, the model gets the reason
    assert checker.reworded == []
    checker.last = True
    mended = checker(Answer(reponse=WORDED, refs=[]))
    assert mended.reponse == MENDED and mended.refs == ["wiki:172"]
    assert checker.reworded == ["wiki:172"]


def test_the_last_attempt_with_another_fault_is_refused_with_every_reason() -> None:
    checker = AnswerCheck(SEEN, {Decimal(3)}, SECTIONS, last=True)
    with pytest.raises(Refused) as refused:
        checker(Answer(reponse=f"{WORDED} Elle compte 42 cartes.", refs=[]))
    assert WORDING_REASON in str(refused.value) and "chiffres absents des données : 42" in str(refused.value)
    assert checker.reworded == []


# ── The turn: what the PO reads, what the run records ───────────────────────────────────────────────


def _chat(*answers: str) -> Chat:
    return Chat(
        tool_call("search", scope="wiki", query="import Trello"),
        STOP,
        *(answer_json(a) for a in answers),
        data=Hits({"fr": [TRELLO]}),
    )


def test_twice_worded_unlike_its_section_the_answer_is_mended_not_replaced() -> None:
    chat = _chat(WORDED, WORDED)
    chat.ask("Comment se passe l'import Trello ?")

    (answer,) = chat.answers()
    assert not answer["fallback"] and FALLBACK not in answer["text"]
    assert answer["text"] == MENDED
    assert answer["refs"] == [{"type": "wiki", "id": 172}]
    assert answer["reworded"] == ["wiki:172"]
    assert chat.runs.runs[1]["stats"]["reworded"] == ["wiki:172"]
    assert chat.runs.runs[1]["stats"]["fallback"] is False
    retry = str(chat.model.seen[-1][-1].content)  # the first attempt's reason, fed back as before
    assert WORDING_REASON in retry


def test_a_first_attempt_fixed_by_the_model_is_not_marked_mended() -> None:
    fixed = f"Une carte devient une story ([{HEADING}](wiki:172))."
    chat = _chat(WORDED, fixed)
    chat.ask("Comment se passe l'import Trello ?")

    (answer,) = chat.answers()
    assert answer["text"] == fixed and "reworded" not in answer
    assert chat.runs.runs[1]["stats"]["reworded"] == []
    assert WORDING_REASON in str(chat.model.seen[-1][-1].content)


def test_wording_and_an_invented_figure_on_the_last_attempt_still_fall_back() -> None:
    chat = _chat(WORDED, f"{WORDED} Elle compte 42 cartes.")
    chat.ask("Comment se passe l'import Trello ?")

    (answer,) = chat.answers()
    assert answer["fallback"] and answer["text"].startswith(FALLBACK)
    assert chat.runs.runs[1]["stats"]["reworded"] == []
