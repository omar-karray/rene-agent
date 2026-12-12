"""Checks the model's answer before the PO reads it (rules 1, 2 and 5).

`check_answer` refuses an answer that cites what no tool showed, links a key to another object, names a
section by words that are not its heading, writes a figure absent from the data, rewrites a drafted story
the PO already sees on its card, or announces a change or a story the turn's tools did not make
(`promises.py`, rev 2). Its reasons are French: the answer call feeds them back for its one retry.
`AnswerCheck` runs it across the two attempts and, on the last one, lets code mend an answer whose only faults
are section links' words (`wording.reword_links`) rather than fall back. Before each check, code removes the
links to objects the turn never read, their words kept (`unlink_unread`, ADR-091): the run says so.
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import cast

from app.assistant.answers.answer import Announced, Answer
from app.assistant.answers.promises import promise_errors
from app.assistant.answers.wording import reword_links, wording_error
from app.assistant.refs import (
    ARTICLE,
    KEYED,
    LINK,
    REF_TYPES,
    SECTION_TYPES,
    TYPE_LABEL,
    ObjectRef,
    ObjectType,
    RefError,
    RefType,
    links,
    parse_ref,
)
from app.core.text_checks import invented_numbers
from app.domain.keys import find_keys

LIST_MARKER = re.compile(r"^\s*\d+[.)]\s+", re.MULTILINE)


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
    """Whether a ref is a module (`module:gantt`). The system prompt names modules this way, so models cite
    them; a module is the answer's subject, not a source, so the check sets it aside rather than refuse it."""
    try:
        parse_ref(raw, MODULE_ONLY)
    except RefError:
        return False
    return True


def _key_errors(label: str, ref: ObjectRef) -> list[str]:
    """The refusals for a link that does not lead where its words say (ADR-072): a key written in its label
    must be its target (« [RUN-744](REQ-264) » is refused)."""
    return [
        f"le lien [{label}]({ref}) écrit {key} mais mène à {ref} : un lien mène à l'objet que son texte "
        f"nomme, écris [{key}]({key})"
        for key in dict.fromkeys(r for _, _, r in _keys_in_text(label))
        if key != ref
    ]


class Refused(ValueError):
    """`check_answer`'s refusal. Its message is every reason, joined, as the retry feeds it back. `worded`
    holds the section links whose only fault is their words (`wording_error`), so the answer node can tell an
    answer code may mend (`wording_only`) from one it may not. `unbacked`: what it announced that the turn did
    not make (`promises.promise_errors`): code's own line answers instead (`fallback.nothing_changed`)."""

    def __init__(
        self,
        reasons: Sequence[str],
        worded: Sequence[tuple[str, ObjectRef]] = (),
        invented: Sequence[str] = (),
        unbacked: Sequence[Announced] = (),
    ) -> None:
        super().__init__(" ; ".join(reasons))
        self.reasons = list(reasons)
        self.worded = list(worded)
        self.invented = list(invented)  # the figures no data gave (a computed one among them, ADR-099)
        self.unbacked = list(unbacked)

    @property
    def wording_only(self) -> bool:
        """Every reason is a section link's wording: no wrong key, no unseen ref, no invented figure."""
        return bool(self.worded) and len(self.reasons) == len(self.worded)


# A user story written out in an answer (ADR-076): its role line or a criterion's « Étant donné ».
STORY_FORM = re.compile(r"\ben\s+tant\s+qu[e']|\b[ée]tant\s+donn[ée]", re.I)
STORY_SHOWN = (
    "la story rédigée s'affiche en entier sous ta réponse, lue par le code : ne la réécris pas (ni « en tant "
    "que », ni ses critères) ; présente-la en une ou deux phrases, par sa clé et sa demande"
)


# The retry's words for a figure no data gave (ADR-099): a model asked to compute writes its result again
# unless told what to write instead.
NO_COMPUTING = (
    "si la PO demande un calcul (multiplier, additionner, un écart, une moyenne), ne le fais pas et n'écris "
    "aucun résultat : donne les chiffres tels que les outils les rendent et dis en une phrase que René ne "
    "calcule pas lui-même"
)


def check_answer(
    answer: Answer,
    seen: Mapping[str, Sequence[int]],
    allowed: set[Decimal],
    sections: Mapping[ObjectRef, Sequence[str]] | None = None,
    *,
    story_shown: bool = False,
    made: Collection[Announced] | None = None,
    carded: bool = False,
) -> Answer:
    """Code's check of an answer (French reasons, fed back for the one retry):
    - every ref, link target and key in the text is in the grammar and was shown by a tool, with its type
      (a module in the refs is set aside: it is the subject, not a source); `seen` is what may be cited
      (`citable`: a wiki or docs section only once a tool of this turn rendered it);
    - a link leads where its words say: the key in its label is its target (`_key_errors`), a section's
      label names that section (`wording_error`; `sections`: its heading and page, from this turn's tool
      data);
    - every figure, once the links, keys and list markers are taken out, is among `allowed`;
    - `story_shown` (a story drafted this turn, its card shown by code): the answer introduces it and never
      writes it out (`STORY_FORM`), so the PO approves the text they read on the card (ADR-076);
    - `made` (what the turn's tools made, `promises.changes_made`; None: not checked, for a caller with no
      turn): the answer announces nothing beyond it, and writes no story when none was drafted (rev 2);
    - `carded` (the turn's tools made a card, its sentence written by code): the answer neither denies it nor
      offers it again (`promises.DENIED`, René logic 1).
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
        if (wrong := wording_error(label, ref, sections or {})) is not None:
            errors.append(wrong)
            worded.append((label, ref))
    # A number the tools returned under another type: the reason names the key to write, because a bare
    # « cite avec leur type » does not get models to fix the type.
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
            f"calcule pas, et écris les références seulement par leur clé ; {NO_COMPUTING}"
        )
    if story_shown and STORY_FORM.search(answer.reponse):
        errors.append(STORY_SHOWN)
    promised, unbacked = ([], []) if made is None else promise_errors(answer, made, carded=carded)
    errors += promised
    if errors:
        raise Refused(errors, worded, invented, unbacked)
    return answer.model_copy(update={"refs": [str(r) for r in dict.fromkeys(cited)]})


def unlink_unread(answer: Answer, seen: Mapping[str, Sequence[int]]) -> tuple[Answer, list[str]]:
    """The answer without its links to objects the turn never read (ADR-091, owner rule B): the link goes,
    its words stay plain text, and so does a cited ref no tool showed. A model's link to a key it remembered
    or guessed is not a fact of the answer: dropping it lets the rest pass the check rather than fail the
    turn. Module refs are left to the check (a subject, set aside there); a target outside the grammar too
    (refused with the grammar). Returns the answer and the keys dropped, in order."""
    dropped: list[str] = []

    def unread(raw: str) -> ObjectRef | None:
        try:
            ref = parse_ref(raw, REF_TYPES)
        except RefError:
            return None
        return None if ref.id in seen.get(ref.type, ()) else ref

    def plain(match: re.Match[str]) -> str:
        ref = unread(match.group(2))
        if ref is None:
            return match.group(0)
        dropped.append(str(ref))
        return match.group(1)

    text = LINK.sub(plain, answer.reponse)
    kept = []
    for raw in answer.refs:
        if (ref := None if _is_module(raw) else unread(raw)) is not None:
            dropped.append(str(ref))
        else:
            kept.append(raw)
    if not dropped:
        return answer, []
    return answer.model_copy(update={"reponse": text, "refs": kept}), list(dict.fromkeys(dropped))


@dataclass
class AnswerCheck:
    """`check_answer` across the answer's two attempts (ADR-079), as the answer node's `check`.

    The first attempt is refused with every reason, so the model gets the chance to fix its own words. On the
    last attempt (`last`: the node sets it when the stream reports the first was refused), an answer whose
    only faults are section links worded unlike their section is mended by code (`reword_links`) instead of
    being replaced by the fallback: its figures, keys and sections are checked and right, only a link's words
    miss the section's heading. The mended answer passes the same check again, or the refusal stands.
    `reworded`: the links code mended, for the turn's run row."""

    seen: Mapping[str, Sequence[int]]
    allowed: set[Decimal]
    sections: Mapping[ObjectRef, Sequence[str]]
    story_shown: bool = False
    made: Collection[Announced] | None = None  # what the turn's tools made (`promises.changes_made`)
    carded: bool = False  # the turn's tools made a card whose sentence code wrote (René logic 1)
    last: bool = False
    reworded: list[str] = field(default_factory=list)
    dropped: list[str] = field(
        default_factory=list
    )  # the links to unread refs code removed (`unlink_unread`)
    refused: Refused | None = None  # the last refusal: what code's own answer reads when both fail (ADR-099)

    def _check(self, answer: Answer) -> Answer:
        """`check_answer` with this turn's evidence."""
        return check_answer(
            answer,
            self.seen,
            self.allowed,
            self.sections,
            story_shown=self.story_shown,
            made=self.made,
            carded=self.carded,
        )

    def __call__(self, answer: Answer) -> Answer:
        answer, self.dropped = unlink_unread(answer, self.seen)
        try:
            return self._check(answer)
        except Refused as refused:
            self.refused = refused
            if not (self.last and refused.wording_only):
                raise
            text = reword_links(answer.reponse, refused.worded, self.sections)
            try:
                checked = self._check(answer.model_copy(update={"reponse": text}))
            except Refused:
                raise refused from None
            self.reworded = list(dict.fromkeys(str(ref) for _, ref in refused.worded))
            return checked
