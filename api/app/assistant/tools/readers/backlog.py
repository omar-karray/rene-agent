"""The Plane backlog as René reads it: `get_object`'s `backlog` fetcher, `search_backlog`, Plane's keys.

Both read what the Flux page reads, so the chat cannot disagree with it: the backlog snapshot (Plane, cached a
minute, `app/backlog_snapshot.py`) joined with the feedback behind each work item (`BacklogIndex`,
`app/backlog_links.py`: the backlog check's match, a pushed story, the comments under it, its intake origin).
No model, no Plane write. The seeded project holds a few dozen items, so the search is an accent-folded word
match in memory, with no retrieval stack.

- `get_object("CAD-17")` (`fetch_backlog`): `{ref, type, label, description ≤ 600, state, by_rene, story_ref,
  requests, feedback_count, quotes ≤ 3}`, `ref` being Plane's own key (CAD-17), the one a `[CAD-17](CAD-17)`
  link carries (ADR-060).
- `search_backlog(query, state?, by_rene?, limit ≤ 8)`: `{total, count, items: [{ref, type, label, state,
  by_rene, requests, feedback_count}]}`, the items whose title (twice the weight) or description hold the
  query's words, or whose reference it writes; no word: every item, as Flux orders them (the most feedback
  first). `by_rene` answers « qu'est-ce que René a créé dans Plane ? ». Every result also carries
  `stories_a_valider` (ADR-076): René's drafts waiting for the PO's approval, not in Plane yet, with their
  true total, so « what waits for approval » is never read from the work items alone.
- `feedback_in_plane(env, feedback)` (ADR-076): the work items a feedback leads to (Flux's own join,
  `BacklogIndex.refs_of`), each with its key, its state and the link it comes through, so a feedback's object
  says plainly whether it is in Plane (an accepted intake ticket included).
- `backlog_known(project, snapshot)`: the project's key and the seed's external ids (BL-11 → its sequence
  id), read from the snapshot: `resolve` turns « BL-11 » into `backlog:N` only from data, never by a guess.

Security (rule 11, ARCHITECTURE §12):
- A work item is text written by anyone with access to Plane: every text goes through `model_text` (defused,
  capped) inside `<donnees_outil>`, and both tools count as reading customer text (`customer_text=True`: after
  them, no id they showed may pick a `draft_story` target).
- An accepted intake ticket is a customer's message: its feedback is found by its intake id (`source_ref`,
  the `intake` link of `BacklogIndex`). If that feedback is flagged (`suspicious_instruction`), the item's
  title and text are withheld (`title: null`, `signale: true`); if René has not ingested it yet, they are
  withheld too (unchecked). Its description is never shown: it is the customer's whole message, sender line
  and signature included; its words come only as `texte_client`, the extraction's key quote, as for any
  feedback.
- No author, no contact: an e-mail address left in a description is replaced (`[e-mail retiré]`), and the
  output never carries a sender (an offline test scans for `@`, `contacts`, `author`, `email`).

Plane down: a French `ToolError` the model reads (« le backlog Plane est injoignable… »), never a failed turn.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.assistant.refs import Known, ObjectRef, Refs, fold
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import amount, keyed
from app.assistant.tools.text import customer_text, model_text
from app.backlog_links import BacklogIndex, Via
from app.backlog_routes import story_id
from app.backlog_snapshot import BacklogSnapshot, PlaneItem, PlaneUnavailable
from app.feedback_routes import FeedbackRow
from app.graphs.stories_store import StoryRow

DESCRIPTION_CHARS = 600
TITLE_CHARS = 120
MAX_QUOTES = 3
MAX_ITEMS = 8
BACKLOG_WAIT_S = 10.0  # a tool's patience with a cold snapshot (about thirty Plane calls); a warm one: none
TITLE_WEIGHT = 2  # a word in the title counts twice a word in the description
REF_WEIGHT = 100  # the query writes the item's reference: first, whatever the words

UNREACHABLE = (
    "le backlog Plane est injoignable pour le moment : réponds sans lui et dis-le à la PO, elle pourra "
    "réessayer dans un instant"
)
FLAGGED_ITEM = "ticket client retenu : consigne adressée à une IA (signalé) ; la PO le lit dans Plane"
UNCHECKED_ITEM = "ticket client pas encore lu par René : texte retenu ; la PO le lit dans Plane"
NOTHING_FOUND = "aucun élément du backlog ne contient ces mots : essaie d'autres mots, ou sans filtre"
MAX_AWAITING = 8
AWAITING_NOTE = (
    "les stories rédigées par René en attente de validation par la PO : pas encore dans Plane (elles y "
    "partent seulement quand elle les valide) ; total : toutes, items : les plus récentes ; une story se lit "
    "avec get_object et sa clé US-<n>"
)
# How a feedback leads to a work item (`backlog_links.Via`), in the PO's words.
VIA_WORDS: dict[Via, str] = {
    "intake": "ce retour est le ticket de l'intake Plane accepté comme cet élément",
    "comment": "ce retour est un commentaire client sous cet élément",
    "request": "sa demande est rapprochée de cet élément par le contrôle du backlog",
    "story": "une story de sa demande a été envoyée dans Plane comme cet élément",
}
IN_PLANE = "les éléments du backlog Plane auxquels ce retour mène, avec leur état et le lien qui y mène"
NOT_IN_PLANE = "aucun élément du backlog Plane ne mène à ce retour"
INTAKE_PENDING = (
    "arrivé par l'intake de Plane, mais aucun élément du backlog ne lui correspond : ticket pas encore "
    "accepté dans le backlog"
)
PLANE_UNKNOWN = "le backlog Plane est injoignable pour le moment : on ne sait pas si ce retour y est"

StateGroup = Literal["backlog", "unstarted", "started", "completed", "cancelled"]

_SEED_KEY = re.compile(r"BL-(\d{1,9})")  # the seed's key, Plane's `external_id` (seed/world/backlog.yaml)
_EMAIL = re.compile(r"[^\s<>()\[\]]+@[^\s<>()\[\]]+")
_WORD = re.compile(r"[a-z0-9]+")
_KEY = re.compile(r"\b[a-z][a-z0-9]*-\d+\b")  # « cad-17 », « bl-11 » in folded text: a key, not words
# Words that name no subject: articles, prepositions, and the backlog's own vocabulary (« un élément du
# backlog sur l'export PDF » searches « export PDF »).
_STOPWORDS = (
    "au aux avec ce ces dans de des du elle en est et il ils la le les leur on ou par pas pour qu "
    "que qui sa se ses son sur un une deja existe element elements item items ticket tickets backlog "
    "plane the of to and for"
)
STOPWORDS = frozenset(_STOPWORDS.split())


# ── What code knows for the resolver ────────────────────────────────────────────────────────────────


def backlog_known(project: str, snapshot: BacklogSnapshot | None) -> Known:
    """Plane's project key, and the seed's external ids (BL-11) with the sequence id each one has in this
    project: read from the snapshot, never guessed (none without it)."""
    external: dict[int, int] = {}
    for item in snapshot.items if snapshot is not None else ():
        if item.external_id and (key := _SEED_KEY.fullmatch(item.external_id)):
            external[int(key.group(1))] = item.sequence_id
    return Known(project=project, external=external)


# ── Reading the backlog ─────────────────────────────────────────────────────────────────────────────


async def _backlog(env: ToolEnv) -> tuple[BacklogIndex, BacklogSnapshot]:
    """The backlog index and its snapshot; Plane unreachable is a refusal the model reads."""
    try:
        index = await env.data.backlog()
    except PlaneUnavailable as e:
        raise ToolError(UNREACHABLE) from e
    if index is None or index.snapshot is None:
        raise ToolError(UNREACHABLE)
    return index, index.snapshot


@dataclass(frozen=True)
class _Origin:
    """Where a work item's words come from: a customer's intake ticket or not, and whether they are shown."""

    intake: bool  # it arrived as a customer's intake ticket
    feedback_id: int | None = None  # that ticket as René ingested it
    flagged: bool = False  # its feedback carries an instruction to an AI
    unchecked: bool = False  # not ingested yet: nobody looked for an instruction in it

    @property
    def withheld(self) -> bool:
        """Its words are not shown: flagged, or not checked yet."""
        return self.flagged or self.unchecked


def _intake_items(snapshot: BacklogSnapshot) -> frozenset[str]:
    """The work items that arrived as accepted intake tickets."""
    return frozenset(snapshot.intake.values())


def _origin(
    item: PlaneItem, index: BacklogIndex, intake: frozenset[str], rows: Mapping[int, FeedbackRow]
) -> _Origin:
    """An intake ticket's feedback, found by its intake id (`BacklogIndex`'s `intake` link): flagged or not,
    and unchecked when René has not ingested it."""
    if item.id not in intake:
        return _Origin(intake=False)
    ids = index.feedback_via(item.id, "intake")
    if not ids or any(i not in rows for i in ids):
        return _Origin(intake=True, feedback_id=ids[0] if ids else None, unchecked=True)
    return _Origin(intake=True, feedback_id=ids[0], flagged=any(rows[i].suspicious for i in ids))


async def _rows(env: ToolEnv, ids: Iterable[int]) -> dict[int, FeedbackRow]:
    """The feedback rows of `ids`, by id."""
    wanted = sorted(set(ids))
    return {r.id: r for r in await env.data.feedback(wanted)} if wanted else {}


def _plain(text: str) -> str:
    """A work item's text as a model may read it: no e-mail address, whoever wrote it."""
    return _EMAIL.sub("[e-mail retiré]", text)


def _withheld(origin: _Origin) -> dict[str, Any]:
    """What a withheld item shows instead of its words: flagged or unchecked, and why."""
    if origin.flagged:
        return {"signale": True, "note": FLAGGED_ITEM}
    return {"signale": False, "note": UNCHECKED_ITEM}


def _requests(item: PlaneItem, index: BacklogIndex, detailed: bool) -> list[dict[str, Any]]:
    """The requests tied to the item (the backlog check's match, a pushed story); `detailed`: with the check's
    verdict and the story."""
    return [
        keyed("request", r.id, model_text(r.title, TITLE_CHARS))
        | ({"kind": r.kind, "verdict": r.verdict, "story_ref": _story_ref(r.story_id)} if detailed else {})
        for r in index.requests_on(item.id)
    ]


def _story_ref(story: int | None) -> str | None:
    """A story's key (US-7), or None."""
    return None if story is None else str(ObjectRef("story", story))


def seed_key(item: PlaneItem) -> str | None:
    """A seeded item's seed key (BL-07, Plane's `external_id`); None for any other item (one René pushed is
    `story-7`, an intake ticket has none)."""
    return item.external_id if item.external_id and _SEED_KEY.fullmatch(item.external_id) else None


def _row(item: PlaneItem, index: BacklogIndex, origin: _Origin, *, detailed: bool = False) -> dict[str, Any]:
    """A work item as `search_backlog` lists it, named by Plane's own key (CAD-17) and, a seeded one, by its
    seed key too (`aussi_nomme`: BL-07, the name the PO may write); `detailed`: the head of `get_object`'s
    view."""
    also = seed_key(item)
    row: dict[str, Any] = {
        "ref": item.ref,
        "type": "backlog",
        "label": None if origin.withheld else model_text(_plain(item.title), TITLE_CHARS),
        **({"aussi_nomme": also} if also else {}),
        "state": item.state,
        "state_group": item.group,
        "by_rene": story_id(item) is not None,
        "requests": _requests(item, index, detailed),
        "feedback_count": len(index.feedback_of(item.id)),
    }
    return {**row, **_withheld(origin)} if origin.withheld else row


def _links(env: ToolEnv, items: Iterable[PlaneItem]) -> dict[str, str]:
    """The pages the chips open (`backlog:17` → the item in Plane): for the PO's screen, not the model."""
    return {f"backlog:{i.sequence_id}": env.data.work_item_url(i.ref) for i in items}


# ── get_object("CAD-17") ────────────────────────────────────────────────────────────────────────────


async def fetch_backlog(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """The work item of sequence id `ref.id`, as Flux reads it, with the requests and feedback behind it; an
    intake ticket's words only as its feedback's key quote, none when flagged or unread."""
    assert isinstance(ref.id, int)  # `parse_ref` gives a backlog item its sequence id
    index, snapshot = await _backlog(env)
    item = next((i for i in snapshot.items if i.sequence_id == ref.id), None)
    if item is None:
        raise ToolError(
            f"{snapshot.project}-{ref.id} n'existe pas dans le backlog : cherche avec search_backlog"
        )
    behind = sorted(index.feedback_of(item.id))
    rows = await _rows(env, behind)
    origin = _origin(item, index, _intake_items(snapshot), rows)
    quoted = [
        i
        for i in behind
        if i in rows and i != origin.feedback_id and rows[i].key_quote and not rows[i].suspicious
    ][:MAX_QUOTES]
    quotes = [{**keyed("feedback", i, None), **customer_text(rows[i].key_quote, False)} for i in quoted]
    story = story_id(item)
    requests = [r.id for r in index.requests_on(item.id)]
    data: dict[str, Any] = {
        **_row(item, index, origin, detailed=True),
        "story_ref": _story_ref(story),
        "origine": "intake" if origin.intake else "rene" if story is not None else "equipe",
        # An intake ticket's description is the customer's whole message (sender line included): never shown.
        "description": None
        if origin.intake or not item.description
        else model_text(_plain(item.description), DESCRIPTION_CHARS),
        "quotes": quotes,
        # the total behind it and the sample shown, in one place
        "taille": f"{amount(len(behind), 'retour', 'retours')} derrière cet élément ; "
        + amount(len(quotes), "citation montrée", "citations montrées"),
    }
    if origin.intake:
        data["intake_feedback_ref"] = (
            None if origin.feedback_id is None else str(ObjectRef("feedback", origin.feedback_id))
        )
        if not origin.withheld and origin.feedback_id is not None:
            data.update(customer_text(rows[origin.feedback_id].key_quote, False))
    refs = merge_refs(
        {"backlog": [item.sequence_id]},
        {"request": requests},
        {"feedback": [*quoted, *([origin.feedback_id] if origin.feedback_id else [])]},
        {"story": [story] if story is not None else []},
    )
    return ToolResult(data=data, refs=refs, count=1, links=_links(env, [item]))


# ── search_backlog ──────────────────────────────────────────────────────────────────────────────────


class SearchBacklogArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        "",
        max_length=200,
        description="les mots du sujet, en français (« export PDF », « récurrence »), ou une référence "
        "CAD-<n> ; vide : tout le backlog",
    )
    state: StateGroup | None = Field(
        None,
        description="seulement cet état : backlog, unstarted (à faire), started (en cours), completed "
        "(terminé), cancelled (annulé)",
    )
    by_rene: bool | None = Field(
        None, description="true : seulement les éléments que René a créés (stories validées par la PO)"
    )
    limit: int = Field(MAX_ITEMS, description="nombre d'éléments, 8 au plus")

    @field_validator("limit")
    @classmethod
    def _cap(cls, value: int) -> int:
        return max(1, min(value, MAX_ITEMS))


def words(text: str) -> list[str]:
    """The words of a text that may name a subject: folded (accents, case), no key (« CAD-12 » is not the
    words « cad » and « 12 »), no stopword, no single letter."""
    return [w for w in _WORD.findall(_KEY.sub(" ", fold(text))) if len(w) > 1 and w not in STOPWORDS]


def _hits(word: str, words_of: Iterable[str]) -> bool:
    """`export` finds « exporter », `exports` finds « export »: a shared stem of four letters or more."""
    return any(
        w == word or (len(word) >= 4 and w.startswith(word)) or (len(w) >= 4 and word.startswith(w))
        for w in words_of
    )


def _names(query: str, item: PlaneItem) -> bool:
    """The query writes this item's reference (CAD-17) or its seed key (BL-11)."""
    keys = [item.ref, *([item.external_id] if item.external_id else [])]
    folded = fold(query)
    return any(re.search(rf"(?<![\w-]){re.escape(fold(k))}(?![\w-])", folded) for k in keys)


def word_score(query: str, title: str, text: str) -> int:
    """Each query word found in the title (`TITLE_WEIGHT`) or the text (1), stems shared (code, rule 1)."""
    in_title, in_text = words(title), words(text)
    return sum(
        TITLE_WEIGHT if _hits(word, in_title) else 1 if _hits(word, in_text) else 0
        for word in dict.fromkeys(words(query))
    )


def relevance(query: str, item: PlaneItem, shown: bool) -> int:
    """How well an item answers the query (code, rule 1): its reference written, then each query word found
    in its title (`TITLE_WEIGHT`) or its description (1). A withheld item is found by its reference only."""
    score = REF_WEIGHT if _names(query, item) else 0
    return score + (word_score(query, item.title, item.description) if shown else 0)


def ranked(
    query: str,
    items: Iterable[PlaneItem],
    *,
    feedback: Mapping[str, int],
    withheld: frozenset[str] = frozenset(),
) -> list[PlaneItem]:
    """The items the query finds, best first, then the most feedback, then the oldest; a query of no word:
    every item, as Flux orders them (the most feedback first)."""
    pool = list(items)
    if not words(query) and not any(_names(query, i) for i in pool):
        return sorted(pool, key=lambda i: (-feedback.get(i.id, 0), i.sequence_id))
    scores = {i.id: relevance(query, i, i.id not in withheld) for i in pool}
    found = [i for i in pool if scores[i.id] > 0]
    return sorted(found, key=lambda i: (-scores[i.id], -feedback.get(i.id, 0), i.sequence_id))


@dataclass(frozen=True)
class BacklogFound:
    """Every work item a query finds, best first (`ranked`), each with the row a list shows of it."""

    index: BacklogIndex
    items: list[PlaneItem]
    rows: list[dict[str, Any]]

    def refs(self, start: int, stop: int) -> Refs:
        """What the rows `start:stop` show: the items and the requests tied to them."""
        shown = self.items[start:stop]
        return merge_refs(
            {"backlog": [i.sequence_id for i in shown]},
            {"request": [r.id for i in shown for r in self.index.requests_on(i.id)]},
        )

    def links(self, env: ToolEnv, start: int, stop: int) -> dict[str, str]:
        """The chips' pages for the rows `start:stop`."""
        return _links(env, self.items[start:stop])


async def find_backlog(
    env: ToolEnv, query: str, state: StateGroup | None = None, by_rene: bool | None = None
) -> BacklogFound:
    """The items `search_backlog` finds, all of them (v2's `list_items` pages through them)."""
    index, snapshot = await _backlog(env)
    intake = _intake_items(snapshot)
    intake_ids = {i.id: index.feedback_via(i.id, "intake") for i in snapshot.items if i.id in intake}
    rows = await _rows(env, (f for ids in intake_ids.values() for f in ids))
    origins = {i.id: _origin(i, index, intake, rows) for i in snapshot.items}
    pool = [
        i
        for i in snapshot.items
        if (state is None or i.group == state) and (by_rene is None or (story_id(i) is not None) == by_rene)
    ]
    feedback = {i.id: len(index.feedback_of(i.id)) for i in pool}
    withheld = frozenset(i for i, o in origins.items() if o.withheld)
    found = ranked(query, pool, feedback=feedback, withheld=withheld)
    return BacklogFound(index, found, [_row(i, index, origins[i.id]) for i in found])


async def search_backlog(args: SearchBacklogArgs, env: ToolEnv) -> ToolResult:
    """The `search_backlog` tool: the first `limit` items found, and the drafts awaiting approval."""
    found = await find_backlog(env, args.query, args.state, args.by_rene)
    items = found.rows[: args.limit]
    data: dict[str, Any] = {"total": len(found.items), "count": len(items), "items": items}
    if not found.items:
        data["note"] = NOTHING_FOUND
    drafts = await env.data.stories("draft")
    data["stories_a_valider"] = awaiting(drafts)
    refs = merge_refs(found.refs(0, args.limit), {"story": [s.id for s in drafts[:MAX_AWAITING]]})
    return ToolResult(data=data, refs=refs, count=len(items), links=found.links(env, 0, args.limit))


def awaiting(drafts: Sequence[StoryRow]) -> dict[str, Any]:
    """The drafts that wait for the PO (the Stories page's « draft », newest first): their total, the newest
    `MAX_AWAITING` by key, what they are. The total is the list's length, never the rows shown (rule 1)."""
    shown = drafts[:MAX_AWAITING]
    return {
        "total": len(drafts),
        "count": len(shown),
        "items": [
            {
                **keyed("story", s.id, model_text(s.title, TITLE_CHARS)),
                "request_ref": str(ObjectRef("request", s.request_id)),
                "points": s.points,
            }
            for s in shown
        ],
        "note": AWAITING_NOTE,
    }


# ── A feedback's work items (its object) ────────────────────────────────────────────────────────────


async def feedback_in_plane(
    env: ToolEnv, feedback: FeedbackRow
) -> tuple[dict[str, Any], Refs, dict[str, str]]:
    """Whether a feedback is in Plane, said plainly for its object: the work items it leads to, each with its
    key, its state and how it leads there; none, said so (an intake ticket not accepted yet, said so); Plane
    unreachable, said so too, never « pas dans Plane ». An accepted intake ticket's title is its customer's
    subject: withheld when the feedback is flagged (rule 11)."""
    try:
        index = await env.data.backlog()
    except PlaneUnavailable:
        index = None
    if index is None or index.snapshot is None:
        return {"dans_plane": None, "note": PLANE_UNKNOWN}, {}, {}
    plane = {i.id: i for i in index.snapshot.items}
    found = [(plane[r.id], r.via) for r in index.refs_of(feedback.id) if r.id in plane]
    rows = [
        {
            "ref": item.ref,
            "type": "backlog",
            "label": None
            if feedback.suspicious and "intake" in via
            else model_text(_plain(item.title), TITLE_CHARS),
            "state": item.state,
            "state_group": item.group,
            "via": [VIA_WORDS[v] for v in via],
        }
        for item, via in found
    ]
    note = IN_PLANE if rows else INTAKE_PENDING if feedback.channel == "intake" else NOT_IN_PLANE
    items = [item for item, _ in found]
    data = {"dans_plane": bool(rows), "elements": rows, "note": note}
    return data, {"backlog": [i.sequence_id for i in items]}, _links(env, items)
