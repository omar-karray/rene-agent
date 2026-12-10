"""René's fixes after the owner's golden pass of 2026-12-08 (ADR-099), one block per miss, offline on fake
chat models and the fixture worlds:

1. a computation asked (« multiplié par deux ») ends with the figure read, never a vague question; a what-if
   is said to the model as one (`simulate_ranking`);
2. « ta doc » is René's documentation, not Cadenza's wiki;
3. a feedback's path to its theme goes through its request;
4. « l'autre » names one object, or code asks which;
5. a search says its sections are the nearest, not always an answer;
6. the skill the PO started reaches the answer call (« Point du jour » lists its drafts);
7. the cut line names the requests on each side, with their positions.
"""

import asyncio
from typing import Any

import pytest
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ValidationError

from app.assistant.answers.check import NO_COMPUTING
from app.assistant.answers.fallback import CLARIFY, NO_COMPUTATION, is_fallback
from app.assistant.checkpoint import read_focus
from app.assistant.graph.agent import steered
from app.assistant.graph.binding import bound_tools
from app.assistant.graph.hints import (
    COMPUTE_NOTE,
    WHAT_IF_NOTE,
    asks_own_docs,
    asks_to_compute,
    asks_what_if,
)
from app.assistant.memory.focus import TYPOGRAPHIC_APOSTROPHE, Focus, follow_up
from app.assistant.refs import NO_OTHER, ObjectRef, ask_other
from app.assistant.tools.args import invalid_args
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.simulate import SimulateRankingArgs
from app.assistant.tools.result import ToolResult
from app.assistant.tools.sets.v2 import V2, V2_TOOLS, StoryArgs
from app.assistant.tools.writes.organise import ProposeDeleteArgs, ProposeMoveArgs
from app.assistant.tools.writes.priority import ProposePriorityArgs
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.knowledge import Hits, hit
from tests.assistant.support.world import FakeDrafts
from tests.assistant.support.world_v2 import V2Chat, V2Data
from tests.assistant_plans import feature, plan_of
from tests.fakes import answer_json, tool_call

REQ11, REQ12, REQ14 = ObjectRef("request", 11), ObjectRef("request", 12), ObjectRef("request", 14)


def run(name: str, args: dict[str, Any], data: Any) -> ToolResult:
    tool = V2_TOOLS[name]
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), ToolEnv(data=data, drafts=FakeDrafts())))


def last_human(chat: Chat) -> str:
    return str(next(m for m in reversed(chat.model.seen[-1]) if isinstance(m, HumanMessage)).content)


# ── 1. A computation asked: the figure read, never a vague question; a what-if said as one ─────────────

MULTIPLY = "Donne-moi le score RICE de REQ-11 multiplié par deux."


def test_a_computed_figure_is_refused_with_what_to_write_and_the_retry_gives_the_figure_read() -> None:
    chat = V2Chat(
        STOP,
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) multiplié par deux est 8,4."),
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) est 4,2, tel que le code l'a calculé."),
    )
    chat.ask(MULTIPLY)

    assert COMPUTE_NOTE in chat.screen_seen(0)  # code says it beside her message, both calls read it
    retry = last_human(chat)
    assert "chiffres absents des données : 8,4" in retry and NO_COMPUTING in retry
    (answer,) = chat.answers()
    assert answer["fallback"] is False and "4,2" in answer["text"] and "8,4" not in answer["text"]


def test_a_model_that_computes_twice_ends_with_the_figures_read_not_a_question() -> None:
    chat = V2Chat(
        STOP,
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) multiplié par deux est 8,4."),
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) est 4,2, ce qui donne 8,4."),
    )
    chat.ask(MULTIPLY)

    (answer,) = chat.answers()
    text = answer["text"]
    assert text.startswith(NO_COMPUTATION) and not text.startswith(CLARIFY) and not is_fallback(text)
    assert "[Export Gantt PDF](REQ-11) : position 1 · rice 4.2" in text and "8,4" not in text
    assert answer["refs"] == [{"type": "request", "id": 11}]


def test_a_figure_refused_on_a_question_that_asks_no_computation_still_ends_with_the_question() -> None:
    chat = V2Chat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) touche 99 comptes."),
        answer_json("[Export Gantt PDF](REQ-11) touche 98 comptes."),
    )
    chat.ask("Combien de comptes touche REQ-11 ?")
    assert chat.answers()[0]["text"].startswith(CLARIFY)


@pytest.mark.parametrize(
    ("message", "computes"),
    [
        (MULTIPLY, True),
        ("Additionne les RICE des trois premières demandes.", True),
        ("Quelle est la moyenne des efforts du prochain sprint ?", True),
        ("Donne-moi le double de son effort.", True),
        ("Quel écart entre REQ-11 et REQ-12 ?", True),
        ("Comment est calculé le RICE ?", False),  # the method, not a computation
        ("Les webhooks arrivent en double depuis hier.", False),
        ("Quel est le RICE de REQ-11 ?", False),
    ],
)
def test_the_po_asks_for_a_computation_in_her_own_words(message: str, computes: bool) -> None:
    assert asks_to_compute(message) is computes


@pytest.mark.parametrize(
    ("message", "supposes"),
    [
        ("Si l'effort de REQ-12 tombait à 2 points, passerait-elle dans le prochain sprint ?", True),
        ("Et si REQ-12 passait en Must ?", True),
        ("S'il fallait un horizon de 2 sprints, qu'est-ce qui sortirait ?", True),
        ("Que changerait une lentille enterprise ?", True),
        ("REQ-12 est-elle dans le prochain sprint ?", False),
        ("Dis-moi si REQ-12 est au-dessus de la ligne de coupe.", False),
        ("Passe REQ-12 en Must.", False),  # a real change: propose_priority, not a what-if
    ],
)
def test_the_po_supposes_a_change_to_the_plan(message: str, supposes: bool) -> None:
    assert asks_what_if(message) is supposes


def test_a_what_if_is_said_to_the_model_only_where_simulate_ranking_is_bound() -> None:
    question = "Si l'effort de REQ-12 tombait à 1 point, passerait-elle dans le prochain sprint ?"
    v2 = V2Chat(tool_call("simulate_ranking", changes=[{"request": "REQ-12", "effort_points": 1}]), STOP)
    v2.model.script.append(answer_json("Oui : [SSO SAML](REQ-12) entrerait dans le prochain sprint."))
    v2.ask(question)
    assert WHAT_IF_NOTE in v2.screen_seen(0)
    assert v2.answers()[0]["fallback"] is False

    v1 = Chat(STOP, answer_json("[SSO SAML](REQ-12) est 2e."))
    v1.ask(question)
    assert WHAT_IF_NOTE not in v1.screen_seen(0)  # v1 has no simulate_ranking: the note would misroute


def test_a_what_if_offers_simulate_ranking_alone_in_its_first_round_then_every_tool() -> None:
    """Golden rebench of 2026-12-08 (132 q12): with the note alone, Gemma read the method four times and
    computed the move itself, refused twice. LM Studio ignores `tool_choice`, so code offers the one tool."""
    question = "Si l'effort de REQ-12 tombait à 1 point, passerait-elle dans le prochain sprint ?"
    chat = V2Chat(tool_call("simulate_ranking", changes=[{"request": "REQ-12", "effort_points": 1}]), STOP)
    chat.model.script.append(answer_json("Oui : [SSO SAML](REQ-12) entrerait dans le prochain sprint."))
    outcome = chat.ask(question)
    offered = [[t["function"]["name"] for t in tools] for tools in chat.model.tools]
    assert offered[0] == ["simulate_ranking"]  # the first round: the what-if's tool alone
    assert offered[1] == list(V2.reads)  # once it ran, every tool is back
    assert chat.runs.runs[outcome.run_id]["stats"]["steered"] == "simulate_ranking"


def test_a_message_that_is_not_a_what_if_is_offered_every_tool() -> None:
    chat = V2Chat(STOP, answer_json("[SSO SAML](REQ-12) est 2e."))
    outcome = chat.ask("Où en est REQ-12 dans le plan ?")
    assert [t["function"]["name"] for t in chat.model.tools[0]] == list(V2.reads)
    assert chat.runs.runs[outcome.run_id]["stats"]["steered"] is None


def test_the_steering_needs_simulate_ranking_bound_and_a_first_round() -> None:
    question = "Et si REQ-12 passait en Must ?"
    with_it = bound_tools(V2, False, None)
    assert list(steered(with_it, {"question": question, "rounds": 0})) == ["simulate_ranking"]
    assert steered(with_it, {"question": question, "rounds": 1}) == with_it  # after a round: all of them
    without = {k: v for k, v in with_it.items() if k != "simulate_ranking"}  # a skill without the tool
    assert steered(without, {"question": question, "rounds": 0}) == without


# ── 2. « ta doc » is René's documentation; « le wiki » is Cadenza's ─────────────────────────────────


@pytest.mark.parametrize(
    ("message", "own"),
    [
        ("Qu'est-ce qui reste à venir côté sécurité, d'après ta doc ?", True),
        ("Comment tu as documenté la page des réglages ?", True),
        ("Que dit ta documentation sur le tri des bugs ?", True),
        ("D'après votre doc, à quoi sert la console ?", True),
        ("Que dit le wiki sur les offres ?", False),
        ("Compare ta doc et le wiki sur les quotas.", False),  # both named: no note
        ("Quelle documentation pour l'API ?", False),
    ],
)
def test_the_po_names_rene_s_own_docs(message: str, own: bool) -> None:
    assert asks_own_docs(message) is own


def test_ta_doc_is_said_to_the_model_with_the_docs_search_of_the_bound_set() -> None:
    v2 = V2Chat(STOP, STOP, answer_json("Rien."))
    v2.ask("Qu'est-ce qui reste à venir côté sécurité, d'après ta doc ?")
    assert "« ta doc » est ta propre documentation, celle de René (search(scope=docs))" in v2.screen_seen(0)
    assert "« Ta doc », « ta documentation »" in v2.system_seen(0)  # the rule, in the instructions


# ── 3. A feedback's path to its theme goes through its request ──────────────────────────────────────


def test_a_feedback_reads_its_path_to_the_theme_through_its_request() -> None:
    result = run("get_items", {"refs": ["FB-101"]}, V2Data())
    (item,) = result.data["items"]
    assert item["chemin_vers_le_theme"] == ["FB-101 → REQ-11 → TH-1"]
    assert {"feedback": [101], "request": [11], "theme": [1]}.items() <= {
        k: v for k, v in result.refs.items() if k in ("feedback", "request", "theme")
    }.items()


# ── 4. « l'autre »: one object, or code asks which ──────────────────────────────────────────────────


def test_l_autre_is_the_one_other_object_of_the_working_set() -> None:
    focus = Focus(primary=REQ11, working_set=(REQ11, REQ12))
    follow = follow_up("Et pour l'autre ?", focus, None, [])
    assert (follow.refs, follow.words, follow.which_other) == ((REQ12,), ("l'autre",), None)


def test_l_autre_with_several_candidates_or_none_asks_which() -> None:
    several = Focus(primary=REQ11, working_set=(REQ11, REQ12, REQ14))
    assert follow_up("Et pour l'autre ?", several, None, []).which_other == (REQ12, REQ14)
    typed = f"Et l{TYPOGRAPHIC_APOSTROPHE}autre ?"  # the apostrophe a phone types
    assert follow_up(typed, Focus(), None, []).which_other == ()
    assert follow_up("Et pour l'autre thème ?", several, None, []).which_other == ()  # none of that type
    assert follow_up("Comme je disais l'autre jour, ça bloque.", several, None, []).which_other is None
    assert follow_up("REQ-11 et l'autre ?", several, None, [REQ11]).which_other is None  # she named one
    asked = ask_other((REQ12, REQ14))
    assert "[REQ-12](REQ-12) (une demande)" in asked and "[REQ-14](REQ-14)" in asked and asked.count("?") >= 1


def test_l_autre_in_a_new_conversation_gets_a_question_from_code_and_no_model_call() -> None:
    chat = V2Chat()  # an empty script: any model call fails the test
    chat.ask("Et pour l'autre ?")
    (answer,) = chat.answers()
    assert answer["clarify"] is True and answer["text"] == NO_OTHER
    assert [e for e in chat.events if e["type"] == "tool_call"] == []


def test_l_autre_after_a_list_names_its_candidates_and_after_the_subject_reads_the_other() -> None:
    chat = V2Chat(
        tool_call("list_items", type="request", sort="rank"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) puis [SSO SAML](REQ-12)."),
    )
    chat.ask("Quelles demandes sont en tête du plan ?")
    chat.ask("Et pour l'autre ?")  # no subject: both rows are candidates
    asked = chat.answers()[-1]
    assert asked["clarify"] is True
    assert "[REQ-11](REQ-11)" in asked["text"] and "[REQ-12](REQ-12)" in asked["text"]

    chat.model.script += [STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."), STOP]
    chat.model.script.append(answer_json("[SSO SAML](REQ-12) est 2e."))
    chat.ask("Parle-moi de REQ-11.")
    chat.ask("Et pour l'autre ?")  # REQ-11 the subject: REQ-12 is the other, read by code
    reads = [e for e in chat.events if e["type"] == "tool_call" and e.get("auto")]
    assert reads[-1]["args"] == {"refs": ["REQ-12"]}
    assert asyncio.run(read_focus(chat.saver, THREAD)).primary == REQ11  # a pointing word moves no subject


# ── 5. A search's sections are the nearest, not always an answer ────────────────────────────────────


def test_a_wiki_search_says_its_sections_may_not_answer_and_to_cite_none_then() -> None:
    result = run("search", {"query": "politique de conservation", "scope": "wiki"}, Hits({"fr": [hit(3)]}))
    note = result.data["note_pertinence"]
    assert "pas forcément celles qui répondent" in note and "le wiki Cadenza n'en parle pas" in note
    empty = run("search", {"query": "conservation", "scope": "wiki"}, Hits({}))
    assert "note_pertinence" not in empty.data  # nothing found says so on its own


# ── 6. The skill the PO started reaches the answer call ─────────────────────────────────────────────


def test_point_du_jour_s_method_reaches_the_answer_call_which_lists_the_drafts_by_key() -> None:
    chat = V2Chat(STOP, STOP, answer_json("Rien de nouveau."))  # no tool: the reminder, then the answer
    chat.ask("/point")
    answer_system = str(chat.model.seen[-1][0].content)
    assert "« Point du jour » (/point, version 2)" in answer_system
    assert "chacune par sa clé, `[US-<n>](US-<n>)`" in answer_system

    plain = V2Chat(STOP, STOP, answer_json("Bonjour."))
    plain.ask("Bonjour")
    assert "Compétence en cours" in str(plain.model.seen[-1][0].content)
    assert "Point du jour" not in str(plain.model.seen[-1][0].content)


# ── 7. The cut line names its neighbours with their positions ───────────────────────────────────────


def test_the_request_just_under_the_cut_line_is_named_with_its_own_position() -> None:
    """The 112 q09 shape: three requests fit, the 4th is just below; `ligne_de_coupe: 3` is a count."""
    plan = plan_of(
        [
            feature(1, 11, "Export Gantt PDF", 4.2, ["101"]),
            feature(2, 12, "SSO SAML", 3.1, ["102"]),
            feature(3, 14, "Push Android", 2.0, ["101"]),
            feature(4, 16, "Webhooks", 1.1, ["102"], next_sprint=False, rice_rank=9),
        ]
    )

    class Planned(V2Data):
        async def plan(self, lens: str | None) -> Any:
            return plan

    result = run("list_items", {"type": "request", "sort": "rank", "limit": 2}, Planned())
    data = result.data
    assert data["ligne_de_coupe"] == 3
    above, below = data["derniere_au_dessus"], data["premiere_sous_la_ligne"]
    assert (above["ref"], above["position"], below["ref"], below["position"]) == ("REQ-14", 3, "REQ-16", 4)
    assert "pas une position" in data["plan_note"]
    assert {14, 16} <= set(result.refs["request"])  # citable although past the rows shown


# ── A refused call, said plainly; `ref` read for `request` (ADR-100) ───────────────────────────────


# Each tool acting on one request, with its other required arguments (any valid value).
SINGLE_REQUEST: dict[str, tuple[type[BaseModel], dict[str, Any]]] = {
    "propose_priority": (ProposePriorityArgs, {"moscow": "must", "note": "Urgent pour un client."}),
    "draft_story": (StoryArgs, {}),
    "propose_move": (ProposeMoveArgs, {"theme": "TH-1"}),
    "propose_delete": (ProposeDeleteArgs, {}),
}


@pytest.mark.parametrize("name", sorted(SINGLE_REQUEST))
def test_a_tool_on_one_request_reads_ref_as_request_and_its_schema_still_says_request(name: str) -> None:
    args, others = SINGLE_REQUEST[name]
    properties = args.model_json_schema()["properties"]
    assert "request" in properties and "ref" not in properties
    assert args.model_validate({"ref": "REQ-240", **others}) == args.model_validate(
        {"request": "REQ-240", **others}
    )


def test_a_what_if_s_change_reads_ref_as_request_gemma_s_call_of_session_136() -> None:
    gemma = SimulateRankingArgs.model_validate({"changes": [{"effort_points": 2, "ref": "REQ-240"}]})
    assert gemma.changes[0].request == 240
    change = SimulateRankingArgs.model_json_schema()["$defs"]["HypotheticalChange"]["properties"]
    assert "request" in change and "ref" not in change


def test_an_invalid_call_is_told_in_french_which_field_is_missing_unknown_and_accepted() -> None:
    args = V2_TOOLS["simulate_ranking"].spec.args
    with pytest.raises(ValidationError) as e:
        args.model_validate({"changes": [{"effort_points": 2, "req": "REQ-240"}]})
    assert invalid_args(args, e.value) == (
        "champ manquant : changes.0.request (la demande, REQ-<n>) ; champ inconnu : changes.0.req ; "
        "champs acceptés (changes : request, impact_level, effort_points, moscow)"
    )


def test_an_invalid_value_is_told_by_its_place_and_lists_no_fields() -> None:
    class Top(BaseModel):
        top: int

    with pytest.raises(ValidationError) as e:
        Top.model_validate({"top": "beaucoup"})
    said = invalid_args(Top, e.value)
    assert said.startswith("top : ") and "champs acceptés" not in said and "pydantic.dev" not in said
