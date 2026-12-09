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

Pure: no I/O, no model.
"""

import re
from collections.abc import Collection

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
    text = _folded(question)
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
