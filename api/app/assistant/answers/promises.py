"""René never says he did what no tool did (rev 2 rule 3, ADR-112): the answer's announced changes, checked by
code against what the turn's tools made.

The answer call returns `changes_announced` (`answer.Answer`): « proposition » when its text says René
proposed a change (or the PO's typed « oui » applied one), « story » when it says he drafted a story. Code
reads what the turn really made from its own records, never from the answer's words (plan §10): the tool
chips of this turn (a `proposal_id`, a `story_id`) and the state's `proposed` / `drafted` flags, which the
tools set (`graph/tool_call.py`). A kind announced that no record backs is refused, with its reason fed back
for the one retry. So is a story written out as chat text when no story was drafted this turn (thread
3921ae00): a story lives on its card, drafted by the tool; with one drafted, `check.STORY_SHOWN` already keeps
the answer from rewriting it. When the last attempt is still refused for an unbacked kind, the PO reads
code's line instead of the model's (`fallback.nothing_changed`).

Pure: no I/O, no model.
"""

import re
from collections.abc import Collection, Mapping
from typing import Any

from app.assistant.answers.answer import ANNOUNCED, Announced, Answer

# A user story's shape in an answer's text: its role line (« en tant que …, je veux … ») or a criterion
# (« étant donné … alors … »). Narrower than `check.STORY_FORM`, which refuses any « en tant que » once a
# drafted story is on screen: with no story drafted, « en tant que bug » is an ordinary phrase.
STORY_SHAPE = re.compile(
    r"\ben\s+tant\s+qu[e']\s*[^.\n]{1,120}?\bje\s+(?:veux|voudrais|souhaite|dois|peux)\b"
    r"|\b[ée]tant\s+donn[ée]e?s?\b.{1,300}?\balors\b",
    re.IGNORECASE | re.DOTALL,
)

UNBACKED: dict[Announced, str] = {
    "proposition": (
        "tu annonces une proposition de changement, mais aucun outil n'en a fait dans ce message : rien n'a "
        "changé ; retire « proposition » de changes_announced, dis à la PO que tu n'as encore rien changé et "
        "demande-lui si elle souhaite que tu le proposes"
    ),
    "story": (
        "tu annonces une story, mais aucune n'a été rédigée dans ce message ; retire « story » de "
        "changes_announced, dis à la PO que tu ne l'as pas encore rédigée et demande-lui si elle le souhaite"
    ),
}
STORY_WRITTEN = (
    "aucune story n'a été rédigée dans ce message : n'écris pas de story dans ta réponse (ni « en tant que … "
    "je veux … », ni critères « étant donné … alors … ») ; une story s'écrit seulement par l'outil de "
    "rédaction, sur sa carte ; dis que tu ne l'as pas encore rédigée et demande à la PO si elle le souhaite"
)


def changes_made(state: Mapping[str, Any]) -> frozenset[Announced]:
    """What this turn's tools made, from code's records: a proposal (written by a proposal tool, or decided by
    the PO's typed « oui »), a story drafted (or a waiting draft shown again). A refused call made nothing."""
    turn = state.get("turn")
    chips = [
        e
        for e in state.get("entries", [])
        if e.get("kind") == "tool" and e.get("turn") == turn and e.get("error") is None
    ]
    made: list[Announced] = []
    if state.get("proposed") or any(c.get("proposal_id") is not None for c in chips):
        made.append("proposition")
    if state.get("drafted") or any(c.get("story_id") is not None for c in chips):
        made.append("story")
    return frozenset(made)


def promise_errors(answer: Answer, made: Collection[Announced]) -> tuple[list[str], list[Announced]]:
    """The refusals for an answer that announces what the turn did not make (French, fed back for the retry),
    and those kinds, in `ANNOUNCED`'s order: a kind in `changes_announced` no record backs; a story written
    out with none drafted."""
    unbacked = [kind for kind in ANNOUNCED if kind in answer.changes_announced and kind not in made]
    reasons = [UNBACKED[kind] for kind in unbacked]
    if "story" not in made and STORY_SHAPE.search(answer.reponse):
        reasons.append(STORY_WRITTEN)
        if "story" not in unbacked:
            unbacked.append("story")
    return reasons, unbacked
