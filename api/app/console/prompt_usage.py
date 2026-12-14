"""Where each prompt file is used (TC.8): declared once, read by the console's Prompts page and its call log.

One entry per file of `app/prompts/`, built from the modules' own constants: the prompt by the `Prompt` object
its node module loaded (`reading.read.PROMPT`), the graph by its compiled graph (`pipeline.GRAPH.name`),
the answer's schema by its Pydantic class. A rename breaks the import, not the page. What constants cannot
hold is checked by `tests/console/test_prompt_usage.py`: every file is declared and every name has a file,
every node is a node of its compiled graph, a node sends one prompt's instructions, every versioned file has
its header, and every slot of a user part says where its text comes from and how it is delimited (hard rule
11). In the pipeline graphs (analyze, prioritize) a prompt file is named after the node that sends it (TC.11):
the `read_feedback` node sends `read_feedback.md`.

How a logged model call (`llm_call`, TC.4) is matched to a prompt, one rule for the counts (SQL,
`console/prompts.py`) and for a call's links (`prompts_of_call`); nothing is guessed:
- **instructions** (the system part, then the user template): by the call's run graph and node. LangGraph tags
  every model call with its node (`runtime/calls.py`), the run row carries its graph, and a node sends one
  prompt's instructions (tested), so the pair names the prompt. Not by the stored system text: that is the
  *rendered* text (modules, personas, the page notes filled in), so matching it would mean reverse-matching a
  template, and one edit of a prompt would orphan every call made before it.
- **message** (`assistant_nudge`, `retry_invalid_output`): only text is sent, as an extra human message inside
  another prompt's call. Matched by a human message that starts with the prompt's fixed opening (`marker`: the
  file's text before its first slot, which code sends verbatim).
- The eval baseline runs outside the graphs, so outside the call log: no count (`None`).
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Any, Literal

from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from app.analysis.graphs import pipeline as analysis
from app.analysis.grounding import judge as analysis_judge
from app.analysis.grounding.schema import GroundingAnswer
from app.analysis.guided import explain as guided_explain
from app.analysis.guided import graph as guided
from app.analysis.reading import read as analysis_read
from app.analysis.reading.schema import FeedbackReading
from app.analysis.requests import match as request_match
from app.analysis.requests import write as analysis_write
from app.analysis.requests.model import RequestPlan
from app.analysis.themes import name as analysis_name
from app.analysis.themes.model import ThemeName
from app.assistant import intent as assistant_intent
from app.assistant import views as assistant_views
from app.assistant.answers.answer import Answer as AssistantAnswer
from app.assistant.graph.build import GRAPH as ASSISTANT_GRAPH
from app.bench.sets import generate as questiongen
from app.bench.targets.rene import writer as questiongen_writer
from app.bugs import graph as bug_sheet
from app.bugs.drafting import draft as bug_drafting
from app.bugs.drafting.schema import BugSheetDraft
from app.core.llm import RETRY_PROMPT_FILE
from app.core.prompts import PROMPTS_DIR, Prompt, load_prompt, placeholders
from app.prioritization.graphs import prioritize
from app.prioritization.judging import assess as prioritize_assess
from app.prioritization.judging import explain as prioritize_explain
from app.prioritization.judging import propose as prioritize_moscow
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer, RationaleAnswer
from app.seedgen import graph as seedgen
from app.seedgen import writers as seedgen_writers
from app.stories.drafting import draft as stories_drafting
from app.stories.drafting.schema import StoryDraft
from app.stories.estimation import estimate as story_estimate
from app.stories.graphs import story
from app.stories.review import critic as story_critic

Scope = Literal["graph", "shared", "eval"]
SentAs = Literal["instructions", "message"]

BASELINE = "baseline_agent"  # loaded by `evals/baseline/run.py`, outside `app`: the test checks the name


@dataclass(frozen=True)
class Usage:
    """Where one prompt file is used and what the model's answer fills."""

    prompt: str  # the file's name, without `.md`
    scope: Scope
    graph: str | None  # the compiled graph's name; None when shared or eval
    nodes: tuple[str, ...]  # nodes of `graph`; empty when shared (any structured call) or eval
    sent_as: SentAs
    schema: type[BaseModel] | None  # what the answer is validated against; None: see `note`
    note: str  # one line for the reader: what the model answers, or where the prompt runs
    versioned: bool = True  # False: the one file sent as is, with no header (the retry)


def _node(
    graph: CompiledStateGraph[Any, Any, Any, Any],
    node: str,
    prompt: Prompt,
    schema: type[BaseModel] | None,
    note: str,
    sent_as: SentAs = "instructions",
) -> Usage:
    if graph.name is None:
        raise ValueError("a graph the console lists is compiled with its name")
    return Usage(prompt.name, "graph", graph.name, (node,), sent_as, schema, note)


# In pipeline order (analysis, prioritization, stories and bugs, the assistant), then the dev tools, the
# shared retry and the eval: the console lists them as declared.
USAGES: tuple[Usage, ...] = (
    _node(
        analysis.GRAPH,
        "read_feedback",
        analysis_read.PROMPT,
        FeedbackReading,
        "One feedback's needs (each with its verbatim quotes and module), or its nature when it has none.",
    ),
    _node(
        analysis.GRAPH,
        "judge_needs",
        analysis_judge.PROMPT,
        GroundingAnswer,
        "Each need of one feedback judged against the wiki sections code retrieved for it: a resolution, the "
        "sections cited, one sentence of reason; code decides the kind.",
    ),
    _node(
        analysis.GRAPH,
        "write_requests",
        analysis_write.PROMPT,
        RequestPlan,
        "1 to 4 requests for one group of needs, each with the buckets it covers; code checks the partition.",
    ),
    _node(
        analysis.GRAPH,
        "match_to_backlog",
        request_match.PROMPT,
        request_match.MatchVerdict,
        "How each shortlisted work item relates to the request; code decides the match.",
    ),
    _node(
        analysis.GRAPH,
        "name_themes",
        analysis_name.PROMPT,
        ThemeName,
        "A label, a summary and 1 to 4 user problems for one group of requests formed by code; code "
        "refuses a label that reads like another theme's.",
    ),
    # Prioritize v2's prompts (TV.1 V2), the only prioritization since the W3 cutover.
    # The guided analysis (ADR-127): René's why under each route of the guided analysis's step 2.
    _node(
        guided.GRAPH,
        "explain_routes",
        guided_explain.PROMPT,
        guided_explain.RouteReasons,
        "One sentence per need of a routes card, by its number: why the route code chose; code checks every "
        "need once and no invented figure, and never lets it change a route.",
    ),
    _node(
        prioritize.GRAPH,
        "assess_impact",
        prioritize_assess.PROMPT,
        ImpactAnswer,
        "An Impact level, the OKR it serves and an effort size per request, from its needs; RICE is computed "
        "by code.",
    ),
    _node(
        prioritize.GRAPH,
        "propose_moscow",
        prioritize_moscow.PROMPT,
        MoscowAnswer,
        "A MoSCoW ceiling proposed per request, from the strategy and code's facts; code caps weak signals.",
    ),
    _node(
        prioritize.GRAPH,
        "explain_ranks",
        prioritize_explain.PROMPT,
        RationaleAnswer,
        "Two or three sentences on a planned request's need and trade-off, citing needs; code writes the "
        "facts.",
    ),
    _node(
        story.GRAPH,
        "draft",
        stories_drafting.PROMPT,
        StoryDraft,
        "A user story with acceptance criteria from a request's needs, citing the needs that justify it and "
        "naming the theme problem it solves by its number; code checks both and refuses a customer's name.",
    ),
    _node(
        story.GRAPH,
        "invest_critic",
        story_critic.PROMPT,
        story_critic.InvestCritique,
        "An INVEST verdict per criterion (ok / fragile / ko), with a fix, read against the cited needs and "
        "the request's other stories.",
    ),
    _node(
        story.GRAPH,
        "revise",
        stories_drafting.REVISE_PROMPT,
        StoryDraft,
        "The story rewritten on the critic's fixes, under the draft's need and problem numbers, checked "
        "exactly as a draft.",
    ),
    _node(
        story.GRAPH,
        "estimate",
        story_estimate.PROMPT,
        story_estimate.EstimateAnswer,
        "Fibonacci points, by comparison with the canon's reference stories.",
    ),
    # The bug's sheet (ADR-123).
    _node(
        bug_sheet.GRAPH,
        "draft",
        bug_drafting.PROMPT,
        BugSheetDraft,
        "A bug's sheet from its needs: title, impact, steps each with a reporter's exact words, expected, "
        "actual, module; code checks the quotes verbatim and writes severity, accounts and evidence.",
    ),
    _node(
        ASSISTANT_GRAPH,
        "read_intent",
        assistant_intent.PROMPT,
        assistant_intent.IntentAnswer,
        "The PO's intent (what-if, René's docs, a change, a question, an acknowledgment of a card they just "
        "decided), its confidence and a what-if's simulation arguments, when code's own rules do not read it "
        "(TC.36); code takes the path.",
    ),
    _node(
        ASSISTANT_GRAPH,
        "agent",
        assistant_views.SYSTEM,
        None,
        "A native tool call: one of the assistant's tools, its arguments validated by the tool's own model.",
    ),
    _node(
        ASSISTANT_GRAPH,
        "agent",
        assistant_views.NUDGE,
        None,
        "Added once to the agent's view when its first round called no tool, naming the bound read tools "
        "(ADR-075); the answer is the agent's.",
        sent_as="message",
    ),
    _node(
        ASSISTANT_GRAPH,
        "answer",
        assistant_views.ANSWER,
        AssistantAnswer,
        "The answer the PO reads, streamed, with the ids it cites; checked by code.",
    ),
    # The feedback generator (TC.7): a dev tool outside René, on fictional canon only (ADR-050).
    _node(
        seedgen.GRAPH,
        "invent_companies",
        seedgen_writers.COMPANIES_PROMPT,
        seedgen_writers.CompanyAnswer,
        "New fictional customer companies: names, fields, cities, .test domains, people; code checks them.",
    ),
    _node(
        seedgen.GRAPH,
        "draft",
        seedgen_writers.DRAFT_PROMPT,
        seedgen_writers.DraftAnswer,
        "One fictional feedback item for a slot fixed by code: text, subject, the need, the backlog item.",
    ),
    # René's question sets: questions to evaluate the chat, objects and expected facts picked by code.
    _node(
        questiongen.GRAPH,
        "write_questions",
        questiongen_writer.PROMPT,
        questiongen_writer.QuestionDraft,
        "One question a PO would ask René about an object code picked, its markers kept; code checks it.",
    ),
    _node(
        questiongen.GRAPH,
        "name_set",
        questiongen_writer.TITLE_PROMPT,
        questiongen_writer.SetTitle,
        "The set's short title, from its questions as written and the PO's instruction; code checks it.",
    ),
    Usage(
        RETRY_PROMPT_FILE.stem,
        "shared",
        None,
        (),
        "message",
        None,
        "The one retry of any structured call (`core/llm.py`), with the error; the schema is the call's own.",
        versioned=False,
    ),
    Usage(
        BASELINE,
        "eval",
        None,
        (),
        "instructions",
        None,
        "The free agent of `make eval-baseline` (ADR-002): its output format is described, not enforced.",
    ),
)

BY_NAME: Mapping[str, Usage] = {u.prompt: u for u in USAGES}


# ── the files, as the console shows them ─────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PromptText:
    version: str | None  # None: the unversioned retry
    history: tuple[str, ...]
    system: str | None  # None: the file has no instructions part (the retry is one message)
    user: str  # the user template as sent, slots unfilled


@cache
def text_of(usage: Usage) -> PromptText:
    if not usage.versioned:
        return PromptText(
            None, (), None, (PROMPTS_DIR / f"{usage.prompt}.md").read_text(encoding="utf-8").strip()
        )
    prompt = load_prompt(usage.prompt)
    return PromptText(prompt.version, prompt.history, prompt.system, prompt.user)


def marker(usage: Usage) -> str | None:
    """For a prompt sent as a message: what a logged human message starts with when it carried it."""
    return text_of(usage).user.split("{", 1)[0] if usage.sent_as == "message" else None


# ── calls → prompts ──────────────────────────────────────────────────────────────────────────────────────


def instructions_at(graph: str, node: str) -> Usage | None:
    """The prompt whose instructions this node of this graph sends, if the node calls the model."""
    return next(
        (u for u in USAGES if u.sent_as == "instructions" and u.graph == graph and node in u.nodes), None
    )


def node_pairs(usage: Usage) -> list[tuple[str, str]]:
    """The (graph, node) pairs whose calls send this prompt's instructions."""
    if usage.sent_as != "instructions" or usage.graph is None:
        return []
    return [(usage.graph, node) for node in usage.nodes]


def carries(messages: Sequence[Mapping[str, str]], opening: str) -> bool:
    return any(m.get("role") == "human" and m.get("content", "").startswith(opening) for m in messages)


def prompts_of_call(graph: str | None, node: str, messages: Sequence[Mapping[str, str]]) -> list[str]:
    """The prompts one logged call used: its node's instructions, then the prompts it carried as messages."""
    found = [u.prompt for u in [instructions_at(graph, node) if graph else None] if u is not None]
    for usage in USAGES:
        if (opening := marker(usage)) and carries(messages, opening):
            found.append(usage.prompt)
    return found


# ── slots: customer text is data (hard rule 11) ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SlotSource:
    """Where a user-part slot's text comes from. `customer`: customer text, or text written from it (a model's
    story, a Plane work item), always delimited and defused. `tag`: the block code wraps it in, for the slots
    the file does not wrap itself."""

    text: str
    customer: bool
    tag: str | None = None


USER_SLOTS: Mapping[str, SlotSource] = {
    "retours": SlotSource(
        "customer feedback, one block each (for a story: one need read in a feedback, René's statement and "
        "the customer's quotes)",
        True,
        "retour_client",
    ),
    "besoin": SlotSource(
        "the need: a request's title and description, or René's statements, customer quotes",
        True,
        "besoin",
    ),
    "groupe": SlotSource(
        "a group of needs to write requests from: René's statements in buckets, customer quotes",
        True,
        "groupe",
    ),
    "carte": SlotSource(
        "a routes card of the guided analysis: each need's statement and a customer quote, the request it "
        "joins or René wrote (titles, descriptions, statements written from customer words), code's counts",
        True,
        "carte",
    ),
    "demande": SlotSource(
        "the request a story is drafted from: its title and description, model text written from customer "
        "words",
        True,
        "demande",
    ),
    "besoins": SlotSource(
        "one feedback's or one request's needs: René's statements written from customer text, the "
        "customer's quotes",
        True,
        "besoin",
    ),
    "problemes": SlotSource(
        "a theme's user problems, numbered: model text written from customer words", True, "problemes"
    ),
    "demandes": SlotSource(
        "the requests of one group: titles and descriptions written from customer words, customer quotes",
        True,
        "demande",
    ),
    "documentation": SlotSource(
        "the Cadenza wiki's sections code retrieved for the needs, or what grounding found of each need (its "
        "verdict and the cited sections' titles): published product documentation, written by code",
        False,
        "documentation",
    ),
    "candidat": SlotSource(
        "the request scored: title and description written from feedback", True, "candidat"
    ),
    "faits": SlotSource(
        "facts computed by code (a question set's title: also its questions as written), quoting request "
        "titles and justifications",
        True,
        "faits",
    ),
    "tickets": SlotSource("backlog work items: text anyone with Plane access wrote", True, "ticket"),
    "story": SlotSource("the drafted story: model text written from customer words", True),
    "critique": SlotSource("the INVEST critic's fixes: model text about the story", True),
    "besoins_cites": SlotSource(
        "the needs a story cites: René's statements, written from customer text, one per line", True
    ),
    "probleme": SlotSource("the theme problem a story solves: model text written from customer words", True),
    "autres_stories": SlotSource("the titles of the request's other stories: model text", True),
    "donnees": SlotSource("the tools' results, customer quotes included", True, "donnees_outil"),
    "question": SlotSource("the PO's own message", False),
    # René's intent read (TC.36): only her words and code's lines, never a tool's data (rule 11)
    "precedent": SlotSource("the PO's own message before this one in the thread, or « (aucun) »", False),
    "designes": SlotSource(
        "the objects code resolved from the PO's words and the conversation's subject: typed keys only",
        False,
    ),
    # René logic 1: the cards the PO decided since their last message, so « ok » after one reads as noted
    "decidees": SlotSource(
        "the change cards of this conversation the PO decided since their last message, written by code: "
        "proposal id, target key and outcome only, no title, or « (aucune) »",
        False,
    ),
    # René's volatile blocks, at the end of the PO's message (ADR-061: the prompt cache)
    "contexte": SlotSource(
        "the PO's page, their selection checked against the database, the stories' status: written by code",
        False,
        "contexte_ecran",
    ),
    "focus": SlotSource(
        "what the PO and René are talking about, kept by code: keys, and labels and facts read from the "
        "tools' data (request titles and theme labels are model text written from customer words), defused",
        True,
        "focus",
    ),
    "activite": SlotSource(
        "what happened since the PO's last message (ADR-064): lines code wrote from the activity feed, with "
        "counts, keys and code identifiers only, never customer text",
        False,
        "activite",
    ),
    "error": SlotSource("the validation error, written by code about the model's answer", False),
    "corrections": SlotSource("the generator's checks on its own previous draft, written by code", False),
    "consigne": SlotSource("the PO's own instruction to a generator, bounded by code, or « aucune »", False),
    "lecteurs": SlotSource(
        "the bound tool set's read tools, one line each with what it answers, written by code (ADR-075)",
        False,
    ),
}


@dataclass(frozen=True)
class Slot:
    name: str
    part: Literal["system", "user"]
    source: SlotSource | None  # user part only: system slots are trusted context filled by code
    delimiter: str | None  # user part: the tag it sits in, or `message` when it is the whole message


def _delimiter(template: str, slot: str) -> str | None:
    """The tag the file wraps the slot in, else the block code renders it in, else `message` when the slot is
    the whole user message (the PO's chat message), else None (a test refuses it)."""
    wrapped = re.search(r"<(\w+)[^>]*>\s*\{" + re.escape(slot) + r"\}\s*</\1>", template)
    if wrapped:
        return wrapped.group(1)
    source = USER_SLOTS.get(slot)
    if source is not None and source.tag is not None:
        return source.tag
    return "message" if template.strip() == f"{{{slot}}}" else None


def slots_of(usage: Usage) -> list[Slot]:
    text = text_of(usage)
    trusted = [Slot(name, "system", None, None) for name in placeholders(text.system or "")]
    data = [
        Slot(name, "user", USER_SLOTS.get(name), _delimiter(text.user, name))
        for name in placeholders(text.user)
    ]
    return trusted + data
