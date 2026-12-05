"""Where each prompt file is used (TC.8): declared once, read by the console's Prompts page and its call log.

One entry per file of `app/prompts/`, built from the modules' own constants: the prompt by the `Prompt` object
its node module loaded (`analyze_extract.PROMPT`), the graph by its compiled graph (`analyze.GRAPH.name`),
the answer's schema by its Pydantic class. A rename breaks the import, not the page. What constants cannot
hold is checked by `tests/test_prompt_usage.py`: every file is declared and every name has a file, every node
is a node of its compiled graph, a node sends one prompt's instructions, every versioned file has its header,
and every slot of a user part says where its text comes from and how it is delimited (hard rule 11). In the
pipeline graphs (analyze, prioritize) a prompt file is named after the node that sends it (TC.11): the
`read_feedback` node sends `read_feedback.md`.

How a logged model call (`llm_call`, TC.4) is matched to a prompt, one rule for the counts (SQL,
`console_prompts.py`) and for a call's links (`prompts_of_call`); nothing is guessed:
- **instructions** (the system part, then the user template): by the call's run graph and node. LangGraph tags
  every model call with its node (`graphs/calls.py`), the run row carries its graph, and a node sends one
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

from app.core.llm import RETRY_PROMPT_FILE
from app.core.prompts import PROMPTS_DIR, Prompt, load_prompt, placeholders
from app.graphs import (
    analyze,
    analyze_extract,
    analyze_themes,
    assistant,
    prioritize,
    prioritize_assess,
    prioritize_explain,
    prioritize_moscow,
    request_match,
    request_write,
    stories,
    stories_critic,
    stories_draft,
    stories_estimate,
)
from app.seedgen import graph as seedgen
from app.seedgen import writers as seedgen_writers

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


# In pipeline order: the console lists them as declared.
USAGES: tuple[Usage, ...] = (
    _node(
        analyze.GRAPH,
        "read_feedback",
        analyze_extract.PROMPT,
        analyze_extract.InsightBatch,
        "One analysis per feedback block; the list is sized to the blocks of the call (`batch_schema`).",
    ),
    _node(
        analyze.GRAPH,
        "name_themes",
        analyze_themes.PROMPT,
        analyze_themes.ThemeName,
        "A label, a summary and the user problem for one group of feedback formed by code.",
    ),
    _node(
        analyze.GRAPH,
        "match_to_backlog",
        request_match.PROMPT,
        request_match.MatchVerdict,
        "How each shortlisted work item relates to the need; code decides the match.",
    ),
    _node(
        analyze.GRAPH,
        "write_requests",
        request_write.PROMPT,
        request_write.RequestText,
        "The title and description of a new request, feature or bug.",
    ),
    _node(
        prioritize.GRAPH,
        "assess_impact",
        prioritize_assess.PROMPT,
        prioritize_assess.Assessment,
        "An Impact level and an effort size per request; RICE is computed by code.",
    ),
    _node(
        prioritize.GRAPH,
        "propose_moscow",
        prioritize_moscow.PROMPT,
        prioritize_moscow.MoscowProposal,
        "A MoSCoW category proposed per request, from the strategy.",
    ),
    _node(
        prioritize.GRAPH,
        "explain_ranks",
        prioritize_explain.PROMPT,
        prioritize_explain.Rationale,
        "The rationale of a ranked request, from facts computed by code.",
    ),
    _node(
        stories.GRAPH,
        "draft",
        stories_draft.PROMPT,
        stories_draft.StoryDraft,
        "A user story with acceptance criteria, citing the feedback that justifies it.",
    ),
    _node(
        stories.GRAPH,
        "invest_critic",
        stories_critic.PROMPT,
        stories_critic.InvestCritique,
        "An INVEST verdict per criterion (ok / fragile / ko), with a fix.",
    ),
    _node(
        stories.GRAPH,
        "revise",
        stories_draft.REVISE_PROMPT,
        stories_draft.StoryDraft,
        "The story rewritten on the critic's fixes, checked exactly as a draft.",
    ),
    _node(
        stories.GRAPH,
        "estimate",
        stories_estimate.PROMPT,
        stories_estimate.EstimateAnswer,
        "Fibonacci points, by comparison with the canon's reference stories.",
    ),
    _node(
        assistant.GRAPH,
        "agent",
        assistant.SYSTEM,
        None,
        "A native tool call: one of the assistant's tools, its arguments validated by the tool's own model.",
    ),
    _node(
        assistant.GRAPH,
        "agent",
        assistant.NUDGE,
        None,
        "Added once to the agent's view when its first round called no tool; the answer is the agent's.",
        sent_as="message",
    ),
    _node(
        assistant.GRAPH,
        "answer",
        assistant.ANSWER,
        assistant.Answer,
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
    "retours": SlotSource("customer feedback, one block each", True, "retour_client"),
    "besoin": SlotSource("the need: theme, summary, user problem, customer quotes", True, "besoin"),
    "candidat": SlotSource(
        "the request scored: title and description written from feedback", True, "candidat"
    ),
    "faits": SlotSource("facts computed by code, quoting request titles and justifications", True, "faits"),
    "tickets": SlotSource("backlog work items: text anyone with Plane access wrote", True, "ticket"),
    "story": SlotSource("the drafted story: model text written from customer words", True),
    "critique": SlotSource("the INVEST critic's fixes: model text about the story", True),
    "donnees": SlotSource("the tools' results, customer quotes included", True, "donnees_outil"),
    "question": SlotSource("the PO's own message", False),
    "error": SlotSource("the validation error, written by code about the model's answer", False),
    "corrections": SlotSource("the generator's checks on its own previous draft, written by code", False),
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
