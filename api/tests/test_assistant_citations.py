"""What an answer may cite and what a turn's results keep (ADR-072, lane E2a, bench sessions 20 to 31),
offline: the fake chat model, the tools' fakes, LangGraph's in-memory checkpointer.

- A comparison of two objects over the results budget keeps both objects' figures (the older one abridged,
  under a true note), and a second read of an object already read in the turn is a short note.
- A run's key is citable; a link whose label is another key is refused with the key to write.
- A wiki or docs section is citable only once a tool of this turn rendered it, and a link to it names it.
- What code wrote in the screen block (a story and its request) is citable.
- Keys written in our docs' sections: those the data holds become refs, the others no longer read as keys.
- Nothing a model reads in a retry gives a realistic example key to copy."""

import asyncio
import json
import re
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import check_answer
from app.assistant.graph.state import AssistantContext, PageContext
from app.assistant.memory.budget import ContextBudget, estimate_tokens
from app.assistant.memory.results import ABRIDGED_NOTE
from app.assistant.refs import ObjectRef
from app.assistant.skills.registry import SKILLS, active_text
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.knowledge import keys_in_sections
from app.assistant.tools.readers.objects import fetch_object
from app.assistant.tools.sets.v1 import V1
from app.assistant.tools.sets.v2 import V2
from app.assistant.tools.tool import render_result
from app.assistant.views import ANSWER, NUDGE, SYSTEM, system_text
from app.screens.requests import RequestDetail
from tests.activity_fakes import FakeActivityLog, event
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.knowledge import Hits, hit
from tests.assistant.support.world import FakeData, FakeDrafts, card
from tests.fakes import answer_json, tool_call

# What a model reads and could copy: never a realistic key (ADR-072).
REALISTIC_KEY = re.compile(r"\b[A-Z]{2,4}-\d+\b|\b(?:wiki|doc):\d+\b")
ACCOUNTS = {11: 18, 12: 8}  # REQ-11 touches 18 accounts, REQ-12 8: a borrowed figure would show


class Requests(FakeData):
    """The fixture world, each request with its own number of accounts; counts the requests read."""

    def __init__(self) -> None:
        super().__init__()
        self.requests_read: list[int] = []

    async def request_detail(self, request_id: int, lens: str | None) -> RequestDetail | None:
        self.requests_read.append(request_id)
        detail = await super().request_detail(request_id, lens)
        if detail is None:
            return None
        return detail.model_copy(update={"accounts": ACCOUNTS.get(request_id, detail.accounts)})


class BudgetChat(Chat):
    def __init__(self, *script: Any, budget: ContextBudget, **kw: Any) -> None:
        super().__init__(*script, **kw)
        self.budget = budget

    def context(self) -> AssistantContext:
        return replace(super().context(), budget=self.budget)


def tokens_of(key: str, data: FakeData) -> tuple[int, int]:
    """A request's `get_object` result in tokens, whole and abridged, as the view sends them."""
    from app.assistant.memory.budget import abridge
    from app.assistant.memory.results import ABRIDGED
    from app.assistant.refs import parse_ref

    result = asyncio.run(fetch_object(parse_ref(key), ToolEnv(data=data, drafts=FakeDrafts())))
    whole = estimate_tokens(render_result("get_object", result.data))
    short = estimate_tokens(render_result("get_object", {ABRIDGED: ABRIDGED_NOTE, **abridge(result.data)}))
    return whole, short


# ── 1. Two objects over the budget: both keep their figures ─────────────────────────────────────────


def test_two_requests_over_the_results_budget_both_keep_their_accounts() -> None:
    sizing = Requests()
    whole_11, short_11 = tokens_of("REQ-11", sizing)
    whole_12, _ = tokens_of("REQ-12", sizing)
    limit = whole_12 + short_11 + 10  # REQ-12, read last, whole; REQ-11 does not fit whole beside it
    assert whole_11 + whole_12 > limit
    chat = BudgetChat(
        STOP,  # both were read by code (the prefetch): the model calls nothing
        answer_json("[Export Gantt PDF](REQ-11) touche 18 comptes, [SSO SAML](REQ-12) en touche 8."),
        budget=ContextBudget(results=limit),
        data=Requests(),
    )
    outcome = chat.ask("Entre REQ-11 et REQ-12, laquelle touche le plus de comptes ?")

    sent = str(chat.model.seen[-1][-1].content)  # the answer call's data
    assert sent.count('"accounts": 18') == 1 and sent.count('"accounts": 8') == 1
    assert ABRIDGED_NOTE in sent and "déjà lu plus haut" not in sent
    assert ABRIDGED_NOTE == (
        "résultat abrégé : chiffres gardés, citations et descriptions retirées "
        "pour tenir le budget de contexte"
    )
    (answer,) = chat.answers()
    assert not answer["fallback"]  # 18 came from REQ-11's abridged figures: the check accepts it
    context = chat.runs.runs[outcome.run_id]["stats"]["context"]
    assert context[-1]["cut"] == {"results": 1}


def test_a_figure_only_the_other_request_gave_is_still_refused() -> None:
    """REQ-11 abridged still has 18 accounts; a figure from nowhere is no answer's to write."""
    sizing = Requests()
    whole_12, short_11 = tokens_of("REQ-12", sizing)[0], tokens_of("REQ-11", sizing)[1]
    wrong = "[Export Gantt PDF](REQ-11) touche 29 comptes."
    chat = BudgetChat(
        STOP,
        answer_json(wrong),
        answer_json(wrong),
        budget=ContextBudget(results=whole_12 + short_11 + 10),
        data=Requests(),
    )
    chat.ask("Entre REQ-11 et REQ-12, laquelle touche le plus de comptes ?")
    assert chat.answers()[0]["fallback"]


def test_a_second_read_of_the_same_object_in_the_turn_is_a_short_note() -> None:
    data = Requests()
    chat = Chat(
        tool_call("get_object", ref="req-11"),  # code already read it: the prefetch
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) touche 18 comptes."),
        data=data,
    )
    chat.ask("Combien de comptes pour REQ-11 ?")

    assert data.requests_read == [11]  # read once, by the prefetch
    note = str(chat.model.seen[1][-1].content)  # what the model's own call got back
    assert "REQ-11 : déjà lu dans ce message avec les mêmes arguments" in note
    assert '"accounts"' not in note  # no second copy of the object
    results = [e for e in chat.events if e["type"] == "tool_result"]
    assert [r["summary"]["ids"] for r in results] == [results[0]["summary"]["ids"], {"request": [11]}]
    assert not chat.answers()[0]["fallback"]


def test_a_read_with_other_arguments_still_runs() -> None:
    data = Requests()
    chat = Chat(
        tool_call("get_object", ref="REQ-11", lens="retention_smb"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) touche 18 comptes."),
        data=data,
    )
    chat.ask("Et REQ-11 sous la lentille rétention ?")
    assert data.requests_read == [11, 11]


# ── 2. Runs: citable; a link leads where its words say ──────────────────────────────────────────────


class AwareChat(Chat):
    def __init__(self, log: FakeActivityLog, *script: Any) -> None:
        super().__init__(*script)
        self.log = log

    def context(self) -> AssistantContext:
        base = super().context()
        return replace(base, tools=replace(base.tools, activity=self.log))


def test_a_run_key_an_activity_line_rendered_is_citable_end_to_end() -> None:
    log = FakeActivityLog(events=[event(1, "run.finished", run_id=746, graph="prioritize")])
    chat = AwareChat(
        log,
        tool_call("get_activity", since=1),
        STOP,
        answer_json("La dernière priorisation, [RUN-746](RUN-746), s'est terminée.", [("run", 746)]),
    )
    chat.ask("Comment s'est terminée la dernière priorisation ?")

    (answer,) = chat.answers()
    assert not answer["fallback"]
    assert answer["refs"] == [{"type": "run", "id": 746}]  # the chat event carries it


def test_a_run_key_no_tool_rendered_is_refused() -> None:
    with pytest.raises(ValueError, match="références jamais rendues par les outils : RUN-9"):
        check_answer(Answer(reponse="Voir RUN-9.", refs=[]), {"run": [746]}, set())


def test_a_link_whose_label_is_another_key_is_refused_with_the_key_to_write() -> None:
    seen = {"run": [744], "request": [264]}
    with pytest.raises(ValueError) as refused:
        check_answer(Answer(reponse="Voir [RUN-744](REQ-264).", refs=[]), seen, set())
    reason = str(refused.value)
    assert "le lien [RUN-744](REQ-264) écrit RUN-744 mais mène à REQ-264" in reason
    assert "écris [RUN-744](RUN-744)" in reason
    checked = check_answer(Answer(reponse="Voir [RUN-744](RUN-744).", refs=[]), seen, set())
    assert checked.refs == ["RUN-744"]
    old_form = check_answer(Answer(reponse="Voir [CAD-17](backlog:17).", refs=[]), {"backlog": [17]}, set())
    assert old_form.refs == ["CAD-17"]  # the same object, in its old form: not another key


# ── 3. Sections: read in this turn, named by their link ─────────────────────────────────────────────

TRELLO = hit(172, excerpt="Une carte Trello devient une user story.", heading="Import Trello : user story")
SECTION_NAMES = {ObjectRef("wiki", 172): ["Import Trello : user story", "Page"]}


def test_a_section_link_must_name_that_section() -> None:
    seen = {"wiki": [172]}
    with pytest.raises(ValueError) as refused:
        answer = Answer(reponse="Voir [la règle de triage](wiki:172).", refs=[])
        check_answer(answer, seen, set(), SECTION_NAMES)
    assert "ne nomme pas cette section : wiki:172 est « Import Trello : user story »" in str(refused.value)
    for label in ("Import Trello : user story", "l'import Trello", "wiki:172", "ici", "la section"):
        check_answer(Answer(reponse=f"Voir [{label}](wiki:172).", refs=[]), seen, set(), SECTION_NAMES)


def test_a_section_read_in_an_earlier_turn_is_not_citable() -> None:
    borrowed = "Les bugs sont triés par sévérité ([Import Trello : user story](wiki:172))."
    chat = Chat(
        tool_call("search_wiki", query="import Trello"),
        STOP,
        answer_json("Une carte devient une story ([Import Trello : user story](wiki:172))."),
        STOP,
        STOP,  # no tool: reminded once, then taken as meant
        answer_json(borrowed),
        answer_json(borrowed),
        data=Hits({"fr": [TRELLO]}),
    )
    chat.ask("Comment se passe l'import Trello ?")
    chat.ask("Comment tu classes la gravité des bugs ?")

    first, second = chat.answers()
    assert not first["fallback"] and first["refs"] == [{"type": "wiki", "id": 172}]
    # René v2.3 (owner rule B): not cited; the link is dropped by code, its words kept, the run says so
    assert not second["fallback"] and second["refs"] == [] and second["dropped_links"] == ["wiki:172"]
    assert second["text"] == "Les bugs sont triés par sévérité (Import Trello : user story)."


# ── 4. What code wrote in the screen block is citable ───────────────────────────────────────────────


def test_a_story_s_request_the_screen_block_names_is_citable() -> None:
    drafts = FakeDrafts(waiting={12: card(7, 12)})
    on_story = PageContext.model_validate({"page": "stories", "selection": {"type": "story", "id": 7}})
    chat = Chat(
        STOP,
        STOP,
        answer_json("Bonjour."),
        STOP,
        STOP,
        answer_json("La story attend ta validation : elle vient de [SSO SAML](REQ-12)."),
        drafts=drafts,
    )
    chat.ask("Bonjour", on_story)
    chat.ask("Et la demande derrière la story ?", on_story)

    assert "story US-7 (demande REQ-12)" in chat.screen_seen(-1)
    assert not chat.answers()[1]["fallback"]


# ── 5. Keys in our docs' sections ───────────────────────────────────────────────────────────────────


class Backlog(Hits):
    """A Plane snapshot holding CAD-7 only."""

    async def backlog(self) -> Any:
        return SimpleNamespace(snapshot=SimpleNamespace(items=[SimpleNamespace(sequence_id=7)]))


MEASURED = "Le backlog listait CAD-185 en tête avec 40 retours, puis CAD-7 avec 23, et REQ-11 et RUN-3."


def test_keys_in_a_section_text_are_refs_when_they_exist_else_no_longer_keys() -> None:
    env = ToolEnv(data=Backlog({}), drafts=FakeDrafts())
    texts, refs = asyncio.run(keys_in_sections([MEASURED, None], env))
    assert texts == [
        "Le backlog listait CAD n°185 (non retrouvé dans les données) en tête avec 40 retours, "
        "puis CAD-7 avec 23, et REQ-11 et RUN n°3 (non retrouvé dans les données).",
        None,
    ]
    assert refs == {"backlog": [7], "request": [11]}


def test_a_search_s_section_cites_what_exists_and_never_offers_a_missing_key() -> None:
    measured = hit(9, source="docs", excerpt=MEASURED, heading="Mesuré en réel")
    chat = Chat(
        tool_call("search_docs", query="mesuré en réel Flux"),
        STOP,
        answer_json("La section [Mesuré en réel](doc:9) cite [CAD-7](CAD-7) avec 23 retours."),
        data=Backlog({"fr": [measured]}),
    )
    chat.ask("Comment tu as documenté la section « Mesuré en réel » sur la page Flux ?")

    sent = str(chat.model.seen[-1][-1].content)
    assert "CAD-185" not in sent and "CAD n°185 (non retrouvé dans les données)" in sent
    (answer,) = chat.answers()
    assert not answer["fallback"]
    assert answer["refs"] == [{"type": "doc", "id": 9}, {"type": "backlog", "id": 7}]


# ── 6. No realistic example key in what a retry tells the model ─────────────────────────────────────


def test_no_prompt_and_no_tool_spec_a_model_reads_holds_a_realistic_key() -> None:
    blocks = {"question": "q", "contexte": "c", "focus": "f", "activite": "a"}
    read = {
        f"assistant_answer ({skill.name if skill else 'aucune'})": ANSWER.render_system(
            demo_now="2026-12-04", competence_active=active_text(skill)
        )
        + ANSWER.render_user(donnees="d", **blocks)
        for skill in (None, *SKILLS.values())
    }
    for toolset in (V1, V2):
        read[f"assistant_nudge ({toolset.name})"] = NUDGE.render_user(lecteurs=toolset.readers())
        system = system_text(datetime(2026, 12, 4, tzinfo=UTC), toolset)
        read[f"assistant_system ({toolset.name})"] = system + SYSTEM.render_user(**blocks)
        for tool in toolset.bound(True).values():
            spec = json.dumps([tool.spec.description, tool.spec.args.model_json_schema()], ensure_ascii=False)
            read[f"{tool.name} ({toolset.name})"] = spec
    found = {name: REALISTIC_KEY.findall(text) for name, text in read.items()}
    assert {name: keys for name, keys in found.items() if keys} == {}


@pytest.mark.parametrize(
    ("reponse", "refs"),
    [
        ("Voir.", ["#101"]),  # outside the grammar: the grammar is shown
        ("Voir.", ["demande 34"]),
        ("Voir [x](wiki:5).", []),  # a section no tool of the turn rendered
        ("Voir REQ-5, 99 comptes.", []),  # unseen, and an invented figure
    ],
)
def test_a_retry_reason_shows_no_example_key(reponse: str, refs: list[str]) -> None:
    with pytest.raises(ValueError) as refused:
        check_answer(Answer(reponse=reponse, refs=refs), {"request": [1]}, {Decimal(1)})
    reason = str(refused.value)
    written = set(REALISTIC_KEY.findall(reponse))  # the answer's own keys are said back, nothing else
    assert set(REALISTIC_KEY.findall(reason)) <= written, reason


# ── A drafted story is shown by code (lane E3b, ADR-076) ────────────────────────────────────────────


@pytest.mark.parametrize(
    "written",
    ["En tant que cheffe de projet, je veux un export.", "Critère : étant donné un planning de 3 pages, …"],
)
def test_once_a_story_is_drafted_the_answer_may_not_write_it_out(written: str) -> None:
    answer = Answer(reponse=f"Voici [US-21](US-21). {written}", refs=[])
    check_answer(answer, {"story": [21]}, {Decimal(3)})  # no story drafted this turn: nothing to say
    with pytest.raises(ValueError, match="s'affiche en entier sous ta réponse"):
        check_answer(answer, {"story": [21]}, {Decimal(3)}, story_shown=True)
    intro = Answer(reponse="J'ai rédigé [US-21](US-21) : elle attend ta validation.", refs=[])
    assert check_answer(intro, {"story": [21]}, set(), story_shown=True).refs == ["US-21"]
