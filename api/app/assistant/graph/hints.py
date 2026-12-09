"""What code reads in the PO's own message before any model call, said as trusted notes (ADR-099).

Three kinds of question a small model misroutes, read by code from her words only (never from a tool's data,
rule 11), each said as one line of `<contexte_ecran>`, the block both model calls read beside her message:

- **a what-if** (« si l'effort de REQ-<n> tombait à 2 points, passerait-elle… ? », « et si … passait en
  Must ? »): `simulate_ranking` computes it; said only when that tool is bound this turn;
- **a computation** (« multiplié par deux », « additionne », « la moyenne de… »): René computes nothing
  (rule 1); the answer gives the figures read. Code's own fallback reads the same flag (`asks_to_compute`):
  an answer refused for a computed figure ends with the figures read, not a vague question;
- **René's own documentation** (« d'après ta doc », « comment tu as documenté… »): the docs search, not
  Cadenza's wiki; not said when the message also names the wiki (then both are meant).

The same rules are the router's fast path (TC.36, ADR-106, `graph/read_intent.py`): when exactly one of them
reads the message, code knows the intent and no model reads it (`code_intent`); for a what-if, code also reads
the one change it supposes when her words leave no doubt (`supposed_change`), else the model fills it.

Pure: no I/O, no model.
"""

import re
from collections.abc import Collection, Sequence
from typing import Any, Literal

from app.assistant.memory.focus import TYPOGRAPHIC_APOSTROPHE
from app.assistant.refs import fold

# A plan word: what a what-if changes or asks about (folded).
_PLAN_WORD = re.compile(
    r"\b(?:effort|impact|must|should|could|won'?t|moscow|points?|horizon|sprints?|lentille|categorie|"
    r"confiance|portee|ligne\s+de\s+coupe)\b"
)
# « et si … », or « si / s'il » followed in its clause by a verb in the imperfect or the conditional
# (« tombait », « passait », « était »): a supposition, not « dis-moi si REQ-<n> est … ».
_SUPPOSING = re.compile(r"\bet\s+si\b|\bs(?:i\s|'ils?\b)[^?.!;]*?\b\w+(?:ait|aient)\b")
# « s'il te plaît » / « s'il vous plaît »: politeness, not a supposition (« plait » reads as an imperfect).
_PLEASE = re.compile(r"\bs'il\s+(?:te|vous)\s+plait\b")
_SIMULATE = re.compile(r"\bque\s+changerai(?:t|ent)\b|\bsimul\w*")

# A computation the PO asks René to do (folded): never « comment est calculé le RICE ? » (the method), nor
# « en double » (a bug's words).
_COMPUTE = re.compile(
    r"\bmultipli\w*|\bdivise[rsz]?\s+par\b|\bfois\s+(?:deux|trois|quatre|cinq|dix|cent|\d)"
    r"|\b(?:le|au)\s+double\b|\bdoubler\b|\bla\s+moitie\b|\badditionn\w*|\bfais\s+la\s+somme\b"
    r"|\bla\s+somme\s+d[eu]s?\b|\bla\s+moyenne\b|\bsoustra\w*|\becart\s+entre\b"
)

# René's own documentation, as the PO names it to him (folded): « ta doc », « votre documentation »,
# « tes docs », « comment tu as documenté », « as-tu documenté ».
_OWN_DOCS = re.compile(
    r"\b(?:ta|votre)\s+(?:propre\s+)?doc(?:umentation)?s?\b|\b(?:tes|vos)\s+(?:propres\s+)?docs?\b"
    r"|\b(?:tu\s+as|as-tu|vous\s+avez|avez-vous)\s+(?:\w+\s+)?documente"
)
_WIKI = re.compile(r"\bwiki\b")

WHAT_IF_NOTE = (
    "message de la PO : une question « et si … ? » sur le plan ; simulate_ranking la simule, rien n'est "
    "enregistré"
)
COMPUTE_NOTE = (
    "message de la PO : une demande de calcul ; René ne calcule rien lui-même : il donne les chiffres "
    "que les outils rendent, tels quels, et dit que le code ne fait pas ce calcul pour lui"
)
OWN_DOCS_NOTE = (
    "message de la PO : « ta doc » est ta propre documentation, celle de René ({docs}), pas le wiki de "
    "Cadenza"
)


def _folded(question: str) -> str:
    """The message folded, its typographic apostrophes made plain (a phone types « s'il » with U+2019)."""
    return fold(question).replace(TYPOGRAPHIC_APOSTROPHE, "'")


def asks_what_if(question: str) -> bool:
    """Whether the PO supposes a change to the plan (« si l'effort tombait à 2 points… »)."""
    text = _PLEASE.sub(" ", _folded(question))
    return _SIMULATE.search(text) is not None or (
        _SUPPOSING.search(text) is not None and _PLAN_WORD.search(text) is not None
    )


def asks_to_compute(question: str) -> bool:
    """Whether the PO asks René to compute a figure (« multiplié par deux », « la moyenne de… »)."""
    return _COMPUTE.search(_folded(question)) is not None


def asks_own_docs(question: str) -> bool:
    """Whether the PO names René's own documentation and not Cadenza's wiki."""
    text = _folded(question)
    return _OWN_DOCS.search(text) is not None and _WIKI.search(text) is None


def turn_hints(question: str, bound: Collection[str], docs_search: str) -> list[str]:
    """The notes code adds to the turn's screen block for the PO's message: a what-if (only when
    `simulate_ranking` is among the `bound` tools), a computation, her naming René's docs (`docs_search`: the
    bound set's docs search, `search(scope=docs)` or `search_docs`)."""
    notes = []
    if "simulate_ranking" in bound and asks_what_if(question):
        notes.append(WHAT_IF_NOTE)
    if asks_to_compute(question):
        notes.append(COMPUTE_NOTE)
    if asks_own_docs(question):
        notes.append(OWN_DOCS_NOTE.format(docs=docs_search))
    return notes


# ── The router's fast path (TC.36, ADR-106) ─────────────────────────────────────────────────────────

CodeIntent = Literal["what_if", "docs", "question"]

# One lever of the plan in her words (folded): a MoSCoW category, an Effort in points, a horizon in sprints.
_MOSCOW = re.compile(r"\b(must|should|could|won'?t)\b")
_POINTS = re.compile(r"\b(\d{1,3}(?:[.,]\d)?)\s*(?:points?|pts?)\b")
_SPRINTS = re.compile(r"\b(\d{1,2})\s*sprints?\b")
# A value relative to today's (« baissait de 2 points », « 3 points de moins », « 2 sprints de plus »): code
# reads only an absolute value, never computes one from the current (rule 1); the model's read leaves it out.
_RELATIVE = re.compile(
    r"\b(?:baiss|augment|diminu|redui|reduit|grimp|mont|descend|gagn|perd)\w*\s+(?:de\s+)?\d"
    r"|\b\d{1,3}(?:[.,]\d)?\s*(?:points?|pts?|sprints?)\s+(?:de\s+|en\s+)?(?:moins|plus)\b"
)


def code_intent(question: str) -> CodeIntent | None:
    """The intent code reads in her words alone, when exactly one of its rules does: a what-if, René's own
    docs, or a computation (a `question`: René gives the figures read, ADR-099). None: no rule, or two of
    them (the model reads it)."""
    rules: tuple[tuple[CodeIntent, bool], ...] = (
        ("what_if", asks_what_if(question)),
        ("docs", asks_own_docs(question)),
        ("question", asks_to_compute(question)),
    )
    read = [kind for kind, said in rules if said]
    return read[0] if len(read) == 1 else None


def supposed_change(question: str, requests: Sequence[int]) -> dict[str, Any] | None:
    """A what-if's arguments in `simulate_ranking`'s shape, when her words say exactly one lever, once: a
    MoSCoW category or an Effort in points for the one request she designated (`requests`, settled by code),
    or a horizon in sprints alone. None when anything is left to read (two requests, two values, an Impact
    level or a lens in words, a value relative to today's): the model fills it."""
    text = _folded(question)
    if _RELATIVE.search(text):
        return None
    moscow, points, sprints = (p.findall(text) for p in (_MOSCOW, _POINTS, _SPRINTS))
    if len(moscow) + len(points) + len(sprints) != 1:
        return None
    if sprints:
        return {"changes": [], "horizon_sprints": int(sprints[0])}
    if len(requests) != 1:
        return None
    change: dict[str, Any] = {"request": f"REQ-{requests[0]}"}
    if moscow:
        change["moscow"] = moscow[0].replace("'", "")
    else:
        change["effort_points"] = float(points[0].replace(",", "."))
    return {"changes": [change]}
