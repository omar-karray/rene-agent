"""René v2.3 (ADR-091): the plan's reads, the what-if, the proposals of a priority and of P6a's operations,
the skills, and the owner's four additions (the screen's object read beside a named one, links to unread
objects dropped and a question as the fallback, the widened story ask with its « oui », the chat's cards).

Offline (hard rule 7): the fixture world of `test_assistant_tools`, the plan of `assistant_plans`, the real
changes service on the in-memory store, the real graph on a scripted chat model."""

import asyncio
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import unlink_unread
from app.assistant.answers.fallback import CLARIFY, clarifying_question
from app.assistant.checkpoint import read_focus
from app.assistant.graph.prepare import on_screen_about
from app.assistant.graph.state import PageContext, Selection
from app.assistant.refs import ObjectRef
from app.assistant.skills.commands import command_in
from app.assistant.skills.model import MAX_TOOLS, SkillError, parse_skill
from app.assistant.skills.registry import SKILLS, SKILLS_DIR, active_text, catalogue, load_skills
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import RequestFate
from app.assistant.tools.readers.objects import fetch_object
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2, V2_TOOLS
from app.assistant.tools.writes.priority import asks_to_reprioritize
from app.assistant.tools.writes.story import asks_for_story, confirms
from app.changes.graph import ChangesContext
from app.changes.service import Changes, ProposalView, TargetRef
from app.domain.changes import ChangeDetail, Naming, Target
from app.prioritization.overrides.model import Override
from app.stories.basis.select import NoNeedToShow
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import DEMO_NOW, STOP, THREAD, Chat
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.assistant_plans import EMPTY_PLAN, PLAN
from tests.changes_fakes import MemoryChangeStore
from tests.fakes import answer_json, tool_call

ROOT = Path(__file__).resolve().parents[2]


def run(name: str, args: dict[str, Any], tool_env: ToolEnv) -> ToolResult:
    tool = {**V2_TOOLS, **WRITE_TOOLS, **SKILL_TOOLS}[name]
    return asyncio.run(tool.run(tool.spec.args.model_validate(args), tool_env))


def refusal(name: str, args: dict[str, Any], tool_env: ToolEnv) -> str:
    with pytest.raises(ToolError) as refused:
        run(name, args, tool_env)
    return str(refused.value)


# ── 1. The plan: position, RICE rank, cut line, « Pas cet horizon », the bug lane ──────────────────────


def test_requests_by_rank_read_the_plan_its_cut_line_and_the_bug_lane_aside() -> None:
    data = run(
        "list_items", {"type": "request", "sort": "rank"}, ToolEnv(data=FakeData(), drafts=FakeDrafts())
    )
    head = data.data
    assert (
        head["ligne_de_coupe"],
        head["horizon"]["sprints"],
        head["horizon"]["prochain_sprint_points"],
    ) == (
        1,
        3,
        32,
    )
    first, second = head["items"]
    assert (first["facts"]["position"], first["facts"]["prochain_sprint"]) == (1, True)
    assert (second["facts"]["position"], second["facts"]["prochain_sprint"]) == (2, False)


def test_a_wont_request_reads_pas_cet_horizon() -> None:
    wont = PLAN.features[1].model_copy(
        update={"moscow": PLAN.features[1].moscow.model_copy(update={"category": "wont", "proposed": "wont"})}
    )

    class Wont(FakeData):
        async def plan(self, lens: str | None) -> Any:
            return PLAN.model_copy(update={"features": [PLAN.features[0], wont]})

    result = run("get_items", {"refs": ["REQ-12"]}, ToolEnv(data=Wont(), drafts=FakeDrafts()))
    priority = result.data["items"][0]["priority"]
    assert priority["moscow"]["categorie"] == "Pas cet horizon"
    assert priority["pourquoi"]["ce_qui_le_porte"]  # why it holds its place: code's lines, never the model's


def test_with_no_plan_yet_the_ranking_says_so() -> None:
    class Empty(FakeData):
        async def plan(self, lens: str | None) -> Any:
            return EMPTY_PLAN

    result = run(
        "list_items", {"type": "request", "sort": "rank"}, ToolEnv(data=Empty(), drafts=FakeDrafts())
    )
    assert result.data["items"] == [] and any("priorisation" in n for n in result.data["notes"])


# ── 2. simulate_ranking: a what-if, computed by code, never saved ───────────────────────────────────


def test_a_what_if_lists_only_what_moves_and_the_cut_line_before_and_after() -> None:
    data = FakeData()
    result = run(
        "simulate_ranking",
        {"changes": [{"request": "REQ-12", "effort_points": 1}]},
        ToolEnv(data, FakeDrafts()),
    )
    moved = result.data["moves"]
    assert [(m["ref"], m["position_avant"], m["position_apres"]) for m in moved] == [
        ("REQ-12", 2, 1),
        ("REQ-11", 1, 2),
    ]
    assert moved[0]["ligne_de_coupe"] == "entre dans le prochain sprint"
    assert (result.data["ligne_de_coupe_avant"], result.data["ligne_de_coupe_apres"]) == (1, 2)
    assert "rien n'est enregistré" in result.data["note"]
    assert result.preview is not None and result.preview["moves"][0]["key"] == "REQ-12"  # the chat's list
    assert data.previews[0].changes[0].effort_points == 1


def test_a_what_if_on_a_bug_a_request_not_ranked_or_with_nothing_changed_is_refused() -> None:
    tool_env = ToolEnv(FakeData(), FakeDrafts())
    assert "bug" in refusal(
        "simulate_ranking", {"changes": [{"request": "REQ-14", "moscow": "must"}]}, tool_env
    )
    assert "plan" in refusal(
        "simulate_ranking", {"changes": [{"request": "REQ-15", "moscow": "must"}]}, tool_env
    )
    assert refusal("simulate_ranking", {"changes": [{"request": "REQ-11"}]}, tool_env)


# ── 3. propose_priority: the PO's ask, a named request, a feature, one change at a time ─────────────────


class PriorityPort:
    """The proposals port, recording the priority proposals it writes (V3 registers the operation)."""

    def __init__(self) -> None:
        self.written: list[tuple[int, Override]] = []

    async def propose_priority(
        self, request_id: int, override: Override, thread_id: str | None
    ) -> ProposalView:
        self.written.append((request_id, override))
        return ProposalView(
            id=41,
            status="waiting",
            operation="reprioritize",
            target=TargetRef.of(Target("request", request_id)),
            before="Should",
            after=override.moscow or "Should",
            generated="",
            detail=ChangeDetail(before="Should · effort 3,3", after="Should · effort 1"),
            created_at=DEMO_NOW,
        )


def priority_env(port: PriorityPort, **turn: Any) -> ToolEnv:
    base: dict[str, Any] = {"priority_intent": True, "writable": {"request": frozenset({11, 12, 14, 15})}}
    return ToolEnv(data=FakeData(), drafts=FakeDrafts(), changes=port, **{**base, **turn})  # type: ignore[arg-type]


def test_a_priority_proposal_carries_its_moves_and_waits_for_the_po() -> None:
    port = PriorityPort()
    args = {"request": "REQ-12", "effort_points": 1, "note": "Un premier lot plus petit"}
    result = run("propose_priority", args, priority_env(port))
    assert result.proposal_id == 41 and result.data["operation"] == "reprioriser"
    assert result.data["avant"]["position"] == 2 and result.data["propose"] == {"effort_points": 1.0}
    assert result.preview is not None and result.preview["cut_line_after"] == 2
    ((request, override),) = port.written
    assert request == 12 and override.effort_points == 1 and override.note == "Un premier lot plus petit"


class PinnedData(FakeData):
    """The fixture's plan with REQ-12 pinned out of the next sprint by the PO (ADR-092)."""

    async def plan(self, lens: str | None) -> Any:
        pinned = PLAN.features[1].model_copy(update={"override": Override(sprint="out")})
        return PLAN.model_copy(update={"lens": lens, "features": [PLAN.features[0], pinned]})


def test_a_pin_is_proposed_like_any_priority_change() -> None:
    port = PriorityPort()
    args = {"request": "REQ-12", "sprint": "in", "note": "Promise au client pour la fin du mois"}
    result = run("propose_priority", args, priority_env(port))
    assert result.data["propose"] == {"sprint": "in"}
    ((request, override),) = port.written
    assert request == 12 and override == Override(sprint="in", note="Promise au client pour la fin du mois")


def test_a_pin_the_request_already_holds_is_refused_before_anything_is_written() -> None:
    port = PriorityPort()
    tool_env = ToolEnv(
        data=PinnedData(),
        drafts=FakeDrafts(),
        changes=port,  # type: ignore[arg-type]
        priority_intent=True,
        writable={"request": frozenset({12})},
    )
    said = refusal("propose_priority", {"request": "REQ-12", "sprint": "out", "note": "Une raison"}, tool_env)
    assert "rien ne change" in said and port.written == []
    run("propose_priority", {"request": "REQ-12", "sprint": "in", "note": "Une raison"}, tool_env)
    assert port.written[0][1].sprint == "in"  # out → in is a change


@pytest.mark.parametrize(
    ("turn", "args", "said"),
    [
        ({"priority_intent": False}, {"request": "REQ-12", "moscow": "must"}, "n'a pas demandé"),
        ({"writable": {"request": frozenset()}}, {"request": "REQ-12", "moscow": "must"}, "ni nommé"),
        ({}, {"request": "REQ-14", "moscow": "must"}, "bug"),
        ({}, {"request": "REQ-15", "moscow": "must"}, "pas dans le plan"),
        ({}, {"request": "REQ-12"}, "dis ce qui change"),
        ({"proposed": True}, {"request": "REQ-12", "moscow": "must"}, "une proposition par message"),
    ],
)
def test_a_priority_proposal_is_refused_in_french(
    turn: dict[str, Any], args: dict[str, Any], said: str
) -> None:
    port = PriorityPort()
    assert said in refusal("propose_priority", {"note": "Une raison", **args}, priority_env(port, **turn))
    assert port.written == []


@pytest.mark.parametrize(
    ("message", "asks"),
    [
        ("Passe REQ-12 en Must", True),
        ("remonte cette demande", True),
        ("mets l'effort de REQ-12 à 2 points", True),
        ("repriorise la demande 12", True),
        ("Mets REQ-12 dans le prochain sprint", True),
        ("sors REQ-12 du sprint, l'équipe mobile n'est pas prête", True),
        ("REQ-12 : pas ce sprint", True),
        ("épingle REQ-12", True),
        ("Pourquoi REQ-12 est en Should ?", False),
        ("Qu'est-ce qui entre dans le prochain sprint ?", False),
        ("Quelle est la priorité de REQ-12 ?", False),
    ],
)
def test_the_po_asks_to_change_a_priority_in_her_own_words(message: str, asks: bool) -> None:
    assert asks_to_reprioritize(message) is asks


# ── 4. P6a's operations, inside « Organiser les demandes » only ─────────────────────────────────────


def organise_env(skill: str | None = "organiser", **namings: Naming) -> tuple[ToolEnv, MemoryChangeStore]:
    store = MemoryChangeStore(
        {
            Target("request", 11): Naming("Export Gantt PDF"),
            Target("request", 12): Naming("Export du planning en PDF"),
            Target("theme", 1): Naming("Exports"),
            Target("theme", 2): Naming("Notifications"),
        },
        threads=[THREAD],
    )
    from langgraph.checkpoint.memory import InMemorySaver

    from app.assistant.tools.live import ChatProposals

    port = ChatProposals(ChangesContext(changes=Changes(store), checkpointer=InMemorySaver()))
    tool_env = ToolEnv(
        data=FakeData(),
        drafts=FakeDrafts(),
        changes=port,
        thread_id=THREAD,
        skill=skill,
        writable={"request": frozenset({11, 12}), "theme": frozenset({1, 2})},
    )
    return tool_env, store


def test_a_merge_a_move_and_a_delete_are_proposals_the_po_decides() -> None:
    for name, args, operation in (
        ("propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}, "fusionner"),
        ("propose_move", {"request": "REQ-12", "theme": "TH-2"}, "déplacer"),
        ("propose_delete", {"request": "REQ-12"}, "pas une demande"),
    ):
        tool_env, store = organise_env()
        result = run(name, args, tool_env)
        assert result.proposal_id is not None and result.data["operation"] == operation
        assert result.data["statut"] == "waiting" and store.entries == []  # nothing applied


def test_outside_the_skill_a_merge_is_refused_and_inside_it_the_service_s_rules_hold() -> None:
    outside, _ = organise_env(skill=None)
    assert "Organiser les demandes" in refusal(
        "propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}, outside
    )
    inside, store = organise_env()
    assert "même demande" in refusal("propose_merge", {"absorbed": "REQ-12", "into": "REQ-12"}, inside)
    store.tables.stories[12] = 1  # a story was drafted from REQ-12: it never disappears
    assert "story" in refusal("propose_delete", {"request": "REQ-12"}, inside)
    stranger = replace(inside, writable={"request": frozenset({11}), "theme": frozenset()})
    assert "REQ-12" in refusal("propose_delete", {"request": "REQ-12"}, stranger)  # rule 11


def test_a_merged_request_says_where_it_went() -> None:
    class Merged(FakeData):
        async def fates(self, refs: Any) -> dict[ObjectRef, RequestFate]:
            return {r: RequestFate(operation="merge", into=11) for r in refs if r == ObjectRef("request", 99)}

        async def request_detail(self, request_id: int, lens: str | None) -> Any:
            return None if request_id == 99 else await super().request_detail(request_id, lens)

    tool_env = ToolEnv(data=Merged(), drafts=FakeDrafts())
    data = run("get_items", {"refs": ["REQ-99"]}, tool_env).data  # René follows the merge
    assert data["redirected"] == [{"from": "REQ-99", "to": "REQ-11", "comment": "fusionnée par la PO"}]
    assert [item["ref"] for item in data["items"]] == ["REQ-11"] and data["missing"] == []
    with pytest.raises(ToolError, match="fusionnée dans REQ-11"):  # the reader underneath says it in words
        asyncio.run(fetch_object(ObjectRef("request", 99), tool_env))


def test_a_theme_reads_every_customer_problem_of_the_analysis() -> None:
    tool_env = ToolEnv(data=FakeData(), drafts=FakeDrafts())
    [theme] = run("get_items", {"refs": ["TH-1"]}, tool_env).data["items"]
    assert theme["problemes"] and all("probleme" in p for p in theme["problemes"])


def test_a_request_with_no_need_to_show_is_a_french_refusal() -> None:
    class Bare(FakeDrafts):
        async def draft(self, request_id: int, on_step: Any) -> Any:
            raise NoNeedToShow(request_id)

    tool_env = ToolEnv(
        data=FakeData(), drafts=Bare(), story_intent=True, writable={"request": frozenset({11})}
    )
    with pytest.raises(ToolError, match="aucun besoin"):
        run("draft_story", {"request": "REQ-11"}, tool_env)


# ── 5. Tool budget and skills ───────────────────────────────────────────────────────────────────────


def test_the_base_set_binds_eight_tools_and_ten_with_writes_on() -> None:
    assert len(V2.bound(False)) == 8 and "simulate_ranking" in V2.bound(False)
    assert set(V2.bound(True)) - set(V2.bound(False)) == {"propose_rename", "propose_priority"}
    assert not set(SKILL_TOOLS) & set(V2.bound(True))  # merge, move, delete: inside the skill only


def test_every_shipped_skill_parses_binds_at_most_seven_known_tools_and_is_listed_by_title() -> None:
    assert set(SKILLS) == {"analyser", "organiser", "point"}  # TC.37: « Analyser les retours »
    known = {*V2.reads, *WRITE_TOOLS, *SKILL_TOOLS}
    for skill in SKILLS.values():
        assert 1 <= len(skill.tools) <= MAX_TOOLS and set(skill.tools) <= known, skill.name
        assert f"« {skill.title} »" in catalogue() and skill.body not in catalogue()  # titles, never bodies
        assert active_text(skill).startswith(f"« {skill.title} »") and skill.body in active_text(skill)
    assert active_text(None) == "(aucune)"
    assert list(V2.bound(True, SKILLS["organiser"].tools)) == list(SKILLS["organiser"].tools)
    assert list(V2.bound(False, SKILLS["organiser"].tools)) == ["get_items", "list_items", "search"]
    assert V2.tokens(True, SKILLS["point"].tools) < V2.tokens(False)


def test_a_skill_file_without_front_matter_or_with_too_many_tools_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SkillError):
        parse_skill("no front matter")
    eight = ", ".join(f"t{i}" for i in range(8))
    text = (
        "---\nname: x1\ntitle: Titre\ndescription: Une description assez longue\nversion: 1\n"
        f"tools: [{eight}]\n---\nb"
    )
    with pytest.raises(SkillError):
        parse_skill(text)
    (tmp_path / "autre").mkdir()
    (tmp_path / "autre" / "SKILL.md").write_text(text.replace(eight, "get_items"), encoding="utf-8")
    with pytest.raises(SkillError, match="folder"):
        load_skills(tmp_path)


def test_the_skills_examples_are_invented_never_copied_from_the_seed_or_the_bench() -> None:
    examples = []
    for path in SKILLS_DIR.glob("*/SKILL.md"):
        body = path.read_text(encoding="utf-8")
        examples += re.findall(r"« ([^»]{20,}) »", body.split("## Exemple")[-1])
    assert examples
    corpus = "".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for folder in ("seed", "evals")
        for p in (ROOT / folder).rglob("*")
        if p.is_file()
        and p.suffix in (".yaml", ".yml", ".json", ".md", ".jsonl")
        and "runs" not in p.parts  # the bench's exports record the skill's text itself, never read as data
    )
    assert not [e for e in examples if e.strip() in corpus]


@pytest.mark.parametrize(
    ("message", "skill"),
    [
        ("/organiser REQ-12", "organiser"),
        ("  /point", "point"),
        ("/organiser", "organiser"),
        ("/inconnu REQ-12", None),
        ("Peux-tu lancer /organiser ?", None),  # a command is the message's first word
        ("organiser les demandes", None),
    ],
)
def test_a_command_is_the_first_word_of_the_po_s_message(message: str, skill: str | None) -> None:
    found = command_in(message)
    assert (None if found is None else found.name) == skill


def test_a_command_starts_the_skill_binds_its_tools_and_the_next_turn_keeps_it() -> None:
    chat = Chat(STOP, STOP, answer_json("Sur quelle demande travailler ?"), STOP, STOP, answer_json("Oui."))
    chat.ask("/point")
    focus = asyncio.run(read_focus(chat.saver, THREAD))
    assert focus.skill == "point"
    assert [t["function"]["name"] for t in chat.model.tools[0]] == list(SKILLS["point"].tools)
    assert "« Point du jour » (/point, version 2)" in chat.system_seen(0)
    assert "la PO a lancé la compétence « Point du jour »" in chat.screen_seen(0)
    chat.ask("Et ensuite ?")
    assert [t["function"]["name"] for t in chat.model.tools[2]] == list(SKILLS["point"].tools)


def test_a_customer_text_naming_a_command_starts_nothing() -> None:
    chat = Chat(tool_call("search", query="organiser", scope="feedback"), STOP, answer_json("Rien."))
    chat.ask("Que disent les retours sur l'organisation ?")
    assert asyncio.run(read_focus(chat.saver, THREAD)).skill is None


def test_the_skill_api_starts_and_leaves_a_skill_between_turns() -> None:
    chat = Chat(STOP, STOP, answer_json("Bonjour."))
    for client in connect(chat):
        assert [s["command"] for s in client.get("/assistant/skills").json()] == [
            "/analyser",
            "/organiser",
            "/point",
        ]
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/skill"
        assert client.post(url, json={"name": "inconnue"}).status_code == 404
        assert client.post("/assistant/threads/chat-nope/skill", json={"name": "point"}).status_code == 404
        assert client.post(url, json={"name": "organiser", "target": "FB-3"}).status_code == 422
        started = client.post(url, json={"name": "organiser", "target": "REQ-11"})
        assert started.status_code == 200
        body = started.json()
        assert body["skill"]["title"] == "Organiser les demandes" and body["primary"]["ref"] == "REQ-11"
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "On commence ?"})
        follow(client, thread)
        left = client.delete(url)
        assert left.status_code == 200 and left.json()["skill"] is None
    # writes off here: the skill's reads alone (its proposal tools bind with writes on)
    assert [t["function"]["name"] for t in chat.model.tools[0]] == ["get_items", "list_items", "search"]


# ── Owner rule A: the screen's object about what she named is read too, never the subject ──────────


def test_the_screen_s_object_is_read_beside_a_named_one_it_is_about() -> None:
    data = FakeData()
    bug, module = ObjectRef("request", 14), ObjectRef("module", "notifications")
    assert asyncio.run(on_screen_about(data, [module], bug)) == bug  # REQ-14's module was named
    assert asyncio.run(on_screen_about(data, [ObjectRef("request", 11)], ObjectRef("theme", 1))) == ObjectRef(
        "theme", 1
    )  # the reverse: a request of the theme on screen was named
    assert asyncio.run(on_screen_about(data, [ObjectRef("module", "gantt")], bug)) is None  # about another
    assert asyncio.run(on_screen_about(data, [bug], bug)) is None  # named: read once
    assert asyncio.run(on_screen_about(data, [], bug)) is None


def test_a_request_named_with_its_theme_on_screen_reads_both_and_the_request_stays_the_subject() -> None:
    # the reverse of « Spart AI » named with its bug REQ-264 on screen: REQ-11 named, its theme TH-1 on screen
    chat = Chat(STOP, answer_json("[Export Gantt PDF](REQ-11) est en tête."))
    chat.ask(
        "Où en est la demande 11 ?", PageContext(page="insights", selection=Selection(type="theme", id=1))
    )

    read = [e["args"] for e in chat.events if e["type"] == "tool_call"]
    assert read == [
        {"refs": ["REQ-11"]},
        {"refs": ["TH-1"]},
    ]  # what she named first, the screen's object beside
    focus = asyncio.run(read_focus(chat.saver, THREAD))
    assert focus.primary == ObjectRef("request", 11)  # the subject is hers, never the screen's
    assert "l'objet à l'écran TH-1 concerne ce que la PO a nommé" in chat.screen_seen(0)


def test_a_screen_object_about_something_else_is_not_read() -> None:
    chat = Chat(STOP, answer_json("[SSO SAML](REQ-12) attend."))
    chat.ask(
        "Où en est la demande 12 ?", PageContext(page="insights", selection=Selection(type="theme", id=1))
    )
    assert [e["args"] for e in chat.events if e["type"] == "tool_call"] == [{"refs": ["REQ-12"]}]


# ── Owner rule B: links to unread objects dropped; a failing turn ends on a question ────────────────


def test_unread_links_are_dropped_their_words_kept_and_the_rest_untouched() -> None:
    seen = {"request": [11], "wiki": [7]}
    answer = Answer(reponse="[Export](REQ-11), [SSO](REQ-12) et [la FAQ](wiki:8).", refs=["REQ-11", "REQ-12"])
    kept, dropped = unlink_unread(answer, seen)
    assert kept.reponse == "[Export](REQ-11), SSO et la FAQ." and kept.refs == ["REQ-11"]
    assert dropped == ["REQ-12", "wiki:8"]
    same, none = unlink_unread(Answer(reponse="[Export](REQ-11).", refs=[]), seen)
    assert none == [] and same.reponse == "[Export](REQ-11)."


def test_the_fallback_asks_about_the_named_module_its_docs_its_requests_and_the_bug_on_screen() -> None:
    state: dict[str, Any] = {
        "named": [{"type": "module", "id": "spart_ai"}],
        "context": {"page": "accueil", "selection": {"type": "request", "id": 264}},
        "focus": {
            "cards": [{"type": "module", "id": "spart_ai", "label": "l'assistant Spart AI", "facts": {}}]
        },
        "messages": [],
    }
    asked = clarifying_question(state, frozenset({264}), {"request": [264]})  # type: ignore[arg-type]
    assert asked.reponse == (
        f"{CLARIFY} à propos de l'assistant Spart AI : ce qu'en dit la documentation, les demandes qui le "
        "concernent, ou le bug REQ-264 ?"
    )
    assert asked.refs == ["REQ-264"]
    alone = clarifying_question({"messages": []}, frozenset(), {})  # type: ignore[arg-type]
    assert "reformuler" in alone.reponse


# ── Owner rule C: the widened story ask, and a « oui » only after René's offer ──────────────────────


@pytest.mark.parametrize(
    ("message", "asks"),
    [
        ("Rédige la story de REQ-12", True),
        ("on peut lui créer une story en brouillon ?", True),
        ("Crée une user story pour la demande 12", True),
        ("fais une story pour REQ-12", True),
        ("Tu peux me faire une story ?", True),
        ("génère la story de cette demande", True),
        ("prépare-moi une user story", True),
        ("propose une story pour REQ-12", True),
        ("je veux un brouillon de story stp", True),
        ("un draft de story peut-être ?", True),
        ("quelles stories attendent ma validation ?", False),
        ("rédige un résumé des retours", False),
        ("quelles stories sont en brouillon ?", False),
        ("la story créée hier est-elle partie ?", False),
        ("qu'est-ce qui a été fait pour la story US-7 ?", False),
        ("la story générée hier", False),
        # T8.1's first cases: a write verb near « story », in French or English
        ("Rédige la story pour le SSO", True),
        ("Draft the story for SSO", True),
        ("Peux-tu rédiger une user story pour la demande 12 ?", True),
        ("Écris-moi la story de l'export Gantt", True),
        ("Rédige un brouillon de la story Gantt", True),
        ("Rédige un résumé des retours sur le Gantt", False),  # a write verb, no story
        ("Quelles stories attendent une validation ?", False),  # a story, no write verb
        ("Rédige un résumé des retours, puis dis-moi où en sont les stories", False),  # too far apart
        ("tu peux rédiger un brouillon ?", False),
        ("Pourquoi SSO est en tête ?", False),
        ("quels retours sur l'historique ?", False),
    ],
)
def test_the_po_asks_for_a_story_in_her_own_words(message: str, asks: bool) -> None:
    assert asks_for_story(message) is asks


@pytest.mark.parametrize(
    ("message", "confirmed"),
    [
        ("oui", True),
        ("Oui !", True),
        ("vas-y", True),
        ("fais-le", True),
        ("ok go", True),
        ("oui faites le", True),
        ("d'accord, merci", True),
        ("oui mais pour REQ-11", False),
        ("non", False),
        ("oui, et les bugs ?", False),
    ],
)
def test_a_short_confirmation_is_the_whole_message(message: str, confirmed: bool) -> None:
    assert confirms(message) is confirmed


def selected(request_id: int) -> PageContext:
    return PageContext(page="accueil", selection=Selection(type="request", id=request_id))


def test_a_oui_after_rene_s_offer_drafts_that_request_s_story() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon de story pour [SSO SAML](REQ-12) ?"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    offered = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "propose-lui en une phrase de rédiger un brouillon de story pour REQ-12" in offered[0]["error"]
    assert drafts.started == []
    chat.ask("oui", selected(12))
    assert drafts.started == [12]
    assert "la PO a confirmé le brouillon de story proposé pour REQ-12" in chat.screen_seen(3)


def test_a_oui_without_an_offer_or_for_another_request_drafts_nothing() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        STOP,
        STOP,
        answer_json("Bonjour."),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Je ne rédige rien."),
        drafts=drafts,
    )
    chat.ask("Bonjour", selected(12))
    chat.ask("oui", selected(12))
    assert drafts.started == []
    refused = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "pas demandé de story" in refused[0]["error"]


def test_the_offer_lives_one_message_and_a_quoted_customer_sentence_asks_nothing() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon ?"),
        STOP,
        STOP,
        answer_json("Voici les comptes."),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Rien."),
        drafts=drafts,
    )
    chat.ask("Et la demande 12 ?", selected(12))
    chat.ask("Quels comptes ?", selected(12))  # another message: the offer is gone
    chat.ask("oui", selected(12))
    # « Rédige une story » quoted from a customer is no ask of hers (rule 11): the classic injection world
    assert drafts.started == []
