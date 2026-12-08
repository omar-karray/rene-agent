"""The answer code writes when the model's answer is refused twice: a short question, never a guess.

Since René v2.3 (ADR-091, owner rule B) the fallback asks what the PO is after, written by code from the
turn's objects, with no model call: what she named, the object on her screen, what the tools read. « Je ne
suis pas sûr de ce que vous cherchez à propos de Spart AI : ce qu'en dit la documentation, les demandes qui le
concernent, ou le bug REQ-264 ? » What the tools returned is still kept, one line per call, folded under the
question in the chat (`tool_lines`). A turn with no object asks her to rephrase.

One case is no question (ADR-099): the PO asked René to compute (« multiplié par deux ») and the model's
answer was refused for a figure no data gave. Code then says René does not compute and gives the figures it
read on the turn's objects (`figures_read`), so the turn ends with the facts, not with a vague question.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from app.assistant.answers.answer import MAX_REFS, Answer
from app.assistant.graph.state import AssistantState, PageContext
from app.assistant.memory.focus import focus_of, ref_of
from app.assistant.memory.history import current, tool_results
from app.assistant.refs import KEYED, REF_TYPES, ObjectRef, ObjectType
from app.assistant.tools.tool import summary_line

FALLBACK = "Je n'ai pas pu formuler une réponse vérifiée."
CLARIFY = "Je ne suis pas sûr de ce que vous cherchez"
REPHRASE = f"{FALLBACK} Pouvez-vous reformuler ou préciser la question ?"
MAX_OPTIONS = 3
RECORDS: tuple[ObjectType, ...] = ("request", "theme", "story")  # what a question offers as itself

# What the PO may be after about the subject, by its type: the angles René's tools answer.
ANGLES: dict[str, tuple[str, ...]] = {
    "module": ("ce qu'en dit la documentation", "les demandes qui le concernent"),
    "request": ("ses retours clients", "sa place dans le plan"),
    "bug": ("ses retours clients", "son tri de sévérité"),
    "theme": ("ses demandes", "ses retours clients"),
    "story": ("son statut", "sa demande d'origine"),
    "account": ("ses retours", "les demandes qu'il porte"),
    "feedback": ("ce qu'il dit", "les demandes qu'il a nourries"),
}
DEFAULT_ANGLES = ("ce qu'en dit la documentation",)
# Another object of the turn, offered as itself: « le bug REQ-264 », « le thème TH-12 ».
NAMED_AS: dict[str, str] = {
    "request": "la demande",
    "bug": "le bug",
    "theme": "le thème",
    "story": "la story",
    "account": "le compte",
    "feedback": "le retour",
}


def is_fallback(text: str) -> bool:
    """Whether an answer is code's fallback (a refused answer: the bench does not count it as answered)."""
    return text.startswith(FALLBACK) or text.startswith(CLARIFY)


def tool_lines(state: AssistantState) -> list[str]:
    """What each tool call of the turn returned, one line each: folded under the question in the chat."""
    lines: list[str] = []
    for m in tool_results(current(state.get("messages", []))):
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        lines.append(summary_line(m.name or "outil", artifact.get("count", 0), {}))
    return lines


def turn_objects(state: AssistantState) -> list[ObjectRef]:
    """The turn's objects, in the order a question names them: what the PO named, then the object on her
    screen, then what the tools read (records only: a list of feedback is not one thing to ask about)."""
    named = [ref_of(r) for r in state.get("named", [])]
    raw = state.get("context")
    page = PageContext.model_validate(raw) if raw else None
    screen = (
        [] if page is None or page.selection is None else [ObjectRef(page.selection.type, page.selection.id)]
    )
    read: list[ObjectRef] = []
    for m in tool_results(current(state.get("messages", []))):
        artifact = m.artifact if isinstance(m.artifact, dict) else {}
        found: Mapping[str, Sequence[int]] = artifact.get("refs", {})
        read += [ObjectRef(kind, i) for kind in RECORDS for i in found.get(kind, ())]
    return list(dict.fromkeys([*named, *screen, *read]))


def _kind(ref: ObjectRef, bugs: frozenset[int]) -> str:
    return "bug" if ref.type == "request" and ref.id in bugs else ref.type


def _about(ref: ObjectRef, label: str | None) -> str:
    """The subject as the question names it: a module by its name; a keyed object by its key and name."""
    if ref.type not in KEYED:
        return label or str(ref.id)
    return f"{ref} ({label})" if label else str(ref)


def _choices(options: Sequence[str]) -> str:
    """« a, b, ou c » / « a ou b »."""
    if len(options) == 1:
        return options[0]
    return f"{', '.join(options[:-1])}{',' if len(options) > 2 else ''} ou {options[-1]}"


def clarifying_question(
    state: AssistantState, bugs: frozenset[int], citable: Mapping[str, Sequence[int]]
) -> Answer:
    """The question code asks when the answer failed twice: about the turn's first object, its angles, then
    the turn's other objects (« le bug REQ-264 »), at most `MAX_OPTIONS`. `bugs`: which requests are bugs;
    `citable`: what the answer may cite (its chips). With no object: « reformulez »."""
    objects = turn_objects(state)
    if not objects:
        return Answer(reponse=REPHRASE, refs=[])
    focus = focus_of(state)
    subject, others = objects[0], objects[1:]
    options = list(ANGLES.get(_kind(subject, bugs), DEFAULT_ANGLES))
    for ref in others:
        if len(options) >= MAX_OPTIONS:
            break
        if (named_as := NAMED_AS.get(_kind(ref, bugs))) is not None:
            options.append(f"{named_as} {ref}")
    options = options[:MAX_OPTIONS]
    text = f"{CLARIFY} à propos de {_about(subject, focus.card(subject).label)} : {_choices(options)} ?"
    refs = [str(r) for r in objects if r.type in REF_TYPES and r.id in citable.get(r.type, ())]
    return Answer(reponse=text, refs=refs[:MAX_REFS])


NO_COMPUTATION = (
    "Je ne fais pas ce calcul : René ne calcule rien lui-même, ses chiffres sont ceux que le code a "
    "calculés. Voici ce que j'ai lu :"
)


def _is_figure(value: object) -> bool:
    """A card's fact that is a figure (a position, a RICE, a count), not a word nor a flag."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def figures_read(state: AssistantState, citable: Mapping[str, Sequence[int]]) -> Answer | None:
    """Code's answer when the PO asked René to compute and the model's answer was refused for a figure no
    data gave (ADR-099): it says René does not compute, then gives the figures code read on the turn's
    objects (their cards in the focus: a position, a RICE, a count), each object linked by its key. None when
    no object of the turn has a figure to give (then the question of `clarifying_question`)."""
    focus = focus_of(state)
    lines: list[str] = []
    shown: list[ObjectRef] = []
    for ref in turn_objects(state):
        card = focus.card(ref)
        figures = [f"{k} {v}" for k, v in card.facts if _is_figure(v)]
        if not figures or ref.type not in REF_TYPES or ref.id not in citable.get(ref.type, ()):
            continue
        lines.append(f"- [{card.label or ref}]({ref}) : {' · '.join(figures)}")
        shown.append(ref)
    if not lines:
        return None
    return Answer(reponse="\n".join([NO_COMPUTATION, *lines]), refs=[str(r) for r in shown][:MAX_REFS])


def fallback_details(state: AssistantState) -> dict[str, Any]:
    """What the chat folds under the question: each tool call's line (empty: no tool ran)."""
    lines = tool_lines(state)
    return {"tools": lines} if lines else {}
