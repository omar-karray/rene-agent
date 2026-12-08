"""The `assistant` graph (T8.1, ARCHITECTURE §4.5, ADR-045): the PO's chat, a small custom tool loop.

  START ─ prepare ─┬─ clarify ─ END          (a bare number naming several objects: code asks, ADR-060)
                   └─ agent ─┬─ tools ─ agent      (one tool per round, at most MAX_ROUNDS rounds)
                             ├─ agent              (an invalid call: one retry, with the error as its answer)
                             └─ answer ─ END       (no tool call, or the cap reached)

Why custom rather than LangGraph's prebuilt agent: every model call goes through `LLMRouter` (the concurrency
gate, redaction, hard rule 3), the answer is a separate structured call checked by code (rule 2), and the loop
holds code checks the prebuilt one cannot (arguments, caps, the PO's story intent).

- `prepare` (code): repairs a tool call left unanswered by a stopped or crashed turn, adds the PO's message,
  checks the screen's selection against the database, and writes trusted notes: the page, the selection, and
  where each story of the thread stands (« story US-7 : envoyée dans Plane »). Per-turn counters start at
  zero. Then the prefetch (TU.4 lane A1, ADR-054): the objects the PO's message names (« REQ-34 », « demande
  34 », « CAD-17 », « BL-11 »: `assistant_refs.resolve` with the keys code read from the data, at most
  `MAX_PREFETCH`, and the selection when the message points at it: « ce rang ») are fetched by code with
  `get_object`, each as a call and its result (ids `pre-…`, events marked `auto`), the pair the model's own
  call makes, so the answer, its check and the chips read them alike. A prefetch takes no tool round and no
  model call; a fetch that fails is the model's note (« REQ-999 n'existe pas »), never a failed turn; its
  customer words count as read (the `draft_story` guard). A bare number (« #382 », « le 382 ») is settled
  by code first (ADR-060, `settle`): the one object of that number, or the one already in the conversation
  or on screen; when it still names several objects, `clarify` asks which, by key, with no model call.
  Last, what happened since the PO's last message (René v2 P4, ADR-064, `assistant_activity.catch_up`): at
  most five lines written by code from the activity feed, the `<activite>` block, and the conversation's
  mark moves on; the keys they name are citable.
- `clarify` (code): the question « FB-382 ou REQ-382 ? » as the turn's answer (`clarify: true`).
- `agent` (model, `LLMRouter.tool_turn`, native tool calling): one call per round. All the tools are bound,
  never `tool_choice` (LM Studio ignores it, chat probe 2026-12-04). A tool call is validated with the tool's
  Pydantic model; an unknown tool or invalid arguments get one retry per turn through an error tool message.
  Only the first call of a message is kept. An answer with no tool call ends the loop: its text is discarded,
  never shown (rule 2). With nothing found yet (no tool, no prefetch), it is reminded once first.
- `tools` (code): runs the call, wraps its result in `<donnees_outil>` (rule 11), merges the ids it showed
  into `seen` (keyed by type: feedback 12 is not request 12), logs a chip. A `ToolError` becomes the tool's
  answer.
- `answer` (model, `LLMRouter.stream_structured`): `Answer {reponse, refs}`, json_schema, streamed: tokens are
  the growing `reponse`, monotonic prefixes only. `check_answer` (code) refuses a ref or a link target not in
  `seen`, and a figure absent from what the model read (rule 1); one retry with the reason (a `reset` event),
  then a code-written answer that lists what the tools returned. When the last attempt's only faults are
  section links whose words do not name their section, code renames those links instead (`AnswerCheck`,
  lane E4, ADR-079: « mot ([Titre de la section](wiki:<n>)) »), recorded as `reworded` in the run's stats.

Two transcripts, both kept whole in the checkpoint (never trimmed): `messages`, what the model was told, and
`entries`, what the PO saw (messages, chips, answers, a failed turn's error). The model's view is computed
per call: the last `HISTORY_EXCHANGES` exchanges as question and answer, earlier tool results summarised to a
line of ids, the current turn's tool calls and results in full.

Events (`AssistantContext.emit`, sequenced by the API's hub): `user`, `status{phase, tool?, step?}`,
`tool_call`, `tool_result`, `token`, `reset`, `answer`, then `usage` (the turn's last event). Names and ids
only, except the answer's own text. A turn that fails once its run started (a provider out of service, a bug)
ends with `error{turn, detail, summary, retryable}` instead, and stays in the thread (TC.24, ADR-081,
`record_failure`): its question (written here when the failure came before `prepare`'s step was saved), then
an `error` entry with the short line code wrote (`assistant_failure.describe_failure`), so a reload shows the
failure where the live stream showed it, with its « Réessayer ».

Token usage (`turn_usage`, code): every model call of the turn (each tool turn, each answer attempt) keeps
the tokens its provider reported, in `spent`; after the model's answer, `usage{input_tokens, output_tokens,
calls, context_tokens, context_window}` sums them, and the answer's entry keeps it for the thread's reload.
Tokens are null when any call reported none (a partial sum would understate); `context_tokens` is the
largest prompt one call sent (how full the context got); `context_window` is null: no provider tells it
cheaply (LM Studio's OpenAI-compatible `/models` lists ids only). A fallback answer is code's: no `usage`.

Each turn is a `run` row (graph `assistant`) with its steps and its model calls (TC.3, TC.4); the thread is
checkpointed under `chat-<uuid>`.
"""

import asyncio
import json
import logging
import operator
import re
import time
from collections.abc import Awaitable, Callable, Collection, Iterator, Mapping, Sequence
from contextlib import aclosing
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, Protocol, TypedDict, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.changes.service import Decision, ProposalView
from app.core.llm import (
    Final,
    LLMOutputError,
    LLMRouter,
    ModelProvider,
    Partial,
    Retry,
    Structured,
    Tokens,
    total_tokens,
)
from app.core.prompts import Prompt, load_prompt
from app.core.toolsets import ToolSetName
from app.domain.changes import typed_decision
from app.domain.keys import KEY_TYPES, Key, find_keys, linked_names
from app.graphs.assistant_activity import Awareness, catch_up
from app.graphs.assistant_base import (
    AssistantData,
    StoryCard,
    ToolEnv,
    ToolError,
    ToolResult,
    capped,
    defuse,
    figures,
    labels_of,
    merge_refs,
)
from app.graphs.assistant_budget import (
    ContextBudget,
    Level,
    abridge,
    estimate_tokens,
    fit_levels,
    fit_newest,
    measure,
)
from app.graphs.assistant_changes import asks_to_rename
from app.graphs.assistant_failure import TurnFailure, describe_failure
from app.graphs.assistant_focus import (
    EMPTY,
    MAX_WORKING_SET,
    Card,
    Focus,
    FollowUp,
    after_tool,
    card_of,
    focus_of,
    follow_up,
    listed,
    ref_json,
    ref_of,
    render_focus,
    start_turn,
    with_cards,
)
from app.graphs.assistant_objects import FETCHABLE, fetch_object
from app.graphs.assistant_refs import (
    KEYED,
    KINDS,
    LINK,
    MAX_PREFETCH,
    RECORD_TYPES,
    REF_TYPES,
    SECTION_TYPES,
    Named,
    ObjectRef,
    ObjectType,
    RecordType,
    RefError,
    Refs,
    RefType,
    ask_which,
    links,
    name_words,
    parse_ref,
    pick,
    resolve,
)
from app.graphs.assistant_tools import Tool, asks_for_story, render_result, summary_line
from app.graphs.assistant_toolsets import CLASSIC, ToolSet
from app.graphs.calls import CallLog, CallSink
from app.graphs.prioritize_llm import invented_numbers, numbers_in
from app.graphs.recorder import StepRecorder

log = logging.getLogger(__name__)

SYSTEM = load_prompt("assistant_system")
ANSWER = load_prompt("assistant_answer")
# The no-tool reminder: one file for both sets, the bound set's readers written in by code (`ToolSet.readers`,
# lane E3a, ADR-075).
NUDGE = load_prompt("assistant_nudge")
NUDGES: dict[ToolSetName, Prompt] = {"v1": NUDGE, "v2": NUDGE}

MAX_ROUNDS = 4  # tool rounds per message; then the answer is written with what was found
MAX_INVALID = 1  # invalid tool calls retried per message
MAX_TOOL_TURNS = MAX_ROUNDS + MAX_INVALID + 1  # model calls in tool turns per message, whatever happens
HISTORY_EXCHANGES = 6  # earlier exchanges the model sees, as question and answer
ANSWER_CHARS = 1500
MAX_REFS = 8
MAX_QUESTION_CHARS = 2000
NO_TOOL = "(aucun outil appelé pour cette question)"
FALLBACK = "Je n'ai pas pu formuler une réponse vérifiée."

Page = Literal["accueil", "insights", "priorisation", "stories", "flux", "reglages", "etat"]
PAGE_LABEL: dict[str, str] = {
    "accueil": "Accueil",
    "insights": "Insights (thèmes et retours)",
    "priorisation": "Priorisation (classement RICE, MoSCoW)",
    "stories": "User stories",
    "flux": "Flux",
    "reglages": "Réglages",
    "etat": "État du système",
}
TYPE_LABEL: dict[str, str] = {t: KINDS[t].label for t in REF_TYPES}  # « retour », « demande »…
WRITABLE_TYPES: tuple[RecordType, ...] = (
    "request",
    "theme",
)  # what a write may name: a story's request, a rename's target
MAX_PROPOSAL_NOTES = 5  # the thread's latest proposals, told to the model each turn
DECIDE_TOOL = "decide_proposal"  # the chip of a typed « oui » / « non » code applied (no model tool)
PROPOSAL_STATUS: dict[str, str] = {
    "waiting": "en attente de la décision de la PO",
    "applied": "appliquée",
    "rejected": "ignorée par la PO",
    "stale": "périmée (l'objet a changé depuis) : rien n'a été appliqué",
}
STORY_STATUS: dict[str, str] = {
    "draft": "brouillon",
    "approved": "validée",
    "pushed": "validée et envoyée dans Plane",
    "rejected": "rejetée par la PO",
}
# An answer names an object by its key, `[SSO SAML](REQ-12)` or « REQ-12 » (`LINK`, `find_keys`), each one
# checked against `seen`.
ARTICLE: dict[str, str] = {t: KINDS[t].article for t in REF_TYPES}
PREFETCH_PREFIX = (
    "pre-"  # the call ids of what code fetched before the model (the eval: « resolved by code »)
)
# What René read for an earlier question, summarised by code to its ids, after that question (never in the
# answer: Gemma wrote such lines in its own text as if it had called tools; lane E3a, ADR-075).
TOOLS_USED = "\n\n[lu par René pour cette question, noté par le code]\n"
# Objects code reads for a word of the question that are context, not the answer: a module named in passing
# (« l'API ») does not say what the wiki or the offers say of it, so its prefetch keeps the no-tool reminder.
CONTEXT_TYPES = frozenset({"module"})
# What a result of this turn the budget did not send whole says of itself (ADR-072): true, whatever the call.
ABRIDGED_NOTE = (
    "résultat abrégé : chiffres gardés, citations et descriptions retirées pour tenir le budget de contexte"
)
KEYS_NOTE = (
    "résultat réduit à ses clés pour tenir le budget de contexte : ses chiffres ne sont pas dans ces données"
)
ABRIDGED = "abrege"  # the note's field in an abridged result
LIST_MARKER = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)


# ── The answer, its check, the page context ─────────────────────────────────────────────────────────


class Ref(BaseModel):
    """A cited object as the chat's events carry it (the web's contract, unchanged by the keys)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: RefType
    id: int


class Answer(BaseModel):
    """What the PO reads. `reponse` comes first in the schema, so it streams first. `refs` are keys
    (« REQ-34 », « FB-212 », « wiki:123 »), the grammar the model read in every tool row (ADR-060)."""

    model_config = ConfigDict(extra="forbid")

    reponse: str = Field(min_length=1, max_length=ANSWER_CHARS)
    refs: list[str] = Field(max_length=MAX_REFS)

    def cited(self) -> list[Ref]:
        """Its refs for the chat's events; only called on a checked answer, whose refs parse."""
        return [_wire(parse_ref(r, REF_TYPES)) for r in self.refs]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: RecordType
    id: int


class PageContext(BaseModel):
    """Where the PO is: rendered by code as data in `<contexte_ecran>`, never as an instruction."""

    model_config = ConfigDict(extra="forbid")

    page: Page
    selection: Selection | None = None


def _wire(ref: ObjectRef) -> Ref:
    assert isinstance(ref.id, int)  # every citable type has an int id
    return Ref(type=cast(RefType, ref.type), id=ref.id)


def _keys_in_text(text: str) -> list[tuple[int, int, ObjectRef]]:
    """The keys an answer writes outside its links (« REQ-34 est en tête »): a key carries its type, so it
    cites like a link (and its number is no figure)."""
    return [(s, e, ObjectRef(k.type, k.id)) for s, e, k in find_keys(text) if k.type in KEYED]


def prose(text: str) -> str:
    """The answer's text with its links and keys taken out: where its figures are."""
    out = LINK.sub(" ", text)
    for start, end, _ in reversed(_keys_in_text(out)):
        out = f"{out[:start]} {out[end:]}"
    return LIST_MARKER.sub("", out)


def _invented(text: str, allowed: set[Decimal]) -> list[str]:
    """The figures no data gave: in the text (links, keys and list markers aside), then in each link's label,
    where only the link's own number is exempt (« [FB-101](FB-101) »), never another figure (« [RICE 99,5]
    (REQ-12) »)."""
    found = invented_numbers(prose(text), allowed)
    for label, ref in links(text):
        assert isinstance(ref.id, int)
        found += [n for n in invented_numbers(label, allowed | {Decimal(ref.id)}) if n not in found]
    return found


MODULE_ONLY: tuple[ObjectType, ...] = ("module",)


def _is_module(raw: str) -> bool:
    """`module:gantt` in an answer's refs: the system prompt names modules this way, so models cite them
    (bench, 2026-12-07: 8 of 23 fallbacks were a refused `module:…` ref)."""
    try:
        parse_ref(raw, MODULE_ONLY)
    except RefError:
        return False
    return True


# Words of a link's label that name nothing in particular: a label made of them alone names no section.
_PLAIN_WORDS = frozenset(
    {
        *("avec", "dans", "pour", "sans", "sont", "cette", "comme", "plus", "entre", "leur", "leurs"),
        *("tout", "tous", "toute", "toutes", "selon", "depuis", "apres", "avant", "ainsi", "aussi"),
        *("elle", "elles", "nous", "vous", "votre", "notre", "quand", "quoi", "comment", "voir", "ici"),
        *("section", "sections", "page", "pages", "wiki", "documentation", "docs", "lien", "source"),
        *("sources", "regle", "regles", "methode", "rene"),
    }
)
STEM = 5  # letters two words share to be one (« formule » and « formules », « règle » and « règles »)


def _stems(text: str) -> set[str]:
    """The words of a label that name something: folded, alphabetic, four letters at least, cut to `STEM`."""
    return {w[:STEM] for w in name_words(text) if len(w) >= 4 and w.isalpha() and w not in _PLAIN_WORDS}


def _key_errors(label: str, ref: ObjectRef) -> list[str]:
    """A link must lead where its words say (ADR-072): a key written in its label is its target's
    (« [RUN-744](REQ-264) » hung a run on a request)."""
    return [
        f"le lien [{label}]({ref}) écrit {key} mais mène à {ref} : un lien mène à l'objet que son texte "
        f"nomme, écris [{key}]({key})"
        for key in dict.fromkeys(r for _, _, r in _keys_in_text(label))
        if key != ref
    ]


def _wording_error(label: str, ref: ObjectRef, sections: Mapping[ObjectRef, Sequence[str]]) -> str | None:
    """A section's link names that section, by a word of its heading or its page (ADR-072: models cited
    « Import Trello : user story » as the source of the triage rule). None when it does, or when its words
    name nothing in particular (« ici », « la section »)."""
    names = sections.get(ref)
    said = _stems(label)
    if ref.type in SECTION_TYPES and names and said and not said & set().union(*map(_stems, names)):
        return (
            f"le lien [{label}]({ref}) ne nomme pas cette section : {ref} est « {names[0]} » ; écris son "
            "titre dans le lien, ou cite la section qui dit ce que tu affirmes"
        )
    return None


class Refused(ValueError):
    """`check_answer`'s refusal. Its message is every reason, joined, as the retry feeds it back (unchanged by
    lane E4). `worded` holds the section links whose only fault is their words (`_wording_error`), so the
    answer node can tell an answer code may mend (`wording_only`) from one it may not."""

    def __init__(self, reasons: Sequence[str], worded: Sequence[tuple[str, ObjectRef]] = ()) -> None:
        super().__init__(" ; ".join(reasons))
        self.reasons = list(reasons)
        self.worded = list(worded)

    @property
    def wording_only(self) -> bool:
        """Every reason is a section link's wording: no wrong key, no unseen ref, no invented figure."""
        return bool(self.worded) and len(self.reasons) == len(self.worded)


def reword_links(
    text: str, worded: Collection[tuple[str, ObjectRef]], sections: Mapping[ObjectRef, Sequence[str]]
) -> str:
    """Each section link whose words do not name its section, `[label](ref)`, written `label ([Heading](ref))`
    (lane E4, ADR-079): the model's words stay as prose, the link beside them is named by the section's own
    heading (`names[0]`, as the tool rendered it), so the PO reads what the link opens. The target is kept as
    the model wrote it: the check already found it among this turn's sections. Brackets in a heading are
    dropped (they would end the link's label)."""

    def mended(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        ref = parse_ref(target, REF_TYPES)
        if (label, ref) not in worded:
            return match.group(0)
        heading = re.sub(r"[\[\]\n]", " ", sections[ref][0]).strip()
        return f"{label} ([{heading}]({target}))"

    return LINK.sub(mended, text)


# A user story written out in an answer (lane E3b, ADR-076): its role line or a criterion's « Étant donné ».
STORY_FORM = re.compile(r"\ben\s+tant\s+qu[e']|\b[ée]tant\s+donn[ée]", re.I)
STORY_SHOWN = (
    "la story rédigée s'affiche en entier sous ta réponse, lue par le code : ne la réécris pas (ni « en tant "
    "que », ni ses critères) ; présente-la en une ou deux phrases, par sa clé et sa demande"
)


def check_answer(
    answer: Answer,
    seen: Mapping[str, Sequence[int]],
    allowed: set[Decimal],
    sections: Mapping[ObjectRef, Sequence[str]] | None = None,
    *,
    story_shown: bool = False,
) -> Answer:
    """Code's check of an answer (French reasons, fed back for the one retry):
    - every ref, link target and key in the text is in the grammar and was shown by a tool, with its type
      (a module in the refs is set aside: it is the subject, not a source); `seen` is what may be cited
      (`citable`: a wiki or docs section only once a tool of this turn rendered it);
    - a link leads where its words say: the key in its label is its target (`_key_errors`), a section's
      label names that section (`_wording_error`; `sections`: its heading and page, from this turn's tool
      data);
    - every figure, once the links, keys and list markers are taken out, is among `allowed`;
    - `story_shown` (a story drafted this turn, its card shown by code): the answer introduces it and never
      writes it out (`STORY_FORM`), so the PO approves the text she read on the card (lane E3b).
    Returns the answer with its refs written as keys, the link targets and keys of the text added
    (deduplicated, model's order first). Raises `Refused`, which says which section links were refused for
    their words only (what `AnswerCheck` may mend on the last attempt)."""
    errors = []
    worded: list[tuple[str, ObjectRef]] = []
    cited: list[ObjectRef] = []
    for raw in answer.refs:
        if _is_module(raw):  # a module is a subject, not a source: set aside, never a chip nor a refusal
            continue
        try:
            cited.append(parse_ref(raw, REF_TYPES))
        except RefError as e:
            errors.append(str(e))
    linked = links(answer.reponse)
    cited += [r for _, r in linked]
    cited += [r for _, _, r in _keys_in_text(LINK.sub(" ", answer.reponse))]
    unseen = list(dict.fromkeys(r for r in cited if r.id not in seen.get(r.type, ())))
    absent = [r for r in unseen if r.type not in SECTION_TYPES]
    if absent:
        errors.append(
            f"références jamais rendues par les outils : {', '.join(map(str, absent))} ; cite seulement les "
            "clés des données"
        )
    if unread := [r for r in unseen if r.type in SECTION_TYPES]:
        errors.append(
            f"sections non rendues par un outil dans ce message : {', '.join(map(str, unread))} ; une "
            "section se cite seulement si une recherche de ce message (search_wiki, search_docs) ou sa "
            "lecture l'a rendue, jamais d'après un message précédent ; sinon, n'en cite aucune"
        )
    for label, ref in linked:
        errors += _key_errors(label, ref)
        if (wrong := _wording_error(label, ref, sections or {})) is not None:
            errors.append(wrong)
            worded.append((label, ref))
    # A number the tools did return, under another type: say which key to write (live, the bug triage's
    # requests 2 and 20 were linked as feedback twice: « cite avec leur type » alone did not fix it).
    for r in absent:
        if right := next((t for t in seen if t != r.type and r.id in seen[t]), None):
            errors.append(
                f"{r} n'est pas dans les données : le n° {r.id} rendu est {ARTICLE[right]} "
                f"{TYPE_LABEL[right]}, écris [..]({ObjectRef(cast(RefType, right), r.id)})"
            )
    invented = _invented(answer.reponse, allowed)
    if invented:
        errors.append(
            f"chiffres absents des données : {', '.join(invented)} ; recopie les chiffres des outils, ne "
            "calcule pas, et écris les références seulement par leur clé"
        )
    if story_shown and STORY_FORM.search(answer.reponse):
        errors.append(STORY_SHOWN)
    if errors:
        raise Refused(errors, worded)
    return answer.model_copy(update={"refs": [str(r) for r in dict.fromkeys(cited)]})


@dataclass
class AnswerCheck:
    """`check_answer` across the answer's two attempts (lane E4, ADR-079), as the answer node's `check`.

    The first attempt is refused with every reason, as before: the model gets the chance to fix its own
    words. On the last attempt (`last`: the node sets it when the stream says the first was refused), an
    answer whose only faults are section links worded unlike their section is mended by code
    (`reword_links`) instead of being replaced by the fallback: its figures, keys and sections were checked
    and are right, only a link's words were not the section's (golden pass of 2026-12-08: « [documentées]
    (wiki:<n>) » on a section headed by the API tokens). The mended answer passes the same check again, or the
    refusal stands. `reworded`: the links code mended, for the turn's run row."""

    seen: Mapping[str, Sequence[int]]
    allowed: set[Decimal]
    sections: Mapping[ObjectRef, Sequence[str]]
    story_shown: bool = False
    last: bool = False
    reworded: list[str] = field(default_factory=list)

    def _check(self, answer: Answer) -> Answer:
        return check_answer(answer, self.seen, self.allowed, self.sections, story_shown=self.story_shown)

    def __call__(self, answer: Answer) -> Answer:
        try:
            return self._check(answer)
        except Refused as refused:
            if not (self.last and refused.wording_only):
                raise
            text = reword_links(answer.reponse, refused.worded, self.sections)
            try:
                checked = self._check(answer.model_copy(update={"reponse": text}))
            except Refused:
                raise refused from None
            self.reworded = list(dict.fromkeys(str(ref) for _, ref in refused.worded))
            return checked


# ── State and context ───────────────────────────────────────────────────────────────────────────────


def merge_seen(
    left: Mapping[str, list[int]] | None, right: Mapping[str, list[int]] | None
) -> dict[str, list[int]]:
    """`seen` grows only: the ids shown by any tool in this thread, by type."""
    out = {k: list(v) for k, v in (left or {}).items()}
    for kind, ids in (right or {}).items():
        known = out.setdefault(kind, [])
        known.extend(i for i in ids if i not in known)
    return out


class AssistantState(TypedDict, total=False):
    question: str  # a turn's input
    context: dict[str, Any] | None  # a turn's input: PageContext as JSON
    turn: int
    messages: Annotated[list[AnyMessage], add_messages]  # what the model was told, whole
    entries: Annotated[list[dict[str, Any]], operator.add]  # what the PO saw: messages, chips, answers
    seen: Annotated[dict[str, list[int]], merge_seen]
    notes: list[str]  # trusted notes of this turn: page, selection, stories
    rounds: int
    tool_turns: int
    invalid: int
    drafted: bool
    writable: dict[str, list[int]]  # what a write may name in this turn, by type (`ToolEnv.writable`)
    customer_read: bool  # a tool of this turn returned customer words: its ids no longer join `writable`
    nudged: bool  # the turn's first tool turn called no tool: reminded once to (`assistant_nudge`)
    prefetched: bool  # code read what the PO named (not context only, `CONTEXT_TYPES`): no no-tool reminder
    spent: list[Tokens | None]  # each model call of this turn, in order: its tokens (None: not reported)
    pending: dict[str, Any] | None  # the validated tool call `tools` runs
    clarify: dict[str, Any] | None  # a bare number names several objects: the question code asks (ADR-060)
    next: Literal["tools", "agent", "answer"]
    # What the PO and René are talking about (`assistant_focus`, ADR-061), kept across turns; read it with
    # `focus_of(state)`.
    focus: dict[str, Any]
    named: list[dict[str, Any]]  # what the PO named or pointed at this turn: their choice wins over a tool's
    focus_block: str  # this turn's `<focus>` text, rendered once by `prepare`, fixed for the prompt cache
    focus_cut: int  # the working set's lines `focus_block` left out (the budget)
    budget_log: list[dict[str, Any]]  # this turn's model calls, tokens per block (`assistant_budget.measure`)
    # What happened since the PO's last message (ADR-064, `assistant_activity`): the newest activity event the
    # conversation has seen, kept across turns; the mark before this turn (`get_activity`'s « last_message »);
    # this turn's `<activite>` text, written once by `prepare`.
    activity_mark: int | None
    activity_from: int | None
    activity_block: str


Event = dict[str, Any]
Emit = Callable[[Event], Awaitable[None]]
Report = dict[str, Any]  # one model call's tokens per block (`assistant_budget.measure`)


async def _ignore(_: Event) -> None:
    return None


class RunLog(Protocol):
    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        """Opens the turn's run row, already tied to its thread: deleting a conversation finds every run of
        it by `stats.thread_id`, a run that never finished (an API killed mid-turn) included."""
        ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class AssistantContext:
    """Everything a turn talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    tools: ToolEnv
    checkpointer: BaseCheckpointSaver[Any]
    runs: RunLog
    demo_now: datetime  # what « nous sommes le … » says (rule 13)
    writes: bool = False  # `ASSISTANT_WRITES` (D7): the write tool is bound, René may propose changes
    # `ASSISTANT_TOOLS` (ADR-068): `v1`, the classic read tools, or `v2`, the six general ones. The product
    # always passes the setting's set (`assistant_routes`, v2 by default since ADR-082); this default is the
    # graph's own, kept v1 for the graph tests' fixture world, written in classic calls.
    toolset: ToolSet = CLASSIC
    calls: CallSink | None = None
    emit: Emit = _ignore
    clock: Callable[[], datetime] = _utc_now  # when a message was written, shown to the PO (real time)
    run_id: int = 0
    # Tokens per call and block (ADR-061); the API sets the window from the settings.
    budget: ContextBudget = field(default_factory=ContextBudget)


Context = Runtime[AssistantContext]


# ── What the model sees ─────────────────────────────────────────────────────────────────────────────


def _exchanges(messages: Sequence[BaseMessage]) -> list[list[BaseMessage]]:
    """The transcript cut at each PO message: one list per exchange, the PO's message first."""
    out: list[list[BaseMessage]] = []
    for m in messages:
        if isinstance(m, HumanMessage) or not out:
            out.append([])
        out[-1].append(m)
    return out


def _answer_of(exchange: Sequence[BaseMessage]) -> str | None:
    for m in reversed(exchange):
        if isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content:
            return m.content
    return None


def _results(exchange: Sequence[BaseMessage]) -> list[ToolMessage]:
    return [m for m in exchange if isinstance(m, ToolMessage)]


def _summary(exchange: Sequence[BaseMessage]) -> str:
    lines = []
    for m in _results(exchange):
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        lines.append(summary_line(m.name or "outil", artifact.get("count", 0), artifact.get("refs", {})))
    return "\n".join(lines)


def _tokens(message: BaseMessage) -> int:
    calls = message.tool_calls if isinstance(message, AIMessage) else []
    return estimate_tokens(str(message.content)) + (estimate_tokens(json.dumps(calls)) if calls else 0)


def _earlier(messages: Sequence[BaseMessage], limit: int) -> tuple[list[BaseMessage], int]:
    """The earlier exchanges in the window, as question and answer, each question followed by a line per tool
    result of its turn (its ids, written by code: never in the answer, which the model would imitate); the
    newest that fit `limit` tokens (the history budget), and how many were left out. A stopped exchange with
    no answer says so."""
    pairs: list[tuple[BaseMessage, BaseMessage]] = []
    for exchange in _exchanges(messages)[:-1][-(HISTORY_EXCHANGES - 1) :]:
        question = exchange[0]
        answer = _answer_of(exchange) or "(réponse interrompue)"
        tools = _summary(exchange)
        asked = f"{question.content}{TOOLS_USED}{tools}" if tools else str(question.content)
        pairs.append((HumanMessage(asked), AIMessage(answer)))
    kept, cut = fit_newest(pairs, lambda pair: _tokens(pair[0]) + _tokens(pair[1]), limit)
    return [m for pair in kept for m in pair], cut


def _current(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    return _exchanges(messages)[-1] if messages else []


def _data_of(result: ToolMessage) -> dict[str, Any]:
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    data = artifact.get("data")
    return data if isinstance(data, dict) else {}


def _shortened(result: ToolMessage, data: dict[str, Any], shown: dict[str, Any]) -> ToolMessage:
    """`result` sent as `shown`; `data`, what its figures are now (the answer's check reads the artifact)."""
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    return ToolMessage(
        render_result(result.name or "outil", shown),
        tool_call_id=result.tool_call_id,
        name=result.name,
        artifact={**artifact, "data": data},
    )


def _abridged(result: ToolMessage) -> ToolMessage:
    """A result of this turn sent with its facts only (`assistant_budget.abridge`): its figures stay an
    answer's to write, its quotes and descriptions are gone, and its note says so (ADR-072)."""
    facts = abridge(_data_of(result))
    return _shortened(result, facts, {ABRIDGED: ABRIDGED_NOTE, **facts})


def _keys_only(result: ToolMessage) -> ToolMessage:
    """A result of this turn reduced to its keys (past the abridged ones): its data gone, so its figures are
    no longer an answer's to write."""
    artifact = result.artifact if isinstance(result.artifact, dict) else {}
    line = summary_line(result.name or "outil", artifact.get("count", 0), artifact.get("refs", {}))
    return _shortened(result, {}, {"resume": line, "note": KEYS_NOTE})


SHORTEN: dict[Level, Callable[[ToolMessage], ToolMessage]] = {
    "whole": lambda m: m,
    "abridged": _abridged,
    "keys": _keys_only,
}


def _levels(results: Sequence[ToolMessage], limit: int) -> list[Level]:
    """The form each of this turn's results is sent in (`assistant_budget.fit_levels`)."""
    sizes = [(_tokens(m), _tokens(_abridged(m)), _tokens(_keys_only(m))) for m in results]
    return fit_levels(sizes, limit)


def _fit_results(turn: Sequence[BaseMessage], limit: int) -> tuple[list[BaseMessage], int]:
    """This turn's messages with its tool results held to `limit` tokens: the newest whole, the older ones
    whole, abridged or reduced to their keys (`_levels`; the call each answers stays: a provider refuses a
    call without its answer). Returns the messages and how many results were not sent whole."""
    results = [m for m in turn if isinstance(m, ToolMessage)]
    level = dict(zip(map(id, results), _levels(results, limit), strict=True))
    fitted = [SHORTEN[level[id(m)]](m) if isinstance(m, ToolMessage) else m for m in turn]
    return fitted, sum(1 for v in level.values() if v != "whole")


def notes_text(notes: Sequence[str]) -> str:
    return "\n".join(f"- {n}" for n in notes) if notes else "- (aucun)"


def _day(at: datetime) -> str:
    return at.date().isoformat()


def _volatile(state: AssistantState) -> tuple[str, str, str]:
    """The blocks that change from turn to turn, sent last (the prompt cache): the screen, the focus, what
    happened since the last message."""
    activity = state.get("activity_block") or EMPTY
    return notes_text(state.get("notes", [])), state.get("focus_block") or EMPTY, activity


def tool_view(
    state: AssistantState,
    demo_now: datetime,
    budget: ContextBudget,
    *,
    writes: bool = False,
    toolset: ToolSet = CLASSIC,
) -> tuple[list[BaseMessage], Report]:
    """The agent's view and its budget report. The stable part first, so the model server reuses its prompt
    cache: the instructions, the earlier exchanges (within the history budget); then this turn: its question
    followed by the screen and the focus, its tool calls and results (within the results budget)."""
    messages = state.get("messages", [])
    system = SYSTEM.render_system(demo_now=_day(demo_now), **toolset.prompt_slots)
    history, history_cut = _earlier(messages, budget.history)
    current = _current(messages)
    question = str(current[0].content) if current else state["question"]
    turn, results_cut = _fit_results(current[1:], budget.results)
    screen, focus, activity = _volatile(state)
    asked = HumanMessage(
        SYSTEM.render_user(question=question, contexte=screen, focus=focus, activite=activity)
    )
    reminded = state.get("nudged") and state.get("rounds", 0) == 0  # until a tool has run this turn
    nudge = [HumanMessage(NUDGES[toolset.name].render_user(lecteurs=toolset.readers()))] if reminded else []
    sizes = {
        "instructions": estimate_tokens(system) + sum(_tokens(m) for m in nudge),
        "tools": toolset.tokens(writes),
        "history": sum(_tokens(m) for m in history),
        "question": estimate_tokens(question),
        "results": sum(_tokens(m) for m in turn),
        "screen": estimate_tokens(screen),
        "focus": estimate_tokens(focus),
        "activity": estimate_tokens(activity),
    }
    cut = {"history": history_cut, "results": results_cut, "focus": state.get("focus_cut", 0)}
    report = measure("agent", sizes, cut=cut, budget=budget)
    return [SystemMessage(system), *history, asked, *turn, *nudge], report


def _turn_data(messages: Sequence[BaseMessage], budget: ContextBudget) -> tuple[list[ToolMessage], int]:
    """This turn's tool results within the results budget (the oldest summarised), and how many were."""
    fitted, cut = _fit_results(_results(_current(messages)), budget.results)
    return [m for m in fitted if isinstance(m, ToolMessage)], cut


def answer_view(
    state: AssistantState, demo_now: datetime, budget: ContextBudget
) -> tuple[list[BaseMessage], Report]:
    """The answer's view and its budget report: the instructions, the earlier exchanges as question and
    answer, then this turn's question with every tool result it got (delimited), the screen and the focus. No
    tool-call messages: this call binds no tool."""
    messages = state.get("messages", [])
    results, results_cut = _turn_data(messages, budget)
    data = "\n\n".join(str(m.content) for m in results) or NO_TOOL
    system = ANSWER.render_system(demo_now=_day(demo_now))
    history, history_cut = _earlier(messages, budget.history)
    screen, focus, activity = _volatile(state)
    user = ANSWER.render_user(
        question=state["question"], donnees=data, contexte=screen, focus=focus, activite=activity
    )
    sizes = {
        "instructions": estimate_tokens(system),
        "history": sum(_tokens(m) for m in history),
        "question": estimate_tokens(state["question"]),
        "results": estimate_tokens(data),
        "screen": estimate_tokens(screen),
        "focus": estimate_tokens(focus),
        "activity": estimate_tokens(activity),
    }
    cut = {"history": history_cut, "results": results_cut, "focus": state.get("focus_cut", 0)}
    report = measure("answer", sizes, cut=cut, budget=budget)
    return [SystemMessage(system), *history, HumanMessage(user)], report


def allowed_figures(state: AssistantState, demo_now: datetime, budget: ContextBudget) -> set[Decimal]:
    """The numbers an answer may write: this turn's tool data the answer reads whole (non-id fields), the
    earlier answers it sees, the question, the screen notes, the focus's labels and facts (never its keys),
    what happened since the last message (its counts, a run's key), the date."""
    messages = state.get("messages", [])
    allowed: set[Decimal] = set()
    for result in _turn_data(messages, budget)[0]:
        artifact = result.artifact if isinstance(result.artifact, dict) else {}
        allowed |= figures(artifact.get("data", {}))
    for earlier in _earlier(messages, budget.history)[0]:  # what was said and asked, not the summary's ids
        allowed |= numbers_in(str(earlier.content).split(TOOLS_USED)[0])
    allowed |= numbers_in(state.get("question", ""))
    allowed |= numbers_in(notes_text(state.get("notes", [])))
    allowed |= numbers_in(state.get("activity_block", ""))
    allowed |= figures([{"label": c.label, **dict(c.facts)} for c in focus_of(state).cards])
    allowed |= numbers_in(_day(demo_now))
    return allowed


def citable(state: AssistantState) -> dict[str, list[int]]:
    """What an answer may cite (ADR-072): every object the thread showed (`seen`: the tools, the screen, the
    focus, the activity lines), but a wiki or docs section only when a tool of this turn rendered it. A
    section read in an earlier turn, or held by the focus, says nothing about this question: models cited
    « Import Trello : user story », read for another question, as the source of the triage rule."""
    out = {k: list(v) for k, v in state.get("seen", {}).items() if k not in SECTION_TYPES}
    for result in _results(_current(state.get("messages", []))):
        artifact = result.artifact if isinstance(result.artifact, dict) else {}
        for kind in SECTION_TYPES:
            if ids := artifact.get("refs", {}).get(kind):
                known = out.setdefault(kind, [])
                known.extend(i for i in ids if i not in known)
    return out


def _section_rows(data: Any) -> Iterator[Mapping[str, Any]]:
    if isinstance(data, Mapping):
        if isinstance(data.get("ref"), str):
            yield data
        for inner in data.values():
            yield from _section_rows(inner)
    elif isinstance(data, list):
        for inner in data:
            yield from _section_rows(inner)


def section_names(state: AssistantState) -> dict[ObjectRef, list[str]]:
    """The heading and the page of each section this turn's tools rendered, read by code from their rows
    (`ref`, `label`, `page`): what a link to a section must name (`_wording_error`)."""
    names: dict[ObjectRef, list[str]] = {}
    for result in _results(_current(state.get("messages", []))):
        for row in _section_rows(_data_of(result)):
            try:
                ref = parse_ref(row["ref"], SECTION_TYPES)
            except RefError:
                continue
            said = [v for k in ("label", "page") if isinstance(v := row.get(k), str) and v]
            known = names.setdefault(ref, [])
            known.extend(v for v in said if v not in known)
    return {ref: said for ref, said in names.items() if said}


def key_labels(state: AssistantState) -> dict[Key, str]:
    """The label of each keyed object the thread's tools showed (their chips' words, `labels_of`) and the
    focus holds: the names `linked_names` knows beside a key (lane E3a, ADR-075)."""
    found: dict[Key, str] = {}
    chips = [e for e in state.get("entries", []) if e.get("kind") == "tool"]
    said = [(k, v) for c in chips for k, v in (c.get("summary", {}).get("labels") or {}).items()]
    cards = [(f"{c.ref.type}:{c.ref.id}", c.label) for c in focus_of(state).cards if c.label]
    for written, label in [*said, *cards]:
        try:
            ref = parse_ref(written)
        except RefError:
            continue
        if ref.type in KEY_TYPES and isinstance(ref.id, int):
            found.setdefault(Key(ref.type, ref.id), label)
    return found


def prompts_sent(state: AssistantState) -> dict[str, str]:
    """The prompt files this turn's model calls sent, each with its version (`stats.prompts`, beside
    `stats.toolset`; lane E3a, ADR-075): a bench answer is « before » or « after » a prompt change by what its
    run says, not by a set's title. Read off the calls the turn made (its budget log) and the reminder's flag;
    a question code asked (`clarify`) sent none."""
    calls = {report["call"] for report in state.get("budget_log", [])}
    sent = [
        *([SYSTEM] if "agent" in calls else []),
        *([NUDGE] if state.get("nudged") else []),
        *([ANSWER] if "answer" in calls else []),
    ]
    return {prompt.name: prompt.version for prompt in sent}


def _log_budget(report: Report, run_id: int) -> None:
    """Says in the API's log what the budget cut, and warns when a call nears the model's window (before the
    server would cut the prompt itself)."""
    if report["window_warning"]:
        share = round(100 * report["total"] / report["window"])
        log.warning(
            "assistant %s call (run %d): about %d tokens, %d%% of the model's %d-token window",
            report["call"],
            run_id,
            report["total"],
            share,
            report["window"],
        )
    if report["cut"]:
        log.info("assistant %s call (run %d): cut to the budget %s", report["call"], run_id, report["cut"])


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


def _dangling(messages: Sequence[BaseMessage]) -> list[ToolMessage]:
    """Answers for the tool calls a stopped or crashed turn left without one (the provider refuses a call
    without its answer)."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    last_ai = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    if last_ai is None:
        return []
    return [
        ToolMessage(
            render_result(call["name"], {"erreur": "appel interrompu, sans résultat"}),
            tool_call_id=call["id"] or "",
            name=call["name"],
            artifact={"data": {}, "refs": {}, "count": 0},
        )
        for call in last_ai.tool_calls
        if call["id"] not in answered
    ]


def _story_note(card: StoryCard) -> str:
    status = STORY_STATUS.get(card.status, card.status)
    if card.waiting:
        status = "brouillon en attente de la validation de la PO"
    story, request = ObjectRef("story", card.story_id), ObjectRef("request", card.request_id)
    return f"story {story} (demande {request}) : {status}"


async def settle(
    data: AssistantData, named: Sequence[Named], contexts: Sequence[Mapping[str, Collection[int]]]
) -> tuple[list[ObjectRef], list[list[ObjectRef]], list[str]]:
    """The bare-number rule (ADR-060) on what the PO named: a `BareNumber` is looked up in each of René's row
    types, then `pick`ed against the objects already in the conversation or on screen: each of `contexts` in
    turn, the narrowest first (the focus, ADR-061, then everything the thread showed), until one settles it.
    Returns the objects to read, the numbers that still name several objects (each with its candidates: code
    asks), and a note for a number that names nothing."""
    objects: list[ObjectRef] = []
    ambiguous: list[list[ObjectRef]] = []
    notes: list[str] = []
    for item in named:
        if isinstance(item, ObjectRef):
            objects.append(item)
            continue
        matches = [t for t in RECORD_TYPES if await data.exists(t, item.number)]
        picked: list[ObjectRef] = []
        for context in contexts:
            picked = pick(item.number, matches, context)
            if len(picked) <= 1:
                break
        if len(picked) == 1:
            objects.append(picked[0])
        elif picked:
            ambiguous.append(picked)
        else:
            notes.append(
                f"le numéro {item.number} n'est ni un retour, ni une demande, ni un thème, ni une story"
            )
    return list(dict.fromkeys(objects)), ambiguous, notes


def _asked(ambiguous: Sequence[Sequence[ObjectRef]]) -> dict[str, Any]:
    """The question code asks instead of guessing, and its candidates as the chat's refs."""
    return {"text": ask_which(ambiguous), "refs": [_wire(r).model_dump() for g in ambiguous for r in g]}


def _title(text: str) -> str:
    return defuse(capped(text, 120))  # a generated title comes from customer words: defused in a note


def _proposal_note(view: ProposalView) -> str:
    target = view.target
    note = (
        f"proposition {view.id} : renommer {TYPE_LABEL[target.type]} {target.id} ({target.key}) "
        f"« {_title(view.before)} » en « {_title(view.after)} » : {PROPOSAL_STATUS[view.status]}"
    )
    if view.applied is not None and view.applied != view.after:
        note += f", avec le titre de la PO « {_title(view.applied)} »"
    return note


async def proposals(
    ctx: "AssistantContext", question: str, turn: int
) -> tuple[list[str], list[dict[str, Any]], Refs]:
    """Where the thread's proposals stand, as trusted notes (René knows the outcome on the next turn), their
    targets (citable), and a typed « oui » / « non » (D2): code decides the proposal when the whole message is
    one of `domain.changes.typed_decision`'s phrasings and exactly one proposal waits; never the model."""
    port, thread = ctx.tools.changes, ctx.tools.thread_id
    if port is None or thread is None:
        return [], [], {}
    recent = await port.in_thread(thread, MAX_PROPOSAL_NOTES)
    notes: list[str] = []
    chips: list[dict[str, Any]] = []
    waiting = [p for p in recent if p.status == "waiting"]
    if (typed := typed_decision(question)) is not None and waiting:
        if len(waiting) > 1:
            notes.append("plusieurs propositions attendent : la PO décide avec les boutons de chaque carte")
        else:
            decided, chip = await _decide_typed(ctx, waiting[0], typed, turn)
            chips.append(chip)
            recent = [decided if p.id == decided.id else p for p in recent]
            notes.append(f"la PO a répondu « {typed_answer(question)} » à la proposition {decided.id}")
    notes.extend(_proposal_note(p) for p in recent)
    targets: list[Refs] = [{p.target.type: [p.target.id]} for p in recent]
    refs = merge_refs(*targets)
    return notes, chips, refs


def typed_answer(question: str) -> str:
    return defuse(capped(question, 20))


async def _decide_typed(
    ctx: "AssistantContext", waiting: ProposalView, typed: Literal["apply", "reject"], turn: int
) -> tuple[ProposalView, dict[str, Any]]:
    """The PO's typed decision, applied through the proposal's graph as her button is; its chip shows the
    card."""
    assert ctx.tools.changes is not None
    call_id = f"{PREFETCH_PREFIX}{uuid4().hex[:12]}"
    args = {"proposal_id": waiting.id, "decision": typed}
    await ctx.emit({"type": "tool_call", "id": call_id, "name": DECIDE_TOOL, "args": args, "auto": True})
    started = time.perf_counter()
    error: str | None = None
    decided = waiting
    try:
        decided = await ctx.tools.changes.decide(waiting.id, Decision(action=typed))
    except Exception:  # the card's buttons still work: a note, never a failed turn
        log.exception("typed decision on proposal %s failed", waiting.id)
        error = f"proposition {waiting.id} : décision impossible pour le moment, utiliser les boutons"
    refs: Refs = {decided.target.type: [decided.target.id]}
    result = ToolResult(data={}, refs=refs, count=1, proposal_id=decided.id)
    ms = round((time.perf_counter() - started) * 1000)
    chip = {**_chip(call_id, DECIDE_TOOL, result, ms, error), "auto": True}
    await ctx.emit({"type": "tool_result", **chip})
    return decided, {"kind": "tool", "turn": turn, "args": args, **chip}


def _aware(awareness: Awareness) -> AssistantState:
    """The turn's activity, as the state keeps it (`assistant_activity.catch_up`)."""
    return {
        "activity_mark": awareness.mark,
        "activity_from": awareness.since,
        "activity_block": awareness.block,
    }


async def prepare(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    question = state["question"]
    turn = state.get("turn", 0) + 1
    notes: list[str] = []
    seen: Refs = {}
    stories: Refs = {}  # the stories the screen block tells of, and their requests
    selected: ObjectRef | None = None
    page = PageContext.model_validate(state["context"]) if state.get("context") else None
    if page is not None:
        notes.append(f"page affichée : {PAGE_LABEL[page.page]}")
        if (sel := page.selection) is not None:
            key = ObjectRef(sel.type, sel.id)
            if await ctx.tools.data.exists(sel.type, sel.id):
                notes.append(f"sélection à l'écran : {TYPE_LABEL[sel.type]} {key}")
                seen[sel.type] = [sel.id]
                selected = key
            else:
                notes.append(f"sélection à l'écran introuvable : {TYPE_LABEL[sel.type]} {key}")
    for story_id in list(state.get("seen", {}).get("story", []))[-5:]:
        if (card := await ctx.tools.drafts.card(story_id)) is not None:
            notes.append(_story_note(card))
            # what code writes in the screen block is citable (ADR-072): the story and its request
            stories = merge_refs(stories, {"story": [card.story_id], "request": [card.request_id]})
    entry = _user_entry(turn, question, page, ctx.clock())
    # The screen the message was sent from goes with it: the PO's history shows « depuis REQ-12 ».
    sent = {"index": turn, "text": question, "at": entry["at"], "context": entry["context"]}
    await ctx.emit({"type": "user", **sent})
    proposal_notes, decided, targets = await proposals(ctx, question, turn)
    notes.extend(proposal_notes)
    seen = merge_refs(seen, targets)
    # Keys read from the data, not guessed (« BL-11 » → its sequence id: the backlog snapshot, lane A2).
    known = await ctx.tools.data.known(question)
    named = resolve(question, known, types=FETCHABLE)
    # A bare number is settled by code (ADR-060): against what the conversation is about first (the focus, and
    # the screen), then against everything the thread showed.
    before = focus_of(state)
    on_screen = cast(dict[str, list[int]], seen)
    in_focus_before: dict[str, list[int]] = {
        t: [int(r.id) for r in before.refs() if r.type == t] for t in RECORD_TYPES
    }
    about = merge_seen(on_screen, in_focus_before)
    shown = merge_seen(state.get("seen"), on_screen)
    objects, ambiguous, unknown = await settle(ctx.tools.data, named, (about, shown))
    notes += unknown
    if ambiguous:  # code asks which: nothing is read, no model is called, the focus and the mark stay
        block, cut = render_focus(before, FollowUp(), limit=ctx.budget.focus)
        return {
            **_turn_start(state, turn, notes, seen, ambiguous),
            "messages": [*_dangling(state.get("messages", [])), HumanMessage(question)],
            "entries": [entry, *decided],
            "focus_block": block,
            "focus_cut": cut,
            "named": [],
            "writable": {},
        }
    # The focus (ADR-061, amended): what the PO's words point at (« celle-ci », « ce rang », « ses comptes »),
    # resolved by code (a key in the message, the object on screen, the subject), is read like what they
    # named; only what they named becomes the subject.
    follow = follow_up(question, before, selected, objects)
    pointed = list(dict.fromkeys([*objects, *follow.refs]))[:MAX_PREFETCH]
    focus = start_turn(before, named=objects)
    fetched, chips, found, cards = await prefetch(ctx, pointed, turn)
    focus = with_cards(focus, cards)
    focus_block, focus_cut = render_focus(focus, follow, limit=ctx.budget.focus)
    # What a write may name: a number of the PO's own message (« demande 34 », « REQ-34 »), the object
    # selected on screen, the object their words pointed at, and what the thread showed before this turn.
    numbers = [int(n) for n in numbers_in(question) if n == n.to_integral_value()]
    earlier = state.get("seen", {})
    writable: dict[str, list[int]] = {
        kind: list(
            dict.fromkeys(
                [
                    *earlier.get(kind, []),
                    *seen.get(kind, []),
                    *numbers,
                    *(int(r.id) for r in follow.refs if r.type == kind),
                ]
            )
        )
        for kind in WRITABLE_TYPES
    }
    in_focus: Refs = {t: [int(r.id) for r in focus.refs() if r.type == t] for t in REF_TYPES}
    awareness = await catch_up(
        ctx.tools.activity, state.get("activity_mark"), ctx.tools.thread_id, new_thread=turn == 1
    )
    return {
        **_turn_start(state, turn, notes, seen, ambiguous),
        **_aware(awareness),
        "messages": [*_dangling(state.get("messages", [])), HumanMessage(question), *fetched],
        "entries": [entry, *decided, *chips],
        # what the focus holds is citable: a tool showed it, or the PO put it there (checked by the API); so
        # is what code wrote in the other blocks: the activity lines (a run's key too) and the screen's
        # stories with their requests (ADR-072). A section: only once a tool of the turn renders it.
        "seen": cast(dict[str, list[int]], merge_refs(seen, stories, found, in_focus, awareness.refs)),
        "focus": focus.to_state(),
        "named": [ref_json(r) for r in pointed],
        "focus_block": focus_block,
        "focus_cut": focus_cut,
        "writable": writable,  # what a prefetch shows never joins: customer words read
        "customer_read": bool(fetched) and ctx.toolset.read_tool.customer_text,
        # what the PO named answers from the data read; a module read for a word of hers does not (above)
        "prefetched": bool(fetched) and any(r.type not in CONTEXT_TYPES for r in pointed),
    }


def _user_entry(turn: int, question: str, page: PageContext | None, at: datetime) -> dict[str, Any]:
    """The PO's message as the thread keeps it, with the screen it was sent from."""
    return {
        "kind": "user",
        "turn": turn,
        "text": question,
        "context": None if page is None else page.model_dump(mode="json"),
        "at": at.isoformat(timespec="seconds"),
    }


def _turn_start(
    state: AssistantState, turn: int, notes: list[str], seen: Refs, ambiguous: Sequence[Sequence[ObjectRef]]
) -> AssistantState:
    """What every turn starts with: its notes, its counters at zero, the question code asks (if any)."""
    return {
        "turn": turn,
        "seen": cast(dict[str, list[int]], seen),
        "notes": notes,
        "budget_log": [],
        "rounds": 0,  # a prefetch is code's: it takes none of the model's rounds
        "tool_turns": 0,
        "invalid": 0,
        "drafted": False,
        "customer_read": False,
        "nudged": False,
        "prefetched": False,
        "spent": [],
        "pending": None,
        "clarify": _asked(ambiguous) if ambiguous else None,
    }


async def _say(
    ctx: AssistantContext, turn: int, shown: dict[str, Any], usage: dict[str, Any] | None
) -> AssistantState:
    """The turn's answer, sent to the PO and kept for the thread's reload."""
    at = ctx.clock().isoformat(timespec="seconds")
    await ctx.emit({"type": "answer", "at": at, **shown})
    if usage is not None:
        await ctx.emit({"type": "usage", **usage})
    entry = {"kind": "answer", "turn": turn, "at": at, **shown, "usage": usage}
    return {"messages": [AIMessage(shown["text"])], "entries": [entry]}


async def clarify(state: AssistantState, runtime: Context) -> AssistantState:
    """The PO's bare number names several objects (« #382 »: a feedback and a request): code asks which, by
    key, with no model call (ADR-060). The candidates are the answer's refs, so the PO can open each."""
    asked = state["clarify"]
    assert asked is not None  # `prepare` routes here only with a question to ask
    shown = {
        "text": asked["text"],
        "refs": asked["refs"],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        "clarify": True,  # written by code: the web shows it without the model's colour
    }
    return await _say(runtime.context, state["turn"], shown, None)


def after_prepare(state: AssistantState) -> str:
    return "clarify" if state.get("clarify") else "agent"


def _chip(call_id: str, name: str, result: ToolResult, ms: int, error: str | None) -> dict[str, Any]:
    """A tool call as the PO sees it: its name, what it found (count and ids), its time, its refusal."""
    summary: dict[str, Any] = {"count": result.count, "ids": result.refs}
    if result.links:  # the pages the chips open (a backlog item in Plane): the PO's screen, not the model
        summary["links"] = result.links
    if labels := labels_of(result.data, result.refs):  # the words beside each key on the chips, read by code
        summary["labels"] = labels
    if result.filters is not None:  # lane E3b: the filters a count or a list ran with, shown in the row
        summary["filters"] = result.filters
    chip: dict[str, Any] = {"id": call_id, "name": name, "summary": summary, "ms": ms}
    if result.story_id is not None:
        chip["story_id"] = result.story_id
    if result.proposal_id is not None:
        chip["proposal_id"] = result.proposal_id
    if error is not None:
        chip["error"] = error
    return chip


def _result_message(call_id: str, name: str, result: ToolResult) -> ToolMessage:
    return ToolMessage(
        render_result(name, result.data),
        tool_call_id=call_id,
        name=name,
        artifact={"data": result.data, "refs": result.refs, "count": result.count},
    )


async def prefetch(
    ctx: AssistantContext, named: Sequence[ObjectRef], turn: int
) -> tuple[list[AnyMessage], list[dict[str, Any]], Refs, list[Card]]:
    """The objects the PO named or pointed at, fetched by code before the model's first turn: per object a
    call of the tool set's reader (`get_object`, or `get_items` in the six; id `pre-…`) and its result, its
    chip marked `auto` (« trouvé par René »), its focus card. A refusal (no such object) or a reader that
    fails is the result's `erreur`, which the model reads; the turn goes on."""
    tool = ctx.toolset.read_tool
    messages: list[AnyMessage] = []
    entries: list[dict[str, Any]] = []
    found: Refs = {}
    cards: list[Card] = []
    for ref in named:
        call_id = f"{PREFETCH_PREFIX}{uuid4().hex[:12]}"
        args = ctx.toolset.read_args(ref)
        await ctx.emit({"type": "tool_call", "id": call_id, "name": tool.name, "args": args, "auto": True})
        started = time.perf_counter()
        error: str | None = None
        try:
            parsed = tool.spec.args.model_validate(args)
            result = await tool.run(parsed, ctx.tools)
        except ToolError as e:
            error = str(e)
        except Exception:  # a reader failed (the database, Plane): a note for the model, never a failed turn
            log.exception("prefetch of %s failed", ref)
            error = f"{ref} : lecture impossible pour le moment"
        if error is not None:
            result = ToolResult(data={"erreur": error})
        else:
            cards.extend(returned(tool, parsed, result)[1])
        ms = round((time.perf_counter() - started) * 1000)
        chip = {**_chip(call_id, tool.name, result, ms, error), "auto": True}
        await ctx.emit({"type": "tool_result", **chip})
        messages.append(AIMessage("", tool_calls=[{"name": tool.name, "args": args, "id": call_id}]))
        messages.append(_result_message(call_id, tool.name, result))
        entries.append({"kind": "tool", "turn": turn, "args": args, **chip})
        found = merge_refs(found, result.refs)
    return messages, entries, found, cards


async def _status(ctx: AssistantContext, phase: str, **more: Any) -> None:
    if ctx.router.busy:  # another call holds the model: say so rather than look frozen
        await ctx.emit({"type": "status", "phase": "queued"})
    await ctx.emit({"type": "status", "phase": phase, **more})


def _call_error(call: Mapping[str, Any], bound: Mapping[str, Tool]) -> str | None:
    tool = bound.get(call["name"])
    if tool is None:
        return f"outil inconnu : {call['name']!r} ; outils : {', '.join(bound)}"
    try:
        tool.spec.args.model_validate(call["args"])
    except ValidationError as e:
        return f"arguments invalides pour {call['name']} : {e}"[:600]
    return None


async def agent(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    if state.get("rounds", 0) >= MAX_ROUNDS or state.get("tool_turns", 0) >= MAX_TOOL_TURNS:
        return {"next": "answer"}
    await _status(ctx, "thinking")
    bound = ctx.toolset.bound(ctx.writes)
    view, report = tool_view(state, ctx.demo_now, ctx.budget, writes=ctx.writes, toolset=ctx.toolset)
    _log_budget(report, ctx.run_id)
    turn = await ctx.router.tool_turn(view, tuple(t.spec for t in bound.values()))
    counted: AssistantState = {
        "tool_turns": state.get("tool_turns", 0) + 1,
        "spent": [*state.get("spent", []), turn.tokens],
        "budget_log": [*state.get("budget_log", []), report],
    }
    if not turn.message.tool_calls:  # its text is never shown (rule 2)
        if state.get("rounds", 0) == 0 and not state.get("nudged") and not state.get("prefetched"):
            # Nothing found yet this turn: a small model sometimes answers from nowhere (live: « Y a-t-il des
            # bugs bloquants ? »). Remind it once which tool answers what; a second « no tool » is taken as
            # meant. After a prefetch the data is there: no reminder (TOOLS_PLAN §2, point 9), unless all it
            # read is context (`CONTEXT_TYPES`: golden after, a module stood in for the wiki's offers).
            return {**counted, "nudged": True, "next": "agent"}
        return {**counted, "next": "answer"}
    first = turn.message.tool_calls[0]  # one tool per round: the others are dropped, never run
    call: dict[str, Any] = {
        "name": first["name"],
        "args": first["args"],
        "id": first.get("id") or f"call-{uuid4().hex[:12]}",
    }
    asked = AIMessage("", tool_calls=[call])  # the transcript keeps the call alone, without any text
    error = _call_error(call, bound)
    if error is None:
        return {**counted, "messages": [asked], "pending": call, "next": "tools"}
    refused = ToolMessage(
        render_result(call["name"], {"erreur": error}),
        tool_call_id=call["id"],
        name=call["name"],
        artifact={"data": {}, "refs": {}, "count": 0},
    )
    invalid = state.get("invalid", 0) + 1
    return {
        **counted,
        "messages": [asked, refused],
        "invalid": invalid,
        "next": "agent" if invalid <= MAX_INVALID else "answer",
    }


async def tools(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    call = state["pending"]
    assert call is not None  # `agent` sends only a validated call here
    tool = ctx.toolset.bound(ctx.writes)[call["name"]]
    args = tool.spec.args.model_validate(call["args"])
    shown_args = args.model_dump(mode="json", exclude_none=True)
    await ctx.emit({"type": "tool_call", "id": call["id"], "name": tool.name, "args": shown_args})
    await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name})

    async def on_step(step: str) -> None:
        await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name, "step": step})

    writable = state.get("writable", {})
    focus = focus_of(state)
    env = ctx.tools.with_turn(
        story_intent=asks_for_story(state["question"]),
        rename_intent=asks_to_rename(state["question"]),
        writable=writable,
        drafted=state.get("drafted", False),
        on_step=on_step,
        focus=focus,
        activity_from=state.get("activity_from"),
    )
    started = time.perf_counter()
    error: str | None = None
    # The same read again in this turn (medium re-read the same two requests three times, about 40,000
    # tokens): a short note, not a second copy (ADR-072). Its data is still in the view, whole or abridged.
    repeated = read_before(state, tool, args, ctx.toolset, ctx.budget.results)
    try:
        result = repeated if repeated is not None else await tool.run(args, env)
    except ToolError as e:
        error = str(e)
        result = ToolResult(data={"erreur": error})
    ms = round((time.perf_counter() - started) * 1000)
    # Two guards, two questions (rule 11). The working set: was this call chosen before any customer words
    # were read (then the list it returned is René's « last list »)? A write: has nothing of this turn,
    # this call's own result included, shown customer words (then what it showed may be written to)? A
    # repeated read reads nothing: it changes neither.
    trusted = not state.get("customer_read", False)
    customer_read = not trusted or (tool.customer_text and repeated is None)
    if error is None and repeated is None:
        named = [ref_of(r) for r in state.get("named", [])]
        focus = moved(focus, tool, args, result, trusted=trusted, named=named)
    chip = _chip(call["id"], tool.name, result, ms, error)
    await ctx.emit({"type": "tool_result", **chip})
    answer = _result_message(call["id"], tool.name, result)
    return {
        "messages": [answer],
        "entries": [{"kind": "tool", "turn": state["turn"], "args": shown_args, **chip}],
        "seen": cast(dict[str, list[int]], result.refs),
        "rounds": state.get("rounds", 0) + 1,
        "drafted": state.get("drafted", False) or result.story_id is not None,
        "writable": writable if customer_read or repeated else _grown(writable, result.refs),
        "customer_read": customer_read,
        "pending": None,
        "focus": focus.to_state(),
    }


ALREADY_READ = (
    "{keys} : déjà lu dans ce message avec les mêmes arguments, ses données sont plus haut{how} ; "
    "réponds avec elles, sans le relire"
)
HOW_SENT: dict[Level, str] = {"whole": "", "abridged": f" ({ABRIDGED_NOTE})", "keys": ""}


def read_before(
    state: AssistantState, tool: Tool, args: BaseModel, toolset: ToolSet, limit: int
) -> ToolResult | None:
    """A note instead of a second read (ADR-072): when this call is the set's reader (`get_object`,
    `get_items`) with the same arguments as a read of this turn (the prefetch's included) that succeeded and
    that the view still sends whole or abridged. None: the call runs."""
    if tool.name != toolset.read_tool.name:
        return None
    turn = _current(state.get("messages", []))
    calls = {c["id"]: c for m in turn if isinstance(m, AIMessage) for c in m.tool_calls}
    results = [m for m in turn if isinstance(m, ToolMessage)]
    wanted = args.model_dump()
    for result, level in zip(results, _levels(results, limit), strict=True):
        call = calls.get(result.tool_call_id)
        data = _data_of(result)
        if call is None or call["name"] != tool.name or "erreur" in data or level == "keys":
            continue
        try:
            same = tool.spec.args.model_validate(call["args"]).model_dump() == wanted
        except ValidationError:
            continue
        if same:
            objects = [r for r in tool.subjects(args, ToolResult(data=data)) if r.type in REF_TYPES]
            refs = merge_refs(*({cast(RefType, r.type): [cast(int, r.id)]} for r in objects))
            keys = ", ".join(map(str, objects)) or "cet objet"
            note = ALREADY_READ.format(keys=keys, how=HOW_SENT[level])
            return ToolResult(data={"note": note}, refs=refs, count=len(objects))
    return None


def _grown(writable: Mapping[str, list[int]], refs: Refs) -> dict[str, list[int]]:
    """What a write may name, with what a tool showed before any customer words were read this turn."""
    return {
        kind: list(dict.fromkeys([*writable.get(kind, []), *refs.get(kind, [])])) for kind in WRITABLE_TYPES
    }


def moved(
    focus: Focus,
    tool: Tool,
    args: BaseModel,
    result: ToolResult,
    *,
    trusted: bool,
    named: Sequence[ObjectRef],
) -> Focus:
    """The focus after a call: `after_tool` on the objects the tool returned (not their relations, nor what a
    list only mentions), with their cards (`returned`: a re-read subject gets its fresh card). The subject
    never moves here: it is the PO's (ADR-061, amended)."""
    subjects, cards = returned(tool, args, result)
    return with_cards(after_tool(focus, subjects, trusted=trusted, named=named), cards)


def returned(tool: Tool, args: BaseModel, result: ToolResult) -> tuple[list[ObjectRef], list[Card]]:
    """The objects a call returned and their cards from its data: `get_object`'s view; a list's rows (a six
    tool's items, `get_items`' included), in order; none for an object a tool acted on (it keeps the card it
    had). One rule for the focus after the model's call and for the prefetch's cards."""
    subjects = tool.subjects(args, result)
    if tool.returns == "argument":
        return subjects, [card_of(ref, result.data) for ref in subjects]
    if tool.returns == "target":
        return subjects, []
    cards = listed(subjects, result.data)
    return [card.ref for card in cards], cards


def focus_stats(focus: Focus) -> dict[str, Any]:
    """The focus as a run's stats keep it (the console, the Focus eval): its objects, not their cards."""
    return {k: v for k, v in focus.to_state().items() if k != "cards"}


def fallback(state: AssistantState) -> Answer:
    """The code-written answer when the model's was refused twice: what the tools returned, by key."""
    results = _results(_current(state.get("messages", [])))
    if not results:
        return Answer(reponse=f"{FALLBACK} Pouvez-vous reformuler ou préciser la question ?", refs=[])
    lines = [f"{FALLBACK} Voici ce que les outils ont rendu :", ""]
    refs: list[str] = []
    for m in results:
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        found: Mapping[str, Sequence[int]] = artifact.get("refs", {})
        lines.append(f"- {summary_line(m.name or 'outil', artifact.get('count', 0), {})}")
        for kind in REF_TYPES:
            refs.extend(str(ObjectRef(kind, i)) for i in found.get(kind, ()))
    return Answer(reponse="\n".join(lines), refs=list(dict.fromkeys(refs))[:MAX_REFS])


def turn_usage(spent: Sequence[Tokens | None], window: int | None = None) -> dict[str, int | None]:
    """The turn's token usage, from what each of its model calls reported: sums and a maximum, by code;
    `window`: the model's context length from the settings (null: unknown)."""
    total = total_tokens(spent)
    known = None if total is None else [t["input_tokens"] for t in spent if t is not None]
    return {
        "input_tokens": None if total is None else total["input_tokens"],
        "output_tokens": None if total is None else total["output_tokens"],
        "calls": len(spent),
        "context_tokens": max(known) if known else None,  # the largest prompt: how full the context got
        "context_window": window,  # `Settings.context_window`: no provider tells it cheaply
    }


async def answer(state: AssistantState, runtime: Context) -> AssistantState:
    ctx = runtime.context
    seen = citable(state)
    sections = section_names(state)
    allowed = allowed_figures(state, ctx.demo_now, ctx.budget)
    await _status(ctx, "answering")
    sent = ""
    spent = list(state.get("spent", []))
    result: Structured[Answer] | None = None
    view, report = answer_view(state, ctx.demo_now, ctx.budget)
    _log_budget(report, ctx.run_id)
    # A drafted story's card is the story: the answer only introduces it.
    checker = AnswerCheck(seen, allowed, sections, story_shown=state.get("drafted", False))
    stream = ctx.router.stream_structured(Answer, view, check=checker)
    try:
        async with aclosing(stream) as events:
            async for event in events:
                if isinstance(event, Partial):
                    text = event.data.get("reponse")
                    if isinstance(text, str) and len(text) > len(sent) and text.startswith(sent):
                        await ctx.emit({"type": "token", "text": text[len(sent) :]})
                        sent = text
                elif isinstance(event, Retry):
                    sent = ""
                    checker.last = True  # the stream resumes into the last attempt only after this event
                    spent.append(event.tokens)
                    await ctx.emit({"type": "reset", "reason": "check"})
                    await ctx.emit({"type": "status", "phase": "checking"})
                elif isinstance(event, Final):
                    result = event.result
                    spent.append(result.tokens)
    except LLMOutputError:
        result = None
    final = result.value if result is not None else fallback(state)
    # « Nom(ACC-05) » made the link it means, by code, once the check passed (a fallback is code's own text)
    if result is not None:
        final = final.model_copy(update={"reponse": linked_names(final.reponse, key_labels(state))})
    if result is None and sent:
        await ctx.emit({"type": "reset", "reason": "fallback"})
    shown = {
        "text": final.reponse,
        "refs": [r.model_dump() for r in final.cited()],
        "provider": None if result is None else result.provider,
        "model": None if result is None else result.model,
        "seconds": None if result is None else round(result.seconds, 2),
        "fallback": result is None,
        # the section links code renamed on the last attempt (`AnswerCheck`), in the run row's stats too
        **({"reworded": checker.reworded} if result is not None and checker.reworded else {}),
    }
    # A fallback is code's: no model answer to count.
    usage = None if result is None else turn_usage(spent, ctx.budget.window)
    said = await _say(ctx, state["turn"], shown, usage)
    return {**said, "budget_log": [*state.get("budget_log", []), report]}


def after_agent(state: AssistantState) -> str:
    return state.get("next", "answer")


def build_graph() -> StateGraph[AssistantState, AssistantContext, AssistantState, AssistantState]:
    graph = StateGraph(AssistantState, context_schema=AssistantContext)
    graph.add_node("prepare", prepare)
    graph.add_node("clarify", clarify)
    graph.add_node("agent", agent)
    graph.add_node("tools", tools)
    graph.add_node("answer", answer)
    graph.add_edge(START, "prepare")
    graph.add_conditional_edges("prepare", after_prepare, ["clarify", "agent"])
    graph.add_edge("clarify", END)
    graph.add_conditional_edges("agent", after_agent, ["tools", "agent", "answer"])
    graph.add_edge("tools", "agent")
    graph.add_edge("answer", END)
    return graph


type CompiledAssistant = CompiledStateGraph[AssistantState, AssistantContext, AssistantState, AssistantState]

GRAPH = build_graph().compile(name="assistant")  # drawn by the console; turns compile with the checkpointer


# ── Running a turn, reading a thread ────────────────────────────────────────────────────────────────


class TurnOutcome(BaseModel):
    run_id: int
    thread_id: str
    turn: int
    answer: dict[str, Any]


class ThreadView(BaseModel):
    thread_id: str
    entries: list[dict[str, Any]]  # the PO's messages, the tool chips and the answers, in order


CHAT_PREFIX = "chat-"  # every assistant thread id starts so; other graphs use their own (`story-…`)


def new_thread_id() -> str:
    return f"{CHAT_PREFIX}{uuid4().hex}"


def _config(thread_id: str, callbacks: Sequence[BaseCallbackHandler] = ()) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id}, "callbacks": list(callbacks)}


_closing: set["asyncio.Future[None]"] = set()  # run rows being closed after a stop, kept from the GC


async def run_turn(
    context: AssistantContext,
    thread_id: str,
    question: str,
    page: PageContext | None = None,
    on_started: Callable[[int], None] | None = None,
    *,
    chosen: ModelProvider | None = None,
    chosen_model: str | None = None,
) -> TurnOutcome:
    """One PO message, from the first tool to the answer, recorded as a `run` (graph `assistant`).

    `chosen`: the PO's own model for the chat (the app sends it, checked by the route); without it, the
    console's choice for `assistant`, else the environment default (ADR-062). `chosen_model`: one of that
    provider's allowed models (TC.14); without it, the console's model when its provider is `chosen`, else
    the provider's default. `run.model` records the one that answered."""
    llm = await context.router.for_graph("assistant", chosen=chosen, chosen_model=chosen_model)
    run_id = await context.runs.start_run(llm.provider, llm.model_name, thread_id)
    if on_started is not None:
        on_started(run_id)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    ctx = replace(context, router=llm, run_id=run_id, tools=replace(context.tools, thread_id=thread_id))
    graph = build_graph().compile(checkpointer=ctx.checkpointer, name="assistant")
    graph_input: AssistantState = {
        "question": question,
        "context": None if page is None else page.model_dump(mode="json"),
    }
    started = time.perf_counter()

    def stats(**more: Any) -> dict[str, Any]:
        return {
            "thread_id": thread_id,
            "seconds": round(time.perf_counter() - started, 2),
            "steps": [s.model_dump() for s in recorder.steps()],
            # The tool set that answered and its revision (ADR-073, ADR-084): what names a bench answer, and
            # tells a run before a change of the set's tools from one after it. Every run, the eval's too.
            "toolset": ctx.toolset.name,
            "toolset_revision": ctx.toolset.revision,
            **more,
        }

    try:
        state = cast(
            AssistantState, await graph.ainvoke(graph_input, _config(thread_id, callbacks), context=ctx)
        )
    except BaseException as e:  # a stop (CancelledError) is recorded like a failure, then goes on
        stopped = not isinstance(e, Exception)
        if not stopped:  # the thread keeps the failed turn, the PO sees it live (ADR-081)
            config = llm.configs.get(cast(ModelProvider, llm.active))  # None on replay
            await _fail(ctx, graph, thread_id, question, page, describe_failure(e, config))
        closing = asyncio.ensure_future(
            context.runs.finish_run(
                run_id, stats(stopped=True) if stopped else stats(error=f"{type(e).__name__}: {e}"[:500])
            )
        )
        _closing.add(closing)
        closing.add_done_callback(_closing.discard)
        await asyncio.shield(closing)  # a second stop while the row is written does not leave it open
        raise
    entries = state.get("entries", [])
    turn = state["turn"]
    chips = [e for e in entries if e["kind"] == "tool" and e["turn"] == turn]
    final = next(e for e in reversed(entries) if e["kind"] == "answer")
    await context.runs.finish_run(
        run_id,
        stats(
            turn=turn,
            tools=[c["name"] for c in chips],
            prefetched=sum(1 for c in chips if c.get("auto")),
            tool_errors=sum(1 for c in chips if "error" in c),
            rounds=state.get("rounds", 0),
            tool_turns=state.get("tool_turns", 0),
            invalid_calls=state.get("invalid", 0),
            fallback=final["fallback"],
            reworded=final.get("reworded", []),  # section links code renamed rather than fall back (ADR-079)
            clarified=final.get("clarify", False),
            context=state.get("budget_log", []),  # tokens per block, per model call (ADR-061)
            focus=focus_stats(focus_of(state)),
            prompts=prompts_sent(state),
        ),
    )
    return TurnOutcome(run_id=run_id, thread_id=thread_id, turn=turn, answer=final)


async def _fail(
    ctx: AssistantContext,
    graph: CompiledAssistant,
    thread_id: str,
    question: str,
    page: PageContext | None,
    failure: TurnFailure,
) -> None:
    """A failed turn, kept in its thread and sent live. The event goes out even when the thread cannot be
    written (the checkpointer down with the rest): the PO then sees the failure until the next reload."""
    turn: int | None = None
    try:
        turn = await record_failure(graph, thread_id, question, page, failure, ctx.clock())
    except Exception:
        log.exception("assistant: could not record the failed turn of %s", thread_id)
    await ctx.emit(
        {
            "type": "error",
            "turn": turn,
            "detail": failure.detail,
            "summary": failure.summary,
            "retryable": failure.retryable,
        }
    )


async def record_failure(
    graph: CompiledAssistant,
    thread_id: str,
    question: str,
    page: PageContext | None,
    failure: TurnFailure,
    at: datetime,
) -> int:
    """Writes a failed turn into the thread's checkpoint, as if its `answer` step had run: the PO's question
    when `prepare`'s step was not saved (the failure came first), then the `error` entry, with the question
    again so « Réessayer » works after a reload. Returns the turn's number. The model's transcript is left as
    it is: the next turn's `prepare` repairs what a failure left dangling, as after a stop."""
    config = _config(thread_id)
    values = cast(AssistantState, (await graph.aget_state(config)).values or {})
    turn = values.get("turn", 0)
    entries = values.get("entries") or []
    update: AssistantState = {}
    added: list[dict[str, Any]] = []
    if not _asked_and_open(entries, turn, question):
        turn += 1
        added.append(_user_entry(turn, question, page, at))
        update["turn"] = turn
    added.append(
        {
            "kind": "error",
            "turn": turn,
            "at": at.isoformat(timespec="seconds"),
            "detail": failure.detail,
            "summary": failure.summary,
            "retryable": failure.retryable,
            "question": question,
        }
    )
    update["entries"] = added
    await graph.aupdate_state(config, update, as_node="answer")
    return turn


def _asked_and_open(entries: Sequence[Mapping[str, Any]], turn: int, question: str) -> bool:
    """`prepare` saved this question as `turn`, and nothing ended that turn yet (no answer, no error)."""
    of_turn = [e for e in entries if e.get("turn") == turn]
    asked = any(e.get("kind") == "user" and e.get("text") == question for e in of_turn)
    return asked and not any(e.get("kind") in ("answer", "error") for e in of_turn)


async def read_entries(checkpointer: BaseCheckpointSaver[Any], thread_id: str) -> list[dict[str, Any]]:
    """What the PO saw of a thread, from its checkpoint: empty when it has none (never used, or unknown)."""
    graph = build_graph().compile(checkpointer=checkpointer, name="assistant")
    snapshot = await graph.aget_state(_config(thread_id))
    values = cast(AssistantState, snapshot.values or {})
    return list(values.get("entries") or [])


async def read_thread(context: AssistantContext, thread_id: str) -> ThreadView | None:
    """The thread as the PO saw it, from its checkpoint; None when it has none (never used, or unknown)."""
    entries = await read_entries(context.checkpointer, thread_id)
    return ThreadView(thread_id=thread_id, entries=entries) if entries else None


# ── The focus, as the PO sees and edits it (ADR-061) ────────────────────────────────────────────────


class FocusError(ValueError):
    """An object the PO cannot put in the focus: the fetcher's refusal, in French (« la demande 999 n'existe
    pas »)."""


async def read_focus(checkpointer: BaseCheckpointSaver[Any], thread_id: str) -> Focus:
    """A thread's focus, from its checkpoint: empty when it has none."""
    graph = build_graph().compile(checkpointer=checkpointer, name="assistant")
    snapshot = await graph.aget_state(_config(thread_id))
    return focus_of(snapshot.values or {})


async def write_focus(
    context: AssistantContext, thread_id: str, primary: ObjectRef | None, working_set: Sequence[ObjectRef]
) -> Focus:
    """The focus the PO set with the chips, into the thread's checkpoint; the next turn reads it. An object
    new to the focus is checked and given its card by `get_object`'s own fetcher; one it held keeps its card.
    Call it only between turns (the API refuses while one runs)."""
    current = await read_focus(context.checkpointer, thread_id)
    working = tuple(dict.fromkeys(working_set))[:MAX_WORKING_SET]
    wanted = Focus(primary=primary, working_set=working, skill=current.skill, cards=current.cards)
    cards: list[Card] = []
    for ref in wanted.refs():
        if current.holds(ref):
            continue
        try:
            result = await fetch_object(ref, context.tools)
        except ToolError as e:
            raise FocusError(str(e)) from e
        cards.append(card_of(ref, result.data))
    focus = with_cards(wanted, cards)
    graph = build_graph().compile(checkpointer=context.checkpointer, name="assistant")
    await graph.aupdate_state(_config(thread_id), {"focus": focus.to_state()}, as_node="answer")
    return focus
