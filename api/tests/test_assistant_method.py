"""René's method tool, `get_method` (TU.4 lane C1): the list of topics, one topic by key or by a word, the
refusals the model reads, and an answer that writes the code's thresholds passing the figure check."""

import asyncio
import json
from collections.abc import Collection, Sequence
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.method import NO_SECTION, GetMethodArgs
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.v1 import V1, V1_TOOLS
from app.assistant.tools.sets.v2 import V2, V2_TOOLS
from app.domain.method import KEYS, REFERENCE_PAGE, MethodRules
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import SectionLink
from app.seed.world import load_world
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.fakes import answer_json, tool_call

STRATEGY = load_world().strategy


METHOD_PAGE = "La méthode de René, règle par règle"
RICE_SECTION = 70  # a section id of the fake index: never a real one (ADR-072's placeholders)


def link(i: int, heading: str, page_slug: str = REFERENCE_PAGE) -> SectionLink:
    url = f"https://docs.test/fr/{page_slug}/#{i}"
    return SectionLink(
        id=i, source="docs", page_slug=page_slug, page_title=METHOD_PAGE, heading=heading, url=url
    )


class MethodData(FakeData):
    """`FakeData` with the method port (the canon's own `strategy.yaml`) and an index holding the method
    page's sections by heading (`sections`), recording each lookup."""

    def __init__(self, sections: Sequence[SectionLink] = ()) -> None:
        super().__init__()
        self.sections = list(sections)
        self.looked_up: list[tuple[tuple[str, ...], Source, Lang, str | None]] = []

    def method_rules(self) -> MethodRules:
        return MethodRules.of(STRATEGY)

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        self.looked_up.append((tuple(headings), source, lang, page_slug))
        return [s for s in self.sections if s.heading in headings and page_slug in (None, s.page_slug)]


def method(data: MethodData | None = None, **args: Any) -> ToolResult:
    tool = V1_TOOLS["get_method"]
    env = ToolEnv(data=data or MethodData(), drafts=FakeDrafts())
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
    assert "page" not in data  # no path to link: the section, when the index holds it, is the source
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


def test_words_naming_no_topic_say_so_list_the_topics_and_point_to_the_docs_and_the_wiki() -> None:
    """Lane E4, ADR-079: a miss is a result, not an error, and it no longer sends the model back to
    `get_method`: how the app or the console works is the docs search's, Cadenza's product the wiki's."""
    result = method(topic="<police d'affichage>")
    data = result.data
    assert data["trouve"] is False and data["sujet_demande"] == "\u2039police d'affichage>"
    assert [x["sujet"] for x in data["sujets"]] == list(KEYS)
    assert {"sujet": "rapprochement_backlog", "titre": "Le rapprochement avec le backlog"} in data["sujets"]
    note = data["note"]
    assert "ne nomme aucun sujet de la méthode" in note
    assert "l'application ou de la console de René" in note and "search_docs" in note
    assert "produit Cadenza : search_wiki" in note
    assert result.count == 0 and result.refs == {}  # nothing citable


def test_v2_reads_the_miss_in_its_own_words() -> None:
    tool = V2_TOOLS["get_method"]
    env = ToolEnv(data=MethodData(), drafts=FakeDrafts())
    result = asyncio.run(tool.run(tool.spec.args.model_validate({"topic": "<police d'affichage>"}), env))
    assert "search(scope=docs)" in result.data["note"] and "search(scope=wiki)" in result.data["note"]
    assert "search_docs" not in result.data["note"]


def test_method_and_docs_say_apart_what_each_answers_in_both_sets() -> None:
    """One line each (lane E4): method = how René analyses and scores; docs = how the app and the console
    work. Read where the model reads it: the tool descriptions and the no-tool reminder's lines."""
    for tools, docs in ((V1_TOOLS, V1_TOOLS["search_docs"]), (V2_TOOLS, V2_TOOLS["search"])):
        method_line = tools["get_method"].spec.description
        assert (
            "Comment René analyse et classe, jamais comment marchent l'application ou la console"
            in method_line
        )
        assert "comment marchent son application et sa console" in docs.spec.description
        assert "boutons, actions, réglages" in docs.spec.description
    for toolset in (V1, V2):
        readers = toolset.readers()
        assert "comment René analyse et classe (regroupement, RICE, MoSCoW, tri des bugs)" in readers
        assert "écrans, boutons, actions, réglages" in readers


def test_the_themes_topic_is_analysis_v2s() -> None:
    """Bench session 28: « themes » described v1 (feedback grouped at 0.395); v2 groups requests."""
    data = method(topic="thèmes").data
    assert data["titre"] == "Les thèmes : regrouper les demandes"
    assert "0,395" not in json.dumps(data, ensure_ascii=False)
    assert "0,395" in method(topic="demandes").data["regle"]  # needs are grouped at 0.395


def test_the_arguments_are_strict() -> None:
    with pytest.raises(ValidationError):
        GetMethodArgs.model_validate({"topic": "rice", "lens": "x"})
    with pytest.raises(ValidationError):
        GetMethodArgs.model_validate({"topic": "r"})
    assert (
        "rice"
        in V1_TOOLS["get_method"].spec.schema()["function"]["parameters"]["properties"]["topic"][
            "description"
        ]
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


# ── Its source, citable (lane E3a, ADR-075) ─────────────────────────────────────────────────────────


def test_a_topic_carries_its_docs_section_found_by_code_on_the_method_page() -> None:
    """Golden after, méthode 1/4 on both models: the result had nothing citable and the models wrote the
    topic's title as a ref (« [Le score RICE](wiki:1) »). The section is now looked up by its heading."""
    data = MethodData([link(RICE_SECTION, "Le score RICE"), link(71, "Le score RICE", "app/other")])
    result = method(data, topic="rice")
    assert result.data["section"] == {
        "ref": f"doc:{RICE_SECTION}",
        "type": "doc",
        "label": "Le score RICE",
        "page": METHOD_PAGE,
    }
    assert "note_section" not in result.data
    assert result.refs == {"doc": [RICE_SECTION]}  # citable in this turn
    assert result.links == {f"doc:{RICE_SECTION}": f"https://docs.test/fr/{REFERENCE_PAGE}/#{RICE_SECTION}"}
    assert data.looked_up == [(("Le score RICE",), "docs", "fr", REFERENCE_PAGE)]


def test_a_topic_whose_section_the_index_lacks_says_so_and_cites_nothing() -> None:
    result = method(MethodData(), topic="triage")
    assert result.data["section"] is None and result.data["note_section"] == NO_SECTION
    assert "ne cite aucune section" in NO_SECTION and result.refs == {} and result.links == {}


def test_the_list_of_topics_looks_up_no_section() -> None:
    data = MethodData([link(RICE_SECTION, "Le score RICE")])
    assert method(data).refs == {} and data.looked_up == []


def test_an_answer_citing_the_topics_section_by_its_title_passes_the_check() -> None:
    told = f"La formule est décrite dans [Le score RICE](doc:{RICE_SECTION})."
    data = MethodData([link(RICE_SECTION, "Le score RICE")])
    chat = Chat(tool_call("get_method", topic="rice"), STOP, answer_json(told), data=data)

    chat.ask("Où est décrite la formule du score ?")

    [answer] = chat.answers()
    assert answer["fallback"] is False and answer["refs"] == [{"type": "doc", "id": RICE_SECTION}]


def test_without_a_section_an_invented_one_is_still_refused() -> None:
    invented = answer_json(f"Voir [Le score RICE](doc:{RICE_SECTION}).")
    chat = Chat(tool_call("get_method", topic="rice"), STOP, invented, invented, data=MethodData())

    chat.ask("Où est décrite la formule du score ?")

    # René v2.3 (owner rule B): never cited: the link is dropped by code, its words kept
    (answer,) = chat.answers()
    assert answer["text"] == "Voir Le score RICE." and answer["dropped_links"] == [f"doc:{RICE_SECTION}"]
