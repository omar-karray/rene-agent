"""Lane E3a (ADR-075): what René reads from the wiki and the canon is citable where it should be, and the keys
those texts write are checked wherever a tool renders them, offline.

- A module read whole carries its wiki page's « limites connues » section (citable this turn) and its page's
  other sections (to read next); golden after: the portal's limits were answered from the module alone.
- A seed backlog key (« BL-30 ») in a knowledge text is written beside the CAD key Plane gives it, or so it is
  no key; in a module's lines and a need's reason too (Gemma cited « BL-30 » and was refused).
- The no-tool reminder names every reader of the bound set (written by code), a module read for a word of
  the question does not silence it, and an earlier answer carries no tool lines to imitate.
"""

import asyncio
from collections.abc import Collection, Sequence
from dataclasses import replace
from typing import Any

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.assistant.memory.history import TOOLS_USED
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.canon import LIMITS_HEADING, NO_WIKI_PAGE
from app.assistant.tools.readers.knowledge import ABSENT, UNCHECKED, keys_in_sections
from app.assistant.tools.result import ToolResult
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v1 import V1, V1_TOOLS
from app.assistant.tools.sets.v2 import V2, V2_TOOLS
from app.assistant.views import ANSWER, NUDGE, SYSTEM
from app.retrieval.chunking import Lang, Source, chunk_page
from app.retrieval.knowledge import read_pages
from app.retrieval.knowledge_search import KnowledgeSection, PageSection, SectionLink
from app.seed.world import load_world
from tests.fakes import answer_json, tool_call
from tests.test_assistant_backlog import WORLD as BACKLOG
from tests.test_assistant_backlog import BacklogData
from tests.test_assistant_canon import CanonData
from tests.test_assistant_graph import STOP, Chat
from tests.test_assistant_tools import FakeDrafts
from tests.test_knowledge import REPO

CANON = load_world()
PORTAL = next(m for m in CANON.modules if m.id == "client_portal")
LIMITS_ID, ROLE_ID, PLANS_ID = 501, 500, 502  # section ids of the fake index: never real ones


def run(name: str, args: dict[str, Any], data: Any) -> ToolResult:
    tool = V1_TOOLS[name]
    env = ToolEnv(data=data, drafts=FakeDrafts())
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), env))


class WikiCanon(CanonData):
    """The canon, and a wiki index holding the portal's page: its limits section and two others."""

    def __init__(self, indexed: bool = True) -> None:
        super().__init__()
        self.indexed = indexed
        self.page = (
            PageSection(id=ROLE_ID, heading=f"{PORTAL.name} : rôle du module"),
            PageSection(id=LIMITS_ID, heading=LIMITS_HEADING.format(name=PORTAL.name)),
            PageSection(id=PLANS_ID, heading=f"{PORTAL.name} : offres"),
        )

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        heading = LIMITS_HEADING.format(name=PORTAL.name)
        if not self.indexed or heading not in headings or (source, lang) != ("wiki", "fr"):
            return []
        url = "https://wiki.test/produit/module-portail-client/#limites"
        return [
            SectionLink(
                id=LIMITS_ID, source="wiki", page_slug="p", page_title=PORTAL.name, heading=heading, url=url
            )
        ]

    async def merged_into(self, refs: Sequence[Any]) -> dict[Any, Any]:
        return {}  # the six's `get_items` reads it first; nothing merged here

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        if section_id != LIMITS_ID:
            return None
        return KnowledgeSection(
            id=LIMITS_ID,
            source="wiki",
            lang="fr",
            page_slug="p",
            page_title=PORTAL.name,
            heading=self.page[1].heading,
            anchor="limites",
            text="…",
            url_path="/p/",
            url="https://wiki.test/p/#limites",
            released_on=None,
            page_sections=self.page,
        )


# ── A module's wiki section (item 13) ───────────────────────────────────────────────────────────────


def test_every_module_of_the_canon_has_its_limits_section_on_the_wiki() -> None:
    """The heading code looks up is the wiki's own (`seed/docs`): a renamed section fails here."""
    wiki = [c for p in read_pages(REPO) if p.source == "wiki" for c in chunk_page(p)]
    headings = {c.heading for c in wiki}
    for module in CANON.modules:
        assert LIMITS_HEADING.format(name=module.name) in headings, module.id


def test_a_module_read_whole_carries_its_limits_section_citable_and_its_page() -> None:
    result = run("get_object", {"ref": f"module:{PORTAL.id}"}, WikiCanon())
    assert result.data["section_limites"] == {
        "ref": f"wiki:{LIMITS_ID}",
        "type": "wiki",
        "label": f"{PORTAL.name} : limites connues",
        "page": PORTAL.name,
    }
    assert [s["ref"] for s in result.data["autres_sections"]] == [f"wiki:{ROLE_ID}", f"wiki:{PLANS_ID}"]
    assert result.refs["wiki"] == [LIMITS_ID]  # the other sections are read before they are cited
    assert result.links == {f"wiki:{LIMITS_ID}": "https://wiki.test/produit/module-portail-client/#limites"}
    same = run("get_product_modules", {"module": PORTAL.name}, WikiCanon())
    assert same.data == result.data


def test_a_module_whose_page_the_index_lacks_says_so() -> None:
    result = run("get_object", {"ref": f"module:{PORTAL.id}"}, WikiCanon(indexed=False))
    assert result.data["section_limites"] is None and result.data["note_wiki"] == NO_WIKI_PAGE
    assert "wiki" not in result.refs


def test_an_answer_citing_the_modules_limits_section_passes_the_check() -> None:
    told = f"Le portail est en lecture seule ([{PORTAL.name} : limites connues](wiki:{LIMITS_ID}))."
    chat = Chat(STOP, STOP, answer_json(told), data=WikiCanon())  # a module alone: reminded once

    chat.ask(f"Que dit-on des limites du {PORTAL.name.lower()} ?")

    [answer] = chat.answers()
    assert answer["fallback"] is False and {"type": "wiki", "id": LIMITS_ID} in answer["refs"]


# ── Seed keys in every knowledge text (item 14) ─────────────────────────────────────────────────────


def keys(texts: Sequence[str | None], data: Any) -> tuple[list[str | None], dict[str, list[int]]]:
    out, refs = asyncio.run(keys_in_sections(texts, ToolEnv(data=data, drafts=FakeDrafts())))
    return out, dict(refs)


def test_a_seed_key_is_written_beside_its_cad_key_and_cited_by_it() -> None:
    seq = BACKLOG.seq("Tâches récurrentes")  # BL-07 in the backlog world
    texts, refs = keys(["Pas de répétition (BL-07) ni de modèle (BL-99).", None], BacklogData())
    assert texts == [
        f"Pas de répétition (CAD-{seq} (aussi nommé BL-07)) ni de modèle (BL n°99 ({ABSENT})).",
        None,
    ]
    assert refs == {"backlog": [seq]}


def test_with_plane_unreadable_a_seed_key_says_it_was_not_checked() -> None:
    texts, refs = keys(["Lecture seule (BL-07)."], BacklogData(world=None))
    assert texts == [f"Lecture seule (BL n°7 ({UNCHECKED}))."] and refs == {}
    raised, _ = keys(["Lecture seule (BL-07)."], BacklogData(raises=True))
    assert raised == texts


class BacklogCanon(WikiCanon):
    """The canon's modules with the backlog world's Plane snapshot."""

    async def backlog(self) -> Any:
        return BACKLOG.index


def test_a_modules_lines_have_their_seed_keys_checked() -> None:
    gantt = next(m for m in CANON.modules if m.id == "gantt")
    assert any("BL-11" in line for line in gantt.known_limits)  # the canon writes it, the world maps it
    result = run("get_object", {"ref": "module:gantt"}, BacklogCanon())
    seq = BACKLOG.seq("Suivi du temps")  # BL-11 in the backlog world
    assert any(f"CAD-{seq} (aussi nommé BL-11)" in line for line in result.data["limites"])
    assert seq in result.refs["backlog"]
    listed = run("get_product_modules", {}, BacklogCanon())
    gantt_row = next(i for i in listed.data["items"] if i["ref"] == "module:gantt")
    assert gantt_row["limites"] == result.data["limites"] and seq in listed.refs["backlog"]


# ── The six's module is classic's (lane E5, ADR-082: E3a's open question) ───────────────────────────


def run_v2(name: str, args: dict[str, Any], data: Any) -> ToolResult:
    tool = V2_TOOLS[name]
    env = ToolEnv(data=data, drafts=FakeDrafts())
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), env))


def test_the_v2_module_shows_its_mapped_keys_and_its_wiki_section_and_may_cite_them() -> None:
    """Golden pass 2: `get_items` on a module, its limits said « BL-30 »; Gemma cited the CAD key, which the
    item's refs did not hold (they were its relations only) and fell back."""
    v1 = run("get_object", {"ref": "module:gantt"}, BacklogCanon()).data
    (gantt,) = run_v2("get_items", {"refs": ["module:gantt"]}, BacklogCanon()).data["items"]
    seq = BACKLOG.seq("Suivi du temps")
    assert gantt["limites"] == v1["limites"]
    assert any(f"CAD-{seq} (aussi nommé BL-11)" in line for line in gantt["limites"])
    assert seq in run_v2("get_items", {"refs": ["module:gantt"]}, BacklogCanon()).refs["backlog"]

    portal = run_v2("get_items", {"refs": [f"module:{PORTAL.id}"]}, WikiCanon())
    (item,) = portal.data["items"]
    whole = run("get_object", {"ref": f"module:{PORTAL.id}"}, WikiCanon()).data
    for name in ("section_limites", "autres_sections"):
        assert item[name] == whole[name], name
    assert item["note_wiki"] == whole["note_wiki"].replace("get_object", "get_items")  # six's words
    assert portal.refs["wiki"] == [LIMITS_ID]  # the limits section, citable; the others are read first
    assert portal.links == {f"wiki:{LIMITS_ID}": "https://wiki.test/produit/module-portail-client/#limites"}


def test_the_v2_module_list_maps_the_seed_keys_as_the_v1_list() -> None:
    listed = run_v2("list_items", {"type": "module"}, BacklogCanon())
    v1 = run("get_product_modules", {}, BacklogCanon())
    gantt = next(i for i in listed.data["items"] if i["ref"] == "module:gantt")
    v1_gantt = next(i for i in v1.data["items"] if i["ref"] == "module:gantt")
    assert gantt["facts"]["limites"] == v1_gantt["limites"]
    assert listed.refs.get("backlog") == v1.refs.get("backlog")  # what the list writes, citable


# ── The no-tool reminder (item 12) ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("toolset", [V1, V2], ids=lambda s: s.name)
def test_the_reminder_names_every_read_tool_of_the_bound_set_and_no_other(toolset: ToolSet) -> None:
    """Golden after: the reminder named five readers by hand, never the wiki, the docs, the method or the
    backlog; Gemma ignored it in all 13 runs it was sent. Now code writes the bound set's readers in."""
    reminder = NUDGE.render_user(lecteurs=toolset.readers())
    for name in toolset.reads:
        assert f"`{name}`" in reminder, name
    others = {n for s in (V1, V2) for n in s.reads} - set(toolset.reads)
    assert not [n for n in others if f"`{n}`" in reminder]
    assert "question sur toi" not in reminder  # a question on René's method or docs is read, not guessed


def test_a_tool_set_with_a_reader_the_reminder_does_not_name_fails_to_build() -> None:
    gists = {k: v for k, v in V1.gists.items() if k != "search_wiki"}
    with pytest.raises(ValueError, match="one gist per read tool"):
        replace(V1, gists=gists)


def test_a_module_read_for_a_word_of_the_question_keeps_the_reminder() -> None:
    """Golden after (run 1251): a word of the question prefetched a module, the reminder was skipped, and the
    answer came from the module's lines with no wiki search, missing the offer's quota. A module: context."""
    told = f"Le portail est en lecture seule ([{PORTAL.name} : limites connues](wiki:{LIMITS_ID}))."
    chat = Chat(STOP, STOP, answer_json(told), data=WikiCanon())

    chat.ask(f"Le {PORTAL.name.lower()} permet-il de modifier une tâche ?")

    assert [e["args"] for e in chat.events if e["type"] == "tool_call"] == [{"ref": f"module:{PORTAL.id}"}]
    reminder = str(chat.model.seen[1][-1].content)
    assert reminder.startswith("Tu n'as appelé aucun outil") and "`search_wiki`" in reminder
    assert chat.answers()[0]["fallback"] is False


def test_an_earlier_answer_carries_no_tool_lines_its_question_does() -> None:
    """Gemma wrote « [outils utilisés] … » in its own text, as the earlier answers it saw did, instead of
    calling a tool: what René read is now noted under the earlier question, never in an answer."""
    chat = Chat(
        tool_call("search_feedback", query="Gantt"),
        STOP,
        answer_json("Voir [FB-101](FB-101)."),
        STOP,
        STOP,
        answer_json("Oui, [FB-101](FB-101) encore."),
    )
    chat.ask("Quels retours sur le Gantt ?")
    chat.ask("Et le premier ?")

    earlier = chat.model.seen[3]
    [question] = [m for m in earlier if isinstance(m, HumanMessage) and TOOLS_USED in str(m.content)]
    assert str(question.content).startswith("Quels retours sur le Gantt ?")
    assert "search_feedback : 3 résultats" in str(question.content)
    answers = [m for m in earlier if isinstance(m, AIMessage) and not m.tool_calls]
    assert answers and all(TOOLS_USED not in str(m.content) for m in answers)


# ── « Nom(ACC-05) » (item 5) ────────────────────────────────────────────────────────────────────────


def test_a_name_glued_to_its_key_is_shown_as_its_link() -> None:
    """Bench s32 to s38: « Logistique Varenne(ACC-05) », half a chip. Code knows the account's name from the
    list's rows and writes the link; the check had already passed on the key."""
    chat = Chat(
        tool_call("list_accounts", segment="enterprise", limit=3),
        STOP,
        answer_json("Le plus actif : Groupe Hexalis(ACC-01), 4 retours."),
        data=CanonData(),
    )
    chat.ask("Quel compte enterprise est le plus actif ?")

    [answer] = chat.answers()
    assert answer["fallback"] is False
    assert answer["text"] == "Le plus actif : [Groupe Hexalis](ACC-01), 4 retours."


# ── The prompts a run sent (item 7 of E3, « before/after by data ») ──────────────────────────────────


def test_a_run_records_the_versions_of_the_prompts_its_calls_sent() -> None:
    plain = Chat(tool_call("search_feedback", query="Gantt"), STOP, answer_json("Voir [FB-101](FB-101)."))
    outcome = plain.ask("Quels retours sur le Gantt ?")
    assert plain.runs.runs[outcome.run_id]["stats"]["prompts"] == {
        SYSTEM.name: SYSTEM.version,
        ANSWER.name: ANSWER.version,
    }
    reminded = Chat(STOP, STOP, answer_json("Bonjour."))
    outcome = reminded.ask("Bonjour")
    assert reminded.runs.runs[outcome.run_id]["stats"]["prompts"] == {
        SYSTEM.name: SYSTEM.version,
        NUDGE.name: NUDGE.version,
        ANSWER.name: ANSWER.version,
    }
