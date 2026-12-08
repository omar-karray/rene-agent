"""The v2 set's object reader, `get_items`, and the one row shape every v2 tool shows (ADR-068, ADR-084).

**An object read by its key is the v1 object.** `get_items` shows an object it reads whole as `get_object`
shows it: the fetcher's own view (`readers/objects.py`, `fetch_object`), built by the same functions, so the
two sets never disagree on an object and no second projection has to be kept in step. A structured object
(each need with its reason, totals as named fields, `taille`) is answered right where a flat list of related
keys is not. What `get_items` adds to the v1 object:
- its words: a note that names a v1 tool names the v2 call (`sets/v2.py`, `in_v2_words`);
- a feedback's needs carry, each, the request it backs and the customer's own quotes (`with_need_rows`: the
  need → request link the v1 object does not hold);
- `expanded`, when asked: related objects, as rows.
Its citable refs are the fetcher's (`ToolResult.refs`).

**A row** (a list's, a search's, an expanded object, an object past the size) is one shape, whatever its type:

    {ref, type, label, facts: {...}, relations: {<type>: {count, refs: [≤ 5 keys]}}}

- `ref`, `type`, `label`: who it is (`tools/rows.py`, `keyed`, ADR-060). A need has no key of its own: its row
  is keyed by its feedback (`FB-382`, `type: need`, its `position`).
- `facts`: what it is: a few fields per type (`SUMMARY`), the ones a card or a table would show.
- `relations`: the objects it is tied to, as counts plus the first `MAX_RELATED` keys, never whole objects (a
  theme of 53 feedback would flood a local model). They are read off the view's own key fields (`ref`,
  `…_ref`, `…_refs`, ADR-060's convention), so no relation is claimed that the view does not hold; a count is
  the view's total when it states one (`TOTALS`: a request's `evidence_count`, a theme's `size`), else the
  keys found. A relation that shows fewer keys than its count says so in `taille` (ADR-082): the total, the
  keys shown, and that the others are not shown, so a model does not invent the missing ones. A view's
  sections to read next (`autres_sections`) are no relation: they are not cited before they are read
  (ADR-075).
- The refs of a summary: its row, its relations' keys, and the keys its texts write that the fetcher checked
  (`rendered_refs`: a module's « CAD-<m> (aussi nommé BL-<n>) »). A module's summary is the v1 object but its
  features: limits, the wiki's limits section (citable), the page's other sections.

**`get_items(refs, expand)`** reads 1 to 8 keys of any types through `get_object`'s fetchers:
- `missing`: the keys no object answers (with the fetcher's reason in `notes`); `redirected`: the keys of an
  request the PO merged into another (`AssistantData.fates`, the change log), read at the key that holds its
  needs now; one she set aside (« Pas une demande ») is missing, its note says so;
- `expand`: the related objects of each object, read as rows (≤ `MAX_RELATED` per relation, ≤
  `MAX_EXPANDED` reads per call).

**Size.** A result stays near `RESULT_TOKENS` (estimated as the budget does, `memory/budget.py`): the first
object is always whole; a later one that would pass the limit is shown as a row (`resume_seulement`), without
expansion, and a note says to read it alone. There is no `detail` argument: one object is always whole and
several are whole within the size, so a small model has no summary to pick by mistake.

Every text comes from a fetcher, already defused and capped (rule 11); a flagged feedback keeps
`signale: true` and no words. The tool counts as reading customer text (`customer_text=True` in its spec).
"""

import json
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from pydantic import Field, field_validator

from app.analysis.views import NeedView
from app.assistant.memory.budget import estimate_tokens
from app.assistant.refs import KINDS, REF_TYPES, ObjectRef, ObjectType, RefError, Refs, RefType, parse_ref
from app.assistant.tools.args import CompactArgs
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.objects import FETCHABLE, fetch_object
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import shown_of
from app.assistant.tools.text import capped, model_text

ItemType = Literal["feedback", "need", "request", "theme", "story", "backlog", "account", "module"]
Expand = Literal["feedback", "requests", "theme", "stories", "backlog", "accounts"]

MAX_REFS = 8
MAX_RELATED = 5  # keys shown per relation
MAX_EXPANDED = 10  # related objects read per call by `expand`
RESULT_TOKENS = 1200  # a result's size, about (plan §5.2)
SUMMARY_TEXT_CHARS = 700  # a text in a summary (a wiki section's: the searches' excerpt)
QUOTE_CHARS = 200  # a need's quote in a feedback's object
MAX_QUOTES = 3  # quotes shown per need

TRUNCATED = (
    "résultat limité en taille : les objets marqués « resume_seulement » sont résumés ; pour l'un d'eux en "
    "entier, relis sa clé seule"
)
SAMPLE_REST = "les autres clés ne sont pas montrées : n'en écris aucune"
# The plural of a type's French name (`KINDS[...].label`) where an « s » is not it.
PLURALS: dict[ObjectType, str] = {
    "story": "stories",
    "backlog": "éléments du backlog",
    "wiki": "sections du wiki",
    "doc": "sections de la documentation",
}
TO_READ = frozenset({"autres_sections"})  # a view's sections to read next: shown, not related, not citable
# Fields that name an object beside the view's own without tying it to it: the plan's cut-line neighbours
# (ADR-099), shown and citable, but no relation to count or expand.
NOT_RELATED = TO_READ | {"derniere_au_dessus", "premiere_sous_la_ligne"}
MISSING_NOTE = "aucun objet ne répond à ces clés : ne les redemande pas"
REDIRECTED_NOTE = "objets fusionnés depuis : lus à leur nouvelle clé"

# The facts of a summary, by type: (name, path in `get_object`'s view). A path reads inside the view
# (`priority.rank`); `[]` maps over a list (`besoins[].resolution`: each need's verdict, in reading order).
SUMMARY: dict[ObjectType, tuple[tuple[str, str], ...]] = {
    "request": (
        ("kind", "kind"),
        ("status", "status"),
        ("evidence_count", "evidence_count"),
        ("accounts", "accounts"),
        ("state", "priority.state"),
        ("position", "priority.position"),
        ("rice_rank", "priority.rice_rank"),
        ("out_of", "priority.out_of"),
        ("rice", "priority.rice"),
        ("moscow", "priority.moscow.category"),
        ("categorie", "priority.moscow.categorie"),
        ("prochain_sprint", "priority.prochain_sprint"),
        ("severity", "priority.triage.severity"),
        ("needs_count", "needs_count"),
        ("taille", "taille"),  # the totals and what the view shows of them, in one field
    ),
    "feedback": (
        ("canal", "canal"),
        ("date", "date"),
        ("segment", "segment"),
        ("kind", "kind"),
        ("urgence", "urgence"),
        ("relaye_par_equipe", "relaye_par_equipe"),
        ("verdicts", "besoins[].resolution"),
        ("texte_client", "texte_client"),
        ("signale", "signale"),
        ("note", "note"),
        ("dans_plane", "plane.dans_plane"),  # its work items are its `backlog` relation
    ),
    "theme": (
        ("resume", "resume"),
        ("size", "size"),
        ("accounts", "accounts"),
        ("trend", "trend"),
        ("taille", "taille"),
    ),
    "story": (
        ("status", "status"),
        ("waiting_for_po", "waiting_for_po"),
        ("points", "points"),
        ("invest_passed", "invest_passed"),
        ("in_plane", "in_plane"),
    ),
    "backlog": (
        ("aussi_nomme", "aussi_nomme"),  # the seed's key (BL-07) beside Plane's: the PO may write either
        ("state", "state"),
        ("state_group", "state_group"),
        ("by_rene", "by_rene"),
        ("origine", "origine"),
        ("feedback_count", "feedback_count"),
        ("taille", "taille"),  # the total behind it and the sample of its seed keys shown
        ("texte_client", "texte_client"),
        ("signale", "signale"),
        ("note", "note"),
    ),
    "account": (
        ("segment", "segment"),
        ("offre", "offre"),
        ("sieges", "sieges"),
        ("mrr_eur", "mrr_eur"),
        ("sante", "sante"),
        ("retours", "retours"),
        ("retours_recents", "retours_recents"),
        ("dernier_retour", "dernier_retour"),
        ("taille", "taille"),
    ),
    # A module is the v1 object but its features (ADR-082): its limits with their seed keys mapped
    # (« CAD-<m> (aussi nommé BL-<n>) »), its wiki limits section (citable), its page's other sections (to
    # read next).
    "module": (
        ("statut", "statut"),
        ("limites", "limites"),
        ("section_limites", "section_limites"),
        ("autres_sections", "autres_sections"),
        ("note_wiki", "note_wiki"),
    ),
    "wiki": (("page", "page"), ("texte", "texte"), ("date", "date"), ("il_y_a_jours", "il_y_a_jours")),
    "doc": (("page", "page"), ("texte", "texte")),
}
# A relation's count when the view states its total (it lists only some): (item type, relation) → the fact.
TOTALS: dict[tuple[str, ObjectType], str] = {
    ("request", "feedback"): "evidence_count",
    ("request", "account"): "accounts",
    ("theme", "feedback"): "size",
    ("backlog", "feedback"): "feedback_count",
}
# What `expand` reads: a relation's type. A need is no relation to expand: an object holds its own (a
# request's `needs`, a feedback's `besoins`).
EXPANDS: dict[Expand, ObjectType] = {
    "feedback": "feedback",
    "requests": "request",
    "theme": "theme",
    "stories": "story",
    "backlog": "backlog",
    "accounts": "account",
}


# ── The item (pure) ─────────────────────────────────────────────────────────────────────────────────


def _is_key_field(name: str) -> bool:
    """Whether a view's field holds keys (ADR-060's naming: `ref`, `…_ref`, `…_refs`)."""
    return name == "ref" or name.endswith(("_ref", "_refs"))


def keys_in(data: object) -> Iterator[str]:
    """Every key a view holds in its key fields, at any depth, in order."""
    if isinstance(data, Mapping):
        for name, value in data.items():
            if _is_key_field(str(name)):
                yield from (v for v in (value if isinstance(value, list) else [value]) if isinstance(v, str))
            else:
                yield from keys_in(value)
    elif isinstance(data, list):
        for value in data:
            yield from keys_in(value)


def holds_keys(value: object) -> bool:
    """Whether a value holds a key at any depth."""
    return next(keys_in(value), None) is not None


def as_ref(key: str) -> ObjectRef | None:
    """A key of the grammar as an object; None for a string that is not one (a Plane reference not yet in the
    snapshot, a label)."""
    try:
        return parse_ref(key)
    except RefError:
        return None


def sample_size(related: ObjectType, count: int, shown: int) -> str:
    """A relation that shows some of its keys, said in one phrase (ADR-082): « 6 retours, 3 clés montrées ;
    les autres clés ne sont pas montrées : n'en écris aucune », so a model writes no key it never saw."""
    words = (KINDS[related].label, PLURALS.get(related, f"{KINDS[related].label}s"))
    head = shown_of(count, shown, words, ("clé montrée", "clés montrées"))
    return f"{head} ; {SAMPLE_REST}"


def _related_part(data: object) -> object:
    """A view without its `NOT_RELATED` fields, at any depth."""
    if isinstance(data, Mapping):
        return {k: _related_part(v) for k, v in data.items() if k not in NOT_RELATED}
    if isinstance(data, list):
        return [_related_part(v) for v in data]
    return data


def relations(view: Mapping[str, Any], own: ObjectRef | None, kind: str) -> dict[str, dict[str, Any]]:
    """The objects a view is tied to, by type: their count and their first keys (the module's docstring); when
    the keys shown are fewer than the count, `taille` says so (`sample_size`). A field of sections to read
    next (`TO_READ`) is no relation: its keys are not cited before they are read (ADR-075); nor, at any
    depth, are the plan's cut-line neighbours (`NOT_RELATED`, ADR-099)."""
    found: dict[ObjectType, list[ObjectRef]] = {}
    for key in keys_in(_related_part({k: v for k, v in view.items() if k != "ref"})):
        ref = as_ref(key)
        if ref is None or ref == own:
            continue
        group = found.setdefault(ref.type, [])
        if ref not in group:
            group.append(ref)
    out: dict[str, dict[str, Any]] = {}
    for related, refs in found.items():
        total = view.get(TOTALS.get((kind, related), ""))
        count = max(total, len(refs)) if isinstance(total, int) and not isinstance(total, bool) else len(refs)
        keys = [str(r) for r in refs[:MAX_RELATED]]
        out[related] = {"count": count, "refs": keys}
        if count > len(keys):
            out[related]["taille"] = sample_size(related, count, len(keys))
    return out


def pick(data: object, path: str) -> Any:
    """The value at `path` in a view (`priority.rank`, `besoins[].resolution`); None when absent."""
    head, _, rest = path.partition(".")
    if head.endswith("[]"):
        values = data.get(head[:-2]) if isinstance(data, Mapping) else None
        if not isinstance(values, list):
            return None
        return [pick(v, rest) if rest else v for v in values]
    value = data.get(head) if isinstance(data, Mapping) else None
    return pick(value, rest) if rest and value is not None else value


def summary_facts(kind: ObjectType, view: Mapping[str, Any]) -> dict[str, Any]:
    """A summary's facts: `SUMMARY`'s fields of the view that hold a value, a long text capped."""
    facts: dict[str, Any] = {}
    for name, path in SUMMARY.get(kind, ()):
        value = pick(view, path)
        if value is None or value == []:
            continue
        facts[name] = capped(value, SUMMARY_TEXT_CHARS) if isinstance(value, str) else value
    return facts


def row_facts(row: Mapping[str, Any]) -> dict[str, Any]:
    """A list row's facts: every field but its key, its label, and what names other objects (relations)."""
    return {
        k: v
        for k, v in row.items()
        if k not in ("ref", "type", "label") and not _is_key_field(k) and not holds_keys(v)
    }


def item(row: Mapping[str, Any], facts: Mapping[str, Any], kind: str | None = None) -> dict[str, Any]:
    """The item of a keyed row (or view) with these facts; `kind`: its type when it is not the row's own
    `type` (a need, keyed by its feedback)."""
    own = as_ref(str(row.get("ref", "")))
    shown = kind or str(row.get("type"))
    return {
        "ref": row.get("ref"),
        "type": shown,
        "label": row.get("label"),
        "facts": dict(facts),
        "relations": relations(row, own, shown),
    }


def row_item(row: Mapping[str, Any]) -> dict[str, Any]:
    """A list row (a ranking row, a theme row, a search hit) as an item."""
    return item(row, row_facts(row))


def summary_item(ref: ObjectRef, view: Mapping[str, Any]) -> dict[str, Any]:
    """`get_object`'s view of `ref` as a row: its summary facts and its relations (an expanded object, or one
    past the result's size)."""
    return item(view, summary_facts(ref.type, view))


def items_refs(items: Iterable[Mapping[str, Any]]) -> Refs:
    """What a result of items showed, by type: each item, and the keys of its relations (what an answer may
    cite); a module has no citable id."""
    shown: list[ObjectRef] = []
    nested: list[Refs] = []
    for row in items:
        keys = [str(row.get("ref", "")), *(k for r in row.get("relations", {}).values() for k in r["refs"])]
        shown += filter(None, map(as_ref, keys))
        nested += [items_refs(group) for group in row.get("expanded", {}).values()]
    citable = [r for r in shown if r.type in REF_TYPES and isinstance(r.id, int)]
    return merge_refs(*({cast(RefType, r.type): [cast(int, r.id)]} for r in citable), *nested)


def rendered_refs(refs: Refs, shown: object) -> Refs:
    """The refs of a fetcher's result that a shown item writes, in a key field or in a text (ADR-082): a
    summary is a part of the view, so only what it shows may be cited. A module's limit line « CAD-<m> (aussi
    nommé BL-<n>) » writes a key that is no relation (its text is no key field), and it stays citable."""
    text = json.dumps(shown, ensure_ascii=False)
    out: dict[RefType, list[int]] = {}
    for kind, ids in refs.items():
        written = [i for i in ids if _written(str(ObjectRef(kind, i)), text)]
        if written:
            out[kind] = written
    return out


def _written(key: str, text: str) -> bool:
    """Whether `text` writes `key` as a whole key (not inside a longer one)."""
    return re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", text) is not None


def tokens_of(data: object) -> int:
    """What `data` weighs in tokens, as the budget estimates it."""
    return estimate_tokens(json.dumps(data, ensure_ascii=False))


# ── A feedback's object: its needs with their quotes and their request ──────────────────────────────


def with_need_rows(view: Mapping[str, Any], needs: Sequence[NeedView]) -> dict[str, Any]:
    """A feedback's `get_object` view with, per need, the customer's quotes and the request it backs (what v2
    adds to the v1 object). Both lists are the feedback's needs in reading order
    (`feedback_need.position`); a flagged feedback keeps no quote (rule 11)."""
    besoins = view.get("besoins")
    if not isinstance(besoins, list) or len(besoins) != len(needs):
        return dict(view)  # the two reads disagree (an analysis ran in between): the view as it is
    ordered = sorted(needs, key=lambda n: n.position)
    enriched = [
        {
            **row,
            "citations": []
            if need.flagged
            else [model_text(q, QUOTE_CHARS) for q in need.quotes[:MAX_QUOTES]],
            "request_ref": None if need.request_id is None else str(ObjectRef("request", need.request_id)),
        }
        for row, need in zip(besoins, ordered, strict=True)
    ]
    return {**view, "besoins": enriched}


# ── get_items ───────────────────────────────────────────────────────────────────────────────────────


class GetItemsArgs(CompactArgs):
    refs: list[str] = Field(
        min_length=1,
        max_length=MAX_REFS,
        description="1 à 8 clés, types mêlés : REQ-<n>, FB-<n>, TH-<n>, US-<n>, CAD-<n>, ACC-<n>, wiki:<n>, "
        "doc:<n>, module:gantt",
    )
    expand: list[Expand] = Field(
        default_factory=list, description="les objets liés à lire aussi, résumés, 5 au plus par lien"
    )

    @field_validator("refs")
    @classmethod
    def _grammar(cls, values: list[str]) -> list[str]:
        # a `RefError` (a ValueError) shows the grammar for the model's one retry
        return list(dict.fromkeys(str(parse_ref(v, FETCHABLE)) for v in values))

    def objects(self) -> list[ObjectRef]:
        """The keys asked, as objects."""
        return [parse_ref(v, FETCHABLE) for v in self.refs]


async def read_object(ref: ObjectRef, env: ToolEnv) -> tuple[ToolResult, dict[str, Any]]:
    """The object behind `ref` as `get_object` reads it (its fetcher's result), and as v2 shows it: a
    feedback's needs with their request and quotes. The refs stay the fetcher's (the v1 citable keys)."""
    result = await fetch_object(ref, env)
    view = result.data
    if ref.type == "feedback":
        assert isinstance(ref.id, int)
        view = with_need_rows(view, await env.data.need_rows(feedback_ids=[ref.id]))
    return result, view


@dataclass
class _Reads:
    """The related objects `expand` may still read in this call."""

    left: int = MAX_EXPANDED


async def _expand(
    ref: ObjectRef, view: Mapping[str, Any], expand: Sequence[Expand], env: ToolEnv, reads: _Reads
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, str]]:
    """The related objects an object's view names, read as rows (first keys first, within `reads`); with the
    links of what was read."""
    related = relations(view, ref, ref.type)
    links: dict[str, str] = {}
    expanded: dict[str, list[dict[str, Any]]] = {}
    for name in expand:
        for key in filter(None, map(as_ref, related.get(EXPANDS[name], {}).get("refs", []))):
            if reads.left <= 0:
                break
            reads.left -= 1
            try:
                result, related_view = await read_object(key, env)
            except ToolError:
                continue  # gone: its key stays in the object, unread
            expanded.setdefault(name, []).append(summary_item(key, related_view))
            links |= result.links
    return expanded, links


async def get_items(args: GetItemsArgs, env: ToolEnv) -> ToolResult:
    """The objects behind the keys asked, whole within the result's size, the rest as rows."""
    asked = args.objects()
    fates = await env.data.fates(asked)
    moved = {
        ref: ObjectRef("request", fate.into)
        for ref, fate in fates.items()
        if fate.operation == "merge" and fate.into is not None
    }
    items: list[dict[str, Any]] = []
    missing: list[str] = []
    notes: list[str] = []
    redirected: list[dict[str, str]] = []
    cited: list[Refs] = []  # an object shown whole: the fetcher's refs; a row: the refs it writes
    links: dict[str, str] = {}
    reads = _Reads()
    used = 0
    for asked_ref in asked:
        ref = moved.get(asked_ref, asked_ref)
        if ref != asked_ref:  # « fusionnée dans REQ-<n> »: the change log's fate (ADR-065)
            redirected.append({"from": str(asked_ref), "to": str(ref), "comment": "fusionnée par la PO"})
        try:
            result, view = await read_object(ref, env)
        except ToolError as e:
            missing.append(str(asked_ref))
            notes.append(str(e))
            continue
        expanded, read_links = await _expand(ref, view, args.expand, env, reads)
        shown: dict[str, Any] = {**view, "expanded": expanded} if expanded else dict(view)
        if items and used + tokens_of(shown) > RESULT_TOKENS:
            shown, read_links = {**summary_item(ref, view), "resume_seulement": True}, {}
            cited.append(rendered_refs(result.refs, shown))  # a row: what it writes
        else:
            cited.append(result.refs)  # the object whole: the fetcher's refs
        used += tokens_of(shown)
        items.append(shown)
        links |= result.links | read_links
    data: dict[str, Any] = {"items": items, "missing": missing, "redirected": redirected}
    if missing:
        data["notes"] = [MISSING_NOTE, *notes]
    if redirected:
        data["note_fusion"] = REDIRECTED_NOTE
    if any(i.get("resume_seulement") for i in items):
        data["note"] = TRUNCATED
    return ToolResult(data=data, refs=merge_refs(items_refs(items), *cited), count=len(items), links=links)
