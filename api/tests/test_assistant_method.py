"""René's method tool, `get_method` (TU.4 lane C1): the list of topics, one topic by key or by a word, the
refusals the model reads, and an answer that writes the code's thresholds passing the figure check."""

import asyncio
import json
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.method import KEYS, MethodRules
from app.graphs.assistant_base import ToolEnv, ToolError, ToolResult
from app.graphs.assistant_method import GetMethodArgs
from app.graphs.assistant_tools import TOOLS
from app.seed.world import load_world
from tests.fakes import answer_json, tool_call
from tests.test_assistant_graph import STOP, Chat
from tests.test_assistant_tools import FakeData, FakeDrafts

STRATEGY = load_world().strategy


class MethodData(FakeData):
    """`FakeData` with the method port: the canon's own `strategy.yaml`."""

    def method_rules(self) -> MethodRules:
        return MethodRules.of(STRATEGY)


def method(**args: Any) -> ToolResult:
    tool = TOOLS["get_method"]
    env = ToolEnv(data=MethodData(), drafts=FakeDrafts())
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), env))


def test_no_topic_lists_every_topic_with_its_french_title() -> None:
    result = method()
    assert [x["sujet"] for x in result.data["sujets"]] == list(KEYS)
    assert result.data["sujets"][0] == {"sujet": "themes", "titre": "Les thèmes : regrouper les demandes"}
    assert result.count == len(KEYS) and result.refs == {}


def test_a_topic_gives_its_rule_parameters_example_and_page() -> None:
    data = method(topic="triage").data
    assert data["sujet"] == "triage" and data["titre"] == "Le tri des bugs (S1 à S3)"
    assert "S1 = bloquant et large" in data["regle"]
    assert data["parametres"][0] == {
        "nom": "bloquant : comptes en urgence au moins",
        "valeur": STRATEGY.triage.blocking_accounts,
        "source": "seed/world/strategy.yaml · triage.blocking_accounts",
    }
    assert data["exemple"]["resultat"].endswith("Second cas : bloquant oui, large oui : S1.")
    assert data["page"] == "/fr/legacy/product/understand/#le-tri-des-bugs-construit"
    assert "font foi" in data["note"]


def test_a_share_is_given_as_the_code_holds_it_and_as_a_percentage() -> None:
    [must] = [p for p in method(topic="moscow").data["parametres"] if p["source"].endswith("moscow.must")]
    assert must["valeur"] == STRATEGY.scoring.moscow.must and must["en_pourcentage"] == "60 %"


@pytest.mark.parametrize(
    ("asked", "key"),
    [
        ("S1", "triage"),
        ("thème en pic", "tendances"),
        ("Capacité", "moscow"),
        ("RICE", "rice"),
        ("thèmes en hausse", "tendances"),
        ("regroupement des thèmes", "themes"),
        ("gravité", "triage"),
        ("besoins", "demandes"),
    ],
)
def test_a_word_names_its_topic(asked: str, key: str) -> None:
    assert method(topic=asked).data["sujet"] == key


def test_a_word_naming_several_topics_is_refused_with_their_keys() -> None:
    with pytest.raises(ToolError) as refused:
        method(topic="RICE et MoSCoW")
    assert "plusieurs sujets : rice (Le score RICE) ; moscow (MoSCoW et la capacité)" in str(refused.value)


def test_an_unknown_topic_is_refused_with_every_topic_and_its_title() -> None:
    with pytest.raises(ToolError) as refused:
        method(topic="<météo>")
    assert "aucun sujet de méthode ne correspond à « \u2039météo> »" in str(refused.value)
    assert "rapprochement_backlog (Le rapprochement avec le backlog)" in str(refused.value)
    assert all(k in str(refused.value) for k in KEYS)


def test_the_themes_topic_is_analysis_v2s() -> None:
    """Bench session 28: « themes » described v1 (feedback grouped at 0.395); v2 groups requests."""
    data = method(topic="thèmes").data
    assert data["titre"] == "Les thèmes : regrouper les demandes"
    assert "0,395" not in json.dumps(data, ensure_ascii=False)
    assert data["page"] == "/fr/core/graphs/#analyse"
    assert "0,395" in method(topic="demandes").data["regle"]  # needs are grouped at 0.395


def test_the_arguments_are_strict() -> None:
    with pytest.raises(ValidationError):
        GetMethodArgs.model_validate({"topic": "rice", "lens": "x"})
    with pytest.raises(ValidationError):
        GetMethodArgs.model_validate({"topic": "r"})
    assert (
        "rice"
        in TOOLS["get_method"].spec.schema()["function"]["parameters"]["properties"]["topic"]["description"]
    )


def test_the_thresholds_the_eval_expects_are_figures_of_the_result() -> None:
    """The eval's `rule` oracles (triage: 2 and 5; trends: 14 and 8) are numbers an answer may write."""
    triage = method(topic="triage").figures()
    assert {Decimal(STRATEGY.triage.blocking_accounts), Decimal(STRATEGY.triage.large_accounts)} <= triage
    assert {Decimal(14), Decimal(8)} <= method(topic="tendances").figures()


def test_no_result_holds_an_address_or_a_contact() -> None:
    every = [method(), *(method(topic=k) for k in KEYS)]
    text = json.dumps([r.data for r in every], ensure_ascii=False)
    assert not any(word in text for word in ("@", "contacts", "author", "email"))


def test_an_answer_writing_the_codes_thresholds_passes_the_check() -> None:
    told = (
        "Un bug est S1 quand il est bloquant (2 comptes en urgence 3) et large (5 comptes, ou un enterprise)."
    )
    chat = Chat(tool_call("get_method", topic="triage"), STOP, answer_json(told), data=MethodData())

    chat.ask("Qu'est-ce qui fait qu'un bug est classé S1 ?")

    [answer] = chat.answers()
    assert answer["fallback"] is False and answer["text"] == told
    [result] = [e for e in chat.events if e["type"] == "tool_result"]
    assert result["summary"] == {"count": 1, "ids": {}} and "error" not in result
