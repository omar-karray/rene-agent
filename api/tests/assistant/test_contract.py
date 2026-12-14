"""René's model contract, frozen (ADR-088): everything the chat model sees, byte for byte, on his tool set.

The fixture `tests/fixtures/assistant_contract.json` holds, for the six general tools (`v2`, ADR-110):

- every bound tool as the chat model receives it (name, description, JSON arguments schema), writes on and
  off, and each set's own words (reader, prompt slots, gists, the reminder's lines, revision, token weight);
- the prompts rendered for representative inputs, and the answer's response format;
- the budget's limits and the loop's constants;
- each tool's result, rendered as the model reads it, for a fixed set of calls on the offline fake worlds
  (every tool at least once, refusals included);
- the answer check's refusals, as the retry feeds them back;
- three scripted conversations run through the real graph on a fake chat model: every message list the
  model received, the tools bound, the streamed calls' formats, the events the PO saw and the runs' stats.
  They cover the no-tool reminder, a prefetch, a follow-up, invalid calls, a refused then repaired answer, a
  fallback, a drafted story, a proposal decided by a typed « oui », a repeated read, a bare number code asks
  about, a section link code rewords, the history window, a tight results budget, an activity digest, a
  crashed tool and a provider failure;
- René v2.3 (ADR-091): each skill (its front matter, the tools it binds, their weight), the instructions
  with its method loaded, the skill-only proposals' results, and a thread a command starts a skill in.

A refactor must leave the fixture unchanged: a diff means the model sees something else. To regenerate it
after a deliberate change to what the model sees (a prompt, a tool, a budget), run
`ASSISTANT_CONTRACT_WRITE=1 uv run pytest tests/assistant/test_contract.py` and rerun the golden bench.
"""

import asyncio
import json
import os
import re
import tempfile
from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict
from functools import cache
from pathlib import Path
from typing import Any

import httpx
from langchain_core.messages import AIMessage, BaseMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.answers.answer import ANSWER_CHARS, MAX_REFS, Answer
from app.assistant.answers.check import Refused, check_answer
from app.assistant.answers.fallback import ANGLES, CLARIFY, NAMED_AS
from app.assistant.failure import describe_failure
from app.assistant.graph.agent import MAX_INVALID, MAX_ROUNDS, MAX_TOOL_TURNS
from app.assistant.graph.binding import SKILL_SETS
from app.assistant.graph.state import MAX_QUESTION_CHARS, AssistantContext, PageContext, Selection
from app.assistant.memory.activity import NEW_THREAD, NOTHING
from app.assistant.memory.budget import ContextBudget
from app.assistant.memory.focus import EMPTY, MAX_WORKING_SET, Card, Focus, FollowUp, render_focus
from app.assistant.memory.history import HISTORY_EXCHANGES
from app.assistant.refs import MAX_PREFETCH, Known, ObjectRef, RecordType, writes_external
from app.assistant.skills.registry import SKILLS, active_text, catalogue
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.ports import AccountActivity, CustomerAccount
from app.assistant.tools.readers.backlog import backlog_known
from app.assistant.tools.readers.canon import canon_known
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.registry import TOOLSETS
from app.assistant.tools.sets.toolset import SKILL_TOOLS, ToolSet
from app.assistant.tools.tool import render_result
from app.assistant.turn import run_turn
from app.assistant.views import ANSWER, NUDGE, SYSTEM, po_name_text, system_text
from app.changes.graph import ChangesContext
from app.changes.ops.base import OperationArgs
from app.changes.ops.reprioritize import ReprioritizeArgs
from app.changes.service import Changes, ProposalView, TargetRef
from app.core.llm import LLMRouter, LLMUnavailable, ProviderConfig, response_format
from app.domain.changes import ChangeDetail, Target
from app.domain.method import MethodRules
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSearch, KnowledgeSection, SectionLink
from app.seed.world import load_world
from tests.activity.support.fakes import FakeActivityLog
from tests.activity.support.window import EVENTS, RUNS
from tests.assistant.support.backlog import WORLD as BACKLOG
from tests.assistant.support.canon import ACTIVITY, CUSTOMERS
from tests.assistant.support.chat import DEMO_NOW, ENV, STOP, WIDE_WINDOW, MemoryRuns
from tests.assistant.support.knowledge import section_id
from tests.assistant.support.proposing import change_world
from tests.assistant.support.world import FakeData, FakeDrafts, card
from tests.bugs.support import FakeBugSheets
from tests.bugs.support import card as bug_card
from tests.retrieval.support.knowledge import indexed, make_repo, searcher
from tests.support import paths
from tests.support.fakes import ScriptedToolModel, answer_json, tool_call

FIXTURE = paths.FIXTURES / "assistant_contract.json"
WRITE = os.environ.get("ASSISTANT_CONTRACT_WRITE") == "1"
THREAD = "chat-contract"
SETS: tuple[ToolSetName, ...] = ("v2",)  # René's one tool set since TC.35 (ADR-110)
LONG = 160  # a string longer than this is stored once in `texts` and referred to by its index
CANON = load_world()


# ── The world: every reader the tools of both sets reach ────────────────────────────────────────────


class Knowledge:
    """The knowledge index of `tests/retrieval/test_knowledge.py`'s repository, built once per snapshot in a
    temporary folder."""

    def __init__(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            self.store = asyncio.run(indexed(make_repo(Path(root))))
        self.search: KnowledgeSearch = searcher(self.store)

    def section(self, source: Source, slug: str, anchor: str) -> int:
        return section_id(self.store, source, "fr", slug, anchor)


class ContractData(FakeData):
    """`SixData` with the backlog, the canon, the knowledge index and the method: one world for every tool.
    Number 15 is both a feedback and a request, so a bare « #15 » names two objects (code asks which)."""

    def __init__(self, knowledge: Knowledge, *, crash: bool = False) -> None:
        super().__init__()
        self.knowledge = knowledge.search
        self.crash = crash

    async def themes(self) -> Any:
        if self.crash:
            raise RuntimeError("database is gone")
        return await super().themes()

    async def backlog(self) -> Any:
        return BACKLOG.index

    async def known(self, question: str) -> Known:
        snapshot = BACKLOG.snapshot if writes_external(question) else None
        return canon_known(backlog_known("CAD", snapshot), CUSTOMERS, CANON.modules)

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        if ref_id == 15 and kind in ("feedback", "request"):
            return True
        return await super().exists(kind, ref_id)

    async def customer_accounts(self) -> list[CustomerAccount]:
        return list(CUSTOMERS)

    async def account_activity(self, account_id: str) -> AccountActivity:
        return ACTIVITY if account_id == "ACC-01" else AccountActivity()

    def modules(self) -> Sequence[Any]:
        return CANON.modules

    def method_rules(self) -> MethodRules:
        return MethodRules.of(CANON.strategy)

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        return await self.knowledge.search(query, source=source, lang=lang, limit=limit)

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        return await self.knowledge.section(section_id)

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        return await self.knowledge.headed(headings, source=source, lang=lang, page_slug=page_slug)


class Proposals(ChatProposals):
    """The chat's proposals over the in-memory store (`tests/assistant/support/proposing.py`'s world); a
    priority proposal is answered here with a fixed card, so the fixture does not depend on the plan the
    in-memory store does not hold."""

    async def propose(
        self, args: OperationArgs, thread_id: str | None, annex: Mapping[str, Any] | None = None
    ) -> ProposalView:
        if not isinstance(args, ReprioritizeArgs):
            return await super().propose(args, thread_id, annex)
        request_id, override = args.request, args.override
        target = Target("request", request_id)
        return ProposalView(
            id=900 + request_id,
            status="waiting",
            operation="reprioritize",
            target=TargetRef.of(target),
            before="Should · effort 3,3",
            after=f"{override.moscow or 'should'} · effort {override.effort_points or 3.3}",
            generated="",
            detail=ChangeDetail(before="Should · effort 3,3", after="proposé"),
            thread_id=thread_id,
            created_at=DEMO_NOW,
        )


def proposals() -> ChatProposals:
    return Proposals(ChangesContext(changes=Changes(change_world()), checkpointer=InMemorySaver()))


def tool_env(knowledge: Knowledge, **turn: Any) -> ToolEnv:
    return ToolEnv(
        data=ContractData(knowledge),
        drafts=FakeDrafts({12: card()}),
        changes=proposals(),
        thread_id=THREAD,
        activity=FakeActivityLog(events=list(EVENTS), reports=dict(RUNS)),
        bug_sheets=FakeBugSheets(bug_card(14)),
        **turn,
    )


# ── Normalising: the ids code draws at random, the long texts stored once ───────────────────────────

RANDOM_ID = re.compile(r"\b(pre|call)-[0-9a-f]{12}\b")


class Normaliser:
    def __init__(self) -> None:
        self.ids: dict[str, str] = {}
        self.texts: list[str] = []
        self._index: dict[str, int] = {}

    def _id(self, match: re.Match[str]) -> str:
        return self.ids.setdefault(match.group(0), f"{match.group(1)}-#{len(self.ids) + 1}")

    def __call__(self, value: Any) -> Any:
        if isinstance(value, str):
            text = RANDOM_ID.sub(self._id, value)
            if len(text) <= LONG:
                return text
            if text not in self._index:
                self._index[text] = len(self.texts)
                self.texts.append(text)
            return f"@text:{self._index[text]}"
        if isinstance(value, Mapping):
            return {str(k): self(v) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [self(v) for v in value]
        return value


def message(m: BaseMessage) -> dict[str, Any]:
    out: dict[str, Any] = {"type": m.type, "content": m.content}
    if isinstance(m, AIMessage) and m.tool_calls:
        out["tool_calls"] = [{"name": c["name"], "args": c["args"], "id": c["id"]} for c in m.tool_calls]
    for attribute in ("name", "tool_call_id"):
        if (value := getattr(m, attribute, None)) is not None:
            out[attribute] = value
    return out


def result_of(result: ToolResult) -> dict[str, Any]:
    return {
        "refs": result.refs,
        "count": result.count,
        "story_id": result.story_id,
        "proposal_id": result.proposal_id,
        "links": result.links,
        "filters": result.filters,
    }


# ── The static contract: tools, prompts, constants ──────────────────────────────────────────────────


def toolset_contract(toolset: ToolSet) -> dict[str, Any]:
    return {
        "name": toolset.name,
        "revision": toolset.revision,
        "reader": toolset.reader,
        "read_args": toolset.read_args(ObjectRef("request", 11)),
        "prompt_slots": dict(toolset.prompt_slots),
        "gists": dict(toolset.gists),
        "readers": toolset.readers(),
        "tokens": {"reads": toolset.tokens(False), "writes": toolset.tokens(True)},
        "bound": {
            "reads": [t.spec.schema() for t in toolset.bound(False).values()],
            "writes": [t.spec.schema() for t in toolset.bound(True).values()],
        },
        "flags": {
            name: {"customer_text": t.customer_text, "returns": t.returns}
            for name, t in toolset.bound(True).items()
        },
    }


def prompts_contract(toolset: ToolSet) -> dict[str, Any]:
    day = DEMO_NOW.date().isoformat()
    return {
        "system": system_text(DEMO_NOW, toolset),
        "system_user": SYSTEM.render_user(
            question="Quels retours sur le Gantt ?",
            contexte="- page affichée : Priorisation",
            focus=EMPTY,
            activite=NOTHING,
        ),
        "nudge": NUDGE.render_user(lecteurs=toolset.readers()),
        "answer_system": ANSWER.render_system(
            demo_now=day, nom_po=po_name_text(None), competence_active=active_text(None)
        ),
        "answer_user": ANSWER.render_user(
            question="Quels retours sur le Gantt ?",
            donnees='<donnees_outil nom="x">\n{}\n</donnees_outil>',
            contexte="- (aucun)",
            focus=EMPTY,
            activite=NEW_THREAD,
        ),
        "versions": {p.name: p.version for p in (SYSTEM, NUDGE, ANSWER)},
        # René v2.3 (ADR-091): the instructions inside each skill, its method loaded, and its reminder
        "skills": {
            name: {
                "system": system_text(DEMO_NOW, toolset, skill),
                # ADR-099: the answer call reads the skill's method too
                "answer_system": ANSWER.render_system(
                    demo_now=day, nom_po=po_name_text(None), competence_active=active_text(skill)
                ),
                "nudge": NUDGE.render_user(lecteurs=toolset.readers(toolset.bound(True, skill.tools))),
            }
            for name, skill in SKILLS.items()
        },
    }


def skills_contract() -> dict[str, Any]:
    """Each skill as code reads it (ADR-091) and the tools it binds on each set, writes on and off."""
    return {
        name: {
            "title": skill.title,
            "description": skill.description,
            "version": skill.version,
            "command": skill.command,
            "tools": list(skill.tools),
            "catalogue": catalogue(),
            "bound": {
                set_name: {
                    "reads": list(TOOLSETS[set_name].bound(False, skill.tools)),
                    "writes": [t.spec.schema() for t in TOOLSETS[set_name].bound(True, skill.tools).values()],
                    "tokens": {
                        "reads": TOOLSETS[set_name].tokens(False, skill.tools),
                        "writes": TOOLSETS[set_name].tokens(True, skill.tools),
                    },
                }
                for set_name in sorted(SKILL_SETS)
            },
        }
        for name, skill in SKILLS.items()
    }


def constants() -> dict[str, Any]:
    focus = Focus(
        primary=ObjectRef("request", 11),
        working_set=tuple(ObjectRef("request", i) for i in (11, 12, 14, 15, 16)),
        cards=(Card(ObjectRef("request", 11), "Export Gantt PDF", (("rank", 1), ("rice", 42.5))),),
    )
    return {
        "loop": {
            "MAX_ROUNDS": MAX_ROUNDS,
            "MAX_INVALID": MAX_INVALID,
            "MAX_TOOL_TURNS": MAX_TOOL_TURNS,
            "HISTORY_EXCHANGES": HISTORY_EXCHANGES,
            "ANSWER_CHARS": ANSWER_CHARS,
            "MAX_REFS": MAX_REFS,
            "MAX_QUESTION_CHARS": MAX_QUESTION_CHARS,
            "MAX_PREFETCH": MAX_PREFETCH,
            "MAX_WORKING_SET": MAX_WORKING_SET,
        },
        "budget": asdict(ContextBudget()),
        "answer_format": response_format(Answer),
        "focus_blocks": {
            "whole": render_focus(focus, FollowUp(), limit=400),
            "cut": render_focus(focus, FollowUp(), limit=30),
            "empty": EMPTY,
        },
        "failures": [asdict(describe_failure(error, provider)) for error, provider in failures()],
        "fallback": {  # code's question when an answer fails twice (owner rule B)
            "clarify": CLARIFY,
            "angles": {k: list(v) for k, v in ANGLES.items()},
            "named_as": dict(NAMED_AS),
        },
    }


def failures() -> list[tuple[BaseException, ProviderConfig]]:
    local = ProviderConfig.from_env(
        "local", {"LOCAL_LLM_URL": "http://box.test/v1", "LOCAL_LLM_LABEL": "Box"}
    )
    cloud = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
    request = httpx.Request("POST", "https://api.test/v1/chat/completions")

    def unavailable(cause: BaseException) -> LLMUnavailable:
        try:
            raise LLMUnavailable(f"x: {type(cause).__name__}: {cause}") from cause
        except LLMUnavailable as e:
            return e

    status = httpx.HTTPStatusError("503", request=request, response=httpx.Response(503, request=request))
    refused = httpx.HTTPStatusError("429", request=request, response=httpx.Response(429, request=request))
    return [
        (unavailable(httpx.ConnectError("refused")), local),
        (unavailable(status), cloud),
        (unavailable(refused), cloud),
        (unavailable(httpx.ReadTimeout("slow")), cloud),
        (LLMUnavailable("not allowed"), cloud),
        (RuntimeError("boom"), local),
    ]


def refusals() -> list[str]:
    """The answer check's reasons, as the retry feeds them back."""
    seen = {"request": [11, 12], "feedback": [101], "wiki": [7]}
    sections = {ObjectRef("wiki", 7): ["Vue Gantt : limites connues", "Vue Gantt"]}
    answers = [
        Answer(reponse="Voir [REQ-99](REQ-99).", refs=["REQ-99"]),
        Answer(reponse="Il y a 999 retours sur [Export](REQ-11).", refs=["REQ-11"]),
        Answer(reponse="[FB-12](FB-12) et [la section](wiki:8).", refs=["bad ref"]),
        Answer(reponse="[RUN-744](REQ-12) et [documentées](wiki:7).", refs=[]),
        Answer(reponse="Le retour [REQ-101](REQ-101).", refs=[]),
        Answer(reponse="En tant que chef de projet, je veux exporter.", refs=["module:gantt"]),
    ]
    # René v2.3 (owner rule B): a link to an unread ref is dropped before the check, so the check itself sees
    # it only when called alone (as here); the graph's `AnswerCheck` drops it first.
    out = []
    for answer in answers:
        try:
            check_answer(answer, seen, set(), sections, story_shown=True)
        except Refused as refused:
            out.append(str(refused))
        else:
            out.append("(accepted)")
    return out


# ── Tool results: every tool of both sets, on the fixture worlds ────────────────────────────────────


def calls(knowledge: Knowledge) -> dict[ToolSetName, list[tuple[str, dict[str, Any]]]]:
    wiki = knowledge.section("wiki", "module-vue-gantt", "vue-gantt--limites-connues")
    doc = knowledge.section("docs", "product/assistant", "la-fenêtre")
    cad = f"CAD-{BACKLOG.seq('Exporter le Gantt complet')}"
    objects = ["REQ-11", "REQ-14", "FB-102", "FB-208", "TH-1", "US-7", cad, "ACC-01", "module:gantt"]
    objects += [f"wiki:{wiki}", f"doc:{doc}"]
    return {
        "v2": [
            ("get_items", {"refs": objects[:8]}),
            *[("get_items", {"refs": [ref]}) for ref in objects],
            ("get_items", {"refs": ["REQ-11"], "expand": ["requests", "accounts", "theme", "stories"]}),
            ("get_items", {"refs": ["REQ-999", "TH-1"]}),
            ("list_items", {"type": "request", "sort": "rank"}),
            ("list_items", {"type": "request", "kind": "bug"}),
            ("list_items", {"type": "theme", "sort": "trend"}),
            ("list_items", {"type": "feedback", "limit": 2}),
            ("list_items", {"type": "need", "request": "REQ-11"}),
            ("list_items", {"type": "story"}),
            ("list_items", {"type": "backlog", "by_rene": True}),
            ("list_items", {"type": "account"}),
            ("list_items", {"type": "module"}),
            ("count_items", {"type": "feedback", "days": 30, "group_by": "channel"}),
            ("count_items", {"type": "request", "group_by": "status"}),
            ("count_items", {"type": "theme"}),
            ("search", {"query": "export Gantt", "scope": "feedback"}),
            ("search", {"query": "export Gantt", "scope": "request"}),
            ("search", {"query": "export", "scope": "theme"}),
            ("search", {"query": "export Gantt", "scope": "backlog"}),
            ("search", {"query": "export PDF Gantt", "scope": "wiki"}),
            ("search", {"query": "la fenêtre du chat", "scope": "docs"}),
            ("search", {"query": "x", "scope": "wiki", "segment": "smb"}),
            ("get_method", {"topic": "moscow"}),
            ("get_activity", {"since": "last_visit"}),
            ("draft_story", {"request": "REQ-12"}),
            ("propose_rename", {"ref": "TH-1", "title": "Exports"}),
            ("simulate_ranking", {"changes": [{"request": "REQ-12", "effort_points": 1}]}),
            ("simulate_ranking", {"changes": [{"request": "REQ-11", "moscow": "could"}]}),
            ("simulate_ranking", {"changes": [{"request": "REQ-14", "effort_points": 1}]}),
            (
                "propose_priority",
                {"request": "REQ-12", "effort_points": 1, "note": "Un petit lot suffit au premier client"},
            ),
            ("propose_priority", {"request": "REQ-14", "moscow": "must", "note": "Bloque les comptes"}),
            ("propose_place", {"feedback": "FB-102", "besoin": 2, "into": "REQ-12"}),
            ("propose_place", {"feedback": "FB-208", "into": "sortir"}),
            ("propose_place", {"feedback": "FB-102", "into": "REQ-12"}),
            (
                "propose_create",
                {"feedback": "FB-102", "besoin": 2, "title": "Impression complète du planning"},
            ),
            ("propose_create", {"feedback": "FB-208", "title": "Une demande"}),
            # a base proposal since rev 2 layer 5; FB-101 was never shown: refused (rule 11)
            ("propose_feedback_change", {"op": "exclude", "feedback": "FB-102"}),
            ("propose_feedback_change", {"op": "include", "feedback": "FB-101"}),
        ],
    }


# What the skill-only proposals do inside their skill (the binding decides where they are bound).
SKILL_CALLS: list[tuple[str | None, str, dict[str, Any]]] = [
    ("organiser", "propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}),
    ("organiser", "propose_merge", {"absorbed": "TH-2", "into": "TH-1"}),
    ("organiser", "propose_move", {"request": "REQ-12", "theme": "TH-2"}),
    ("organiser", "propose_delete", {"ref": "REQ-12", "besoins": "plus_tard"}),
    ("organiser", "propose_delete", {"ref": "TH-2"}),
    ("organiser", "propose_merge", {"absorbed": "REQ-12", "into": "REQ-12"}),
    ("organiser", "propose_theme", {"label": "Impression", "requests": ["REQ-12"]}),
    ("organiser", "propose_need_change", {"op": "edit", "feedback": "FB-102", "besoin": 1, "kind": "bug"}),
    ("organiser", "propose_need_change", {"op": "edit", "feedback": "FB-208", "statement": "Une phrase"}),
    (
        "organiser",
        "propose_bug_change",
        {"op": "severity", "request": "REQ-14", "severity": "S1", "note": "Bloquant"},
    ),
    # « Rédiger les stories » (rev 2 layer 4b): René's cards on the waiting draft US-7 of REQ-12
    ("story", "propose_story_edit", {"story": "US-7", "titre": "Se connecter par le SSO de son entreprise"}),
    ("story", "propose_story_edit", {"story": "US-7", "criteres": []}),  # out of bounds: refused
    ("story", "propose_story_set_aside", {"story": "US-7"}),
    ("story", "propose_story_delete", {"story": "US-7"}),
    # Rev 2 layer 4b (ADR-123): a bug's sheet, and a feature refused (its story is `draft_story`'s).
    (None, "draft_bug_sheet", {"request": "REQ-14"}),
    (None, "draft_bug_sheet", {"request": "REQ-11"}),
]


def skill_results(knowledge: Knowledge) -> list[dict[str, Any]]:
    """The skill-only tools' results as the model reads them, each on a fresh store."""
    rows = []
    for skill, tool_name, args in SKILL_CALLS:
        tool = SKILL_TOOLS[tool_name]
        env = tool_env(knowledge).with_turn(
            writable={"request": [11, 12, 14], "theme": [1, 2], "feedback": [101, 102, 208], "story": [7]},
            drafted=False,
            on_step=_no_step,
            skill=skill,
        )
        row: dict[str, Any] = {"skill": skill, "tool": tool_name, "args": args}
        try:
            result = asyncio.run(tool.run(tool.spec.args.model_validate(args), env))
        except ToolError as e:
            row["refusal"] = render_result(tool_name, {"erreur": str(e)})
        else:
            row["rendered"] = render_result(tool_name, result.data)
            row["result"] = result_of(result)
        rows.append(row)
    return rows


async def _no_step(_: str) -> None:
    return None


def tool_results(knowledge: Knowledge) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for name, planned in calls(knowledge).items():
        bound = TOOLSETS[name].bound(True)
        rows = []
        for tool_name, args in planned:
            tool = bound[tool_name]
            env = tool_env(knowledge).with_turn(
                writable={"request": [11, 12, 14], "theme": [1], "feedback": [102, 208]},
                drafted=False,
                on_step=_no_step,
                intent="change",
            )
            row: dict[str, Any] = {"tool": tool_name, "args": args}
            try:
                parsed = tool.spec.args.model_validate(args)
                result = asyncio.run(tool.run(parsed, env))
            except ToolError as e:
                row["refusal"] = render_result(tool_name, {"erreur": str(e)})
            except ValueError as e:  # an argument the schema refuses: the retry's error text
                row["invalid"] = str(e)
            else:
                row["rendered"] = render_result(tool_name, result.data)
                row["result"] = result_of(result)
            rows.append(row)
        out[name] = rows
    return out


# ── Conversations: the real graph on a scripted chat model ──────────────────────────────────────────


def vocabulary(name: ToolSetName) -> dict[str, tuple[str, dict[str, Any]]]:
    return {
        "search": ("search", {"query": "export Gantt", "scope": "feedback"}),
        "read": ("get_items", {"refs": ["REQ-11"]}),
        "bad": ("get_items", {"refs": ["XYZ"]}),
        "rank": ("list_items", {"type": "request", "sort": "rank"}),
        "count": ("count_items", {"type": "feedback", "days": 30}),
        "themes": ("list_items", {"type": "theme", "sort": "trend"}),
        "section": ("get_items", {"refs": ["{wiki}"]}),
        "many": ("get_items", {"refs": ["REQ-14"]}),
    }


class Conversation:
    """One thread of scripted turns on one tool set; records what the model received and the PO saw."""

    def __init__(
        self,
        name: ToolSetName,
        knowledge: Knowledge,
        *,
        budget: ContextBudget | None = None,
        crash: bool = False,
    ) -> None:
        self.toolset = TOOLSETS[name]
        self.words = vocabulary(name)
        self.wiki = knowledge.section("wiki", "module-vue-gantt", "vue-gantt--limites-connues")
        self.model = ScriptedToolModel()
        self.data = ContractData(knowledge, crash=crash)
        self.drafts = FakeDrafts({12: card()})
        self.changes = proposals()
        self.activity = FakeActivityLog(events=list(EVENTS[:20]), reports=dict(RUNS))
        self.saver = InMemorySaver()
        self.runs = MemoryRuns()
        self.budget = budget or ContextBudget(window=WIDE_WINDOW)  # the window code fits each call in
        self.events: list[dict[str, Any]] = []
        self.turns: list[dict[str, Any]] = []

    def call(self, word: str, call_id: str = "") -> AIMessage:
        tool, args = self.words[word]
        text = json.dumps(args).replace("{wiki}", f"wiki:{self.wiki}")
        return tool_call(tool, call_id or f"call-{word}", **json.loads(text))

    def context(self) -> AssistantContext:
        async def emit(event: dict[str, Any]) -> None:
            self.events.append(event)

        return AssistantContext(
            router=LLMRouter(ENV, models={"local": self.model}),
            tools=ToolEnv(data=self.data, drafts=self.drafts, changes=self.changes, activity=self.activity),
            checkpointer=self.saver,
            runs=self.runs,
            demo_now=DEMO_NOW,
            writes=True,
            toolset=self.toolset,
            emit=emit,
            clock=lambda: DEMO_NOW,
            budget=self.budget,
        )

    def ask(self, question: str, *script: Any, page: PageContext | None = None) -> None:
        self.model.script = list(script)
        start = (len(self.model.seen), len(self.model.tools), len(self.model.streamed), len(self.events))
        error: str | None = None
        try:
            outcome = asyncio.run(run_turn(self.context(), THREAD, question, page))
        except Exception as e:  # a failed turn: the thread keeps it, the PO saw its event
            error = type(e).__name__
            run_id = len(self.runs.runs)
        else:
            run_id = outcome.run_id
        assert not self.model.script, f"{question!r}: scripted answers left over"
        stats = dict(self.runs.runs[run_id]["stats"])
        stats.pop("seconds", None)
        stats["steps"] = [s["node"] for s in stats.get("steps", [])]
        self.turns.append(
            {
                "question": question,
                "page": None if page is None else page.model_dump(mode="json"),
                "raised": error,
                "model_inputs": [[message(m) for m in call] for call in self.model.seen[start[0] :]],
                "tools_bound": [
                    [t["function"]["name"] for t in bound] for bound in self.model.tools[start[1] :]
                ],
                "streamed": self.model.streamed[start[2] :],
                "events": [_shown(e) for e in self.events[start[3] :]],
                "stats": stats,
            }
        )


def _shown(event: Mapping[str, Any]) -> dict[str, Any]:
    """An event as the PO saw it, without the times that vary from run to run."""
    return {k: v for k, v in event.items() if k not in ("ms", "seconds")}


def main_thread(name: ToolSetName, knowledge: Knowledge) -> list[dict[str, Any]]:
    c = Conversation(name, knowledge)
    wiki = f"wiki:{c.wiki}"
    c.ask("Bonjour", STOP, STOP, answer_json("Bonjour ! Je peux lire vos retours."))
    c.ask(
        "Quels retours sur le Gantt ?",
        c.call("search"),
        STOP,
        answer_json("Deux clients bloqués : [FB-101](FB-101) et [FB-102](FB-102).", [("feedback", 101)]),
    )
    c.ask(
        "Où en est la demande 11 ?",
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re.", [("request", 11)]),
    )
    c.ask(
        "Quoi faire en premier ?",
        c.call("rank"),
        c.call("count"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) a 999 retours."),
        answer_json("Commencez par [Export Gantt PDF](REQ-11)."),
    )
    c.ask(
        "Combien de retours ce mois-ci ?",
        tool_call("nope_tool", "call-nope"),
        c.call("bad"),
        answer_json("Voir [REQ-99](REQ-99).", [("request", 99)]),
        answer_json("Toujours [REQ-99](REQ-99)."),
    )
    c.ask(
        "Rédige la story de la demande 11",
        tool_call("draft_story", "call-draft", request="REQ-11"),
        STOP,
        answer_json("En tant que chef de projet, je veux exporter le Gantt."),
        answer_json("La story [US-21](US-21) attend votre validation."),
    )
    c.ask(
        "Renomme la demande 11 en « Export complet du Gantt »",
        tool_call("propose_rename", "call-rename", ref="REQ-11", title="Export complet du Gantt"),
        STOP,
        answer_json("Proposition prête pour [Export Gantt PDF](REQ-11) : à vous de décider."),
    )
    c.ask("oui", STOP, STOP, answer_json("C'est appliqué."))
    c.ask(
        "Pourquoi ce rang ?",
        STOP,
        answer_json("[SSO SAML](REQ-12) est classée ainsi par son score."),
        page=PageContext(page="priorisation", selection=Selection(type="request", id=12)),
    )
    c.ask(
        "Relis REQ-11 et REQ-12",
        c.call("read", "call-again"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) et [SSO SAML](REQ-12)."),
    )
    c.ask("Et le #15 ?")
    c.ask(
        "Que dit le wiki des limites du Gantt ?",
        c.call("section"),
        STOP,
        answer_json(f"Elles sont [documentées]({wiki})."),
        answer_json(f"Elles sont bien [documentées]({wiki})."),
    )
    return c.turns


def budget_thread(name: ToolSetName, knowledge: Knowledge) -> list[dict[str, Any]]:
    budget = ContextBudget(focus=60, history=120, results=500, window=WIDE_WINDOW)
    c = Conversation(name, knowledge, budget=budget)
    c.ask("Bonjour", STOP, STOP, answer_json("Bonjour !"))
    c.ask(
        "Compare REQ-11, REQ-12 et TH-1",
        c.call("many"),
        c.call("search"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) devance [SSO SAML](REQ-12)."),
    )
    c.ask("Et la suite ?", c.call("rank"), STOP, answer_json("[Export Gantt PDF](REQ-11) reste en tête."))
    return c.turns


def skill_thread(name: ToolSetName, knowledge: Knowledge) -> list[dict[str, Any]]:
    """René v2.3 (ADR-091): a command starts « Organiser les demandes », its tools alone are bound, one
    proposal is written; a second one in the same message is refused; the next turn leaves nothing behind."""
    c = Conversation(name, knowledge)
    c.ask(
        "/organiser REQ-12 et REQ-11 disent la même chose",
        tool_call("propose_merge", "call-merge", absorbed="REQ-12", into="REQ-11"),
        tool_call("propose_delete", "call-delete", request="REQ-12"),
        STOP,
        answer_json("Je propose de fusionner [SSO SAML](REQ-12) dans [Export Gantt PDF](REQ-11)."),
    )
    c.ask("Point suivant ?", STOP, STOP, answer_json("Rien d'autre d'évident."))
    return c.turns


def failure_thread(name: ToolSetName, knowledge: Knowledge) -> list[dict[str, Any]]:
    c = Conversation(name, knowledge, crash=True)
    c.ask("Quels thèmes montent ?", c.call("themes"))
    c.ask("Et maintenant ?", STOP, STOP, answer_json("Je reprends."))
    c.ask("Encore ?", httpx.ConnectError("refused"))
    return c.turns


def snapshot() -> dict[str, Any]:
    knowledge = Knowledge()
    normal = Normaliser()
    body = {
        "sets": {name: toolset_contract(TOOLSETS[name]) for name in SETS},
        "prompts": {name: prompts_contract(TOOLSETS[name]) for name in SETS},
        "constants": constants(),
        "refusals": refusals(),
        "skills": skills_contract(),
        "tool_results": tool_results(knowledge),
        "skill_results": skill_results(knowledge),
        "conversations": {
            name: {
                "main": main_thread(name, knowledge),
                "budget": budget_thread(name, knowledge),
                "failure": failure_thread(name, knowledge),
                **({"skill": skill_thread(name, knowledge)} if name in SKILL_SETS else {}),
            }
            for name in SETS
        },
    }
    shaped = normal(json.loads(json.dumps(body, ensure_ascii=False, default=repr)))
    return {"texts": normal.texts, **shaped}


def render(contract: Mapping[str, Any]) -> str:
    return json.dumps(contract, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


@cache
def rendered() -> str:
    """The snapshot, rendered once per test run (each render runs every scripted conversation)."""
    return render(snapshot())


def test_the_model_sees_exactly_the_frozen_contract() -> None:
    text = rendered()
    if WRITE:
        FIXTURE.parent.mkdir(exist_ok=True)
        FIXTURE.write_text(text, encoding="utf-8")
    frozen = FIXTURE.read_text(encoding="utf-8")
    assert text == frozen, "what the model sees changed: diff the fixture to see where (module docstring)"


def test_the_contract_covers_every_tool_of_the_set() -> None:
    knowledge = Knowledge()
    covered = {name: {row["tool"] for row in rows} for name, rows in tool_results(knowledge).items()}
    for name in SETS:
        assert covered[name] == set(TOOLSETS[name].bound(True)), name
    assert {row["tool"] for row in skill_results(knowledge)} == set(SKILL_TOOLS)  # the skill-only ones


def test_the_contract_is_deterministic() -> None:
    assert render(snapshot()) == rendered()


def test_a_stored_thread_names_no_module_of_the_code() -> None:
    """A checkpoint holds LangChain messages, plain values and the graph's node names, never an `app.` path:
    moving René's code leaves stored threads readable."""
    c = Conversation("v2", Knowledge())
    c.ask("Quels thèmes montent ?", c.call("themes"), STOP, answer_json("[Gantt](TH-1) monte."))
    c.ask("Et maintenant ?", STOP, STOP, answer_json("Je reprends."))
    c.ask("Encore ?", httpx.ConnectError("refused"))
    stored: list[bytes] = []
    for namespaces in c.saver.storage.values():
        for checkpoints in namespaces.values():
            for checkpoint, metadata, _parent in checkpoints.values():
                stored += [checkpoint[1], metadata[1]]
    stored += [blob for _, blob in c.saver.blobs.values()]
    stored += [
        write[2][1] for writes in c.saver.writes.values() for write in writes.values()
    ]  # (task, channel, (type, blob), path)
    text = b"".join(stored)
    assert b"langchain_core" in text and b"answer" in text
    assert not re.findall(rb"\bapp\.[a-z_]+", text)
