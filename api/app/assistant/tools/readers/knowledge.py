"""The Cadenza wiki and René's own docs as René reads them: `search_wiki`, `search_docs`, their fetchers.

Both read the knowledge index (`app/retrieval/knowledge.py`) through the knowledge service
(`app/retrieval/knowledge_search.py`, which the analysis's grounding reads too, ADR-059): the two public
sites cut into sections, a section's id being its `knowledge_chunk.id`, stable across re-indexes
(ADR-052, ADR-054).

- `search_wiki(query, limit ≤ 5)`: the Cadenza product wiki (vision and OKRs, modules and their limits, PRDs,
  release notes, offers and SLAs, FAQ). « Le Gantt exporte-t-il en PDF ? », « qu'est-ce qui est sorti dans
  la 4.12 ? ».
- `search_docs(query, limit ≤ 5)`: René's public documentation (how it works: the method, RICE, severity,
  themes, trust). « Comment est calculé le RICE ? ».
  Both return `{items: [{ref, type, label, rang, page, texte ≤ 700, chemin, date?, il_y_a_jours?}]}`, best
  first; `ref` is the section (`wiki:123`), `label` its heading.
- `get_object("wiki:123")`, `get_object("doc:456")` (`fetch_wiki`, `fetch_doc`): one section whole (at most
  `SECTION_CHARS`), its page, its heading, its link path, and the other sections of its page by ref and
  heading (what to read next, not cited until read).

**Search.** Cosine alone, the index's default (ADR-052: recall@5 cosine 100 %, full text 68 %, hybrid 89 %);
the tools show `LIMIT` sections by default, the depth that recall was measured at. One source and one language
per search. The wiki is written in French only. The docs are searched in French: the PO writes French, and
every page of the bilingual site has its French twin (ADR-036), so the French section shares the question's
own words; English is searched only when the French index holds no section, and the result then says so
(`langue: en`).

**Code computes** (rule 1, rule 13): `rang` is the order code gave; a release note's `date` and its age
`il_y_a_jours` come from the demo clock and the page's `days_ago`, never from the model.

**Citations and links.** The refs are the sections the tool returned (`wiki` or `doc`, by the section's
source): what the answer may cite as `[titre](wiki:123)`. A page's other sections are listed by ref but not
cited before they are read. Each returned section's public page (`links`, built by `public_url` from the two
sites' configured addresses, never a private host: rule 14) is for the PO's chip, which opens it in a new tab;
the model never reads it.

**Keys in knowledge text** (`keys_in_sections`, ADR-072, ADR-075): our docs quote keys (« CAD-185 en tête
avec 40 retours », written when the page was measured; « CAD-17 » as the example of a key). A key whose object
exists in the data today joins the result's refs: an answer may cite it, its chip opens today's object. Any
other is rewritten so it is no longer a key, « CAD n°185 (non retrouvé dans les données) », so a model cannot
cite a key the answer check would refuse. The seed's backlog keys too (« BL-30 », Plane's `external_id`,
which the wiki and the canon write): one the backlog snapshot maps is rewritten « CAD-31 (aussi nommé BL-30) »
and its CAD key joins the refs; any other « BL n°30 (non retrouvé dans les données) ». This applies wherever
a reader renders knowledge text: the searches, a section read, a need's grounding reason, a module's limits
and features (`keys_in_rows`, `keys_in_lines`). A run's key is never looked up (no reader): always rewritten.

**Security** (rule 11): our own published pages (the index reads the two public roots and nothing else), but
still text the model reads: every text goes through `model_text` (defused, capped) inside `<donnees_outil>`,
an e-mail address is replaced even on a published page (`page_text`), and both tools count as reading
untrusted text (`customer_text=True`): after them, no id they showed may pick a `draft_story` target.

Nothing found is a French note, never a failure; an unknown id is a `ToolError` naming the search to run; a
query the model server cannot embed (the server off) is a `ToolError` saying the search is unavailable
(`result.search_unavailable`, ADR-055).
"""

import re
from collections.abc import Iterable, Sequence
from datetime import date
from typing import Any, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.assistant.refs import KEYED, KINDS, RECORD_TYPES, ObjectRef, Refs, RefType
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.backlog import seed_key
from app.assistant.tools.result import ToolError, ToolResult, merge_refs, search_unavailable
from app.assistant.tools.rows import keyed
from app.assistant.tools.text import model_text
from app.backlog_snapshot import PlaneItem, PlaneUnavailable
from app.core import brand
from app.core.embeddings import EmbeddingError
from app.domain.keys import KeyType, find_keys, parse_key, prefix
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import EXCERPT_CHARS, KnowledgeHit, KnowledgeSection

LIMIT = 5  # sections a search shows by default and at most: ADR-052's recall was measured at 5
TITLE_CHARS = 160
SECTION_CHARS = 2500  # a section read whole by `get_object` (a chunk holds about 350 words at most)
MAX_PAGE_SECTIONS = 12  # the other headings of its page `get_object` lists

FRENCH: Lang = "fr"  # the PO's language, and the only one of the Cadenza wiki
DOCS_LANGS: tuple[Lang, ...] = (FRENCH, "en")  # French first; English only when French gives nothing

REF_OF: dict[Source, RefType] = {"wiki": "wiki", "docs": "doc"}
SEARCH_OF: dict[Source, str] = {"wiki": "search_wiki", "docs": "search_docs"}
WHERE: dict[Source, str] = {"wiki": "le wiki Cadenza", "docs": f"la documentation de {brand.NAME}"}

NOTHING_FOUND = (
    "aucune section trouvée dans {where} : l'index de connaissances est peut-être vide ; réponds sans lui et "
    "dis-le à la PO"
)
DOCS_NOTE = (
    "la documentation explique la méthode ; les chiffres d'une demande ou d'un bug (rang, score, sévérité) "
    "viennent de get_object, get_ranking et get_bug_triage"
)
ENGLISH_NOTE = "sections en anglais : la documentation française n'est pas indexée"
# A search by meaning always returns its nearest sections, even when none answers (ADR-099): the golden pass
# saw both models cite neighbouring sections for a policy the wiki does not hold.
RELEVANCE_NOTE = (
    "les sections les plus proches par le sens, pas forcément celles qui répondent : cite une section "
    "seulement pour ce qu'elle dit du sujet ; si aucune n'en traite, dis que {where} n'en parle pas et n'en "
    "cite aucune"
)
ADDRESS_GONE = "[e-mail retiré]"
_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")  # « support@… »; a lone « @ » (mentions) stays
SEED_KEY = re.compile(r"\bBL-(\d{1,9})\b")  # the seed's backlog key as our pages write it (« BL-30 »)


class SearchKnowledgeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=1,
        max_length=200,
        description="le sujet en quelques mots, en français (« export PDF du Gantt », « version 4.12 »)",
    )
    limit: int = Field(LIMIT, description="nombre de sections, 5 au plus, les plus proches d'abord")

    @field_validator("limit")
    @classmethod
    def _cap(cls, value: int) -> int:
        return max(1, min(value, LIMIT))


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


def page_text(text: str, limit: int) -> str | None:
    """A section's words as the model reads them: no e-mail address (even a published one: nothing a tool
    shows carries one), then capped and defused like every text a tool returns (rule 11)."""
    return model_text(_ADDRESS.sub(ADDRESS_GONE, text), limit)


def dated(released_on: date | None, today: date) -> dict[str, Any]:
    """A release note's date and its age in days, both computed by code from the demo clock (rule 13)."""
    if released_on is None:
        return {}
    return {"date": released_on.isoformat(), "il_y_a_jours": (today - released_on).days}


def hit_row(hit: KnowledgeHit, rank: int, today: date) -> dict[str, Any]:
    """A section as a search lists it: its excerpt, capped and defused (rule 11)."""
    return {
        **keyed(REF_OF[hit.source], hit.id, model_text(hit.heading, TITLE_CHARS)),
        "rang": rank,
        "page": model_text(hit.page_title, TITLE_CHARS),
        "texte": page_text(hit.excerpt, EXCERPT_CHARS),
        "chemin": hit.url_path,
        **dated(hit.released_on, today),
    }


ABSENT = "non retrouvé dans les données"
UNCHECKED = "backlog Plane injoignable : non vérifié"


async def _snapshot_items(env: ToolEnv) -> Sequence[PlaneItem] | None:
    """The Plane backlog's items as the snapshot holds them; None when Plane cannot be read."""
    try:
        index = await env.data.backlog()
    except PlaneUnavailable:
        return None
    return None if index is None or index.snapshot is None else index.snapshot.items


async def _existing(found: Iterable[ObjectRef], env: ToolEnv) -> set[ObjectRef]:
    """Which of these objects the data holds today: René's rows by `exists`, a backlog item in the Plane
    snapshot (none when Plane cannot be read), an account among the accounts; never a run (no reader)."""
    wanted = set(found)
    held: set[ObjectRef] = set()
    for ref in wanted:
        if ref.type in RECORD_TYPES and await env.data.exists(ref.type, cast(int, ref.id)):
            held.add(ref)
    if any(r.type == "backlog" for r in wanted):
        held |= wanted & {ObjectRef("backlog", i.sequence_id) for i in await _snapshot_items(env) or ()}
    if any(r.type == "account" for r in wanted):
        accounts = {ObjectRef("account", k.id) for a in await env.data.accounts() if (k := parse_key(a.id))}
        held |= wanted & accounts
    return held


async def _seed_items(env: ToolEnv) -> dict[int, ObjectRef] | None:
    """The seed's backlog keys the snapshot maps (BL-30 → its CAD item), by number; None: Plane unreadable."""
    items = await _snapshot_items(env)
    if items is None:
        return None
    return {
        int(key[len("BL-") :]): ObjectRef("backlog", item.sequence_id)
        for item in items
        if (key := seed_key(item)) is not None
    }


def _no_key(ref: ObjectRef) -> str:
    """A key our docs write that names nothing in the data, written so it is no key: « CAD n°185 (…) »."""
    return f"{prefix(cast(KeyType, ref.type))} n°{ref.id} ({ABSENT})"


Written = tuple[int, int, ObjectRef | int]  # start, end, a typed key or a seed key's number (BL-30 → 30)


def _written(text: str) -> list[Written]:
    """The keys a knowledge text writes, typed ones and the seed's backlog keys, in order."""
    typed: list[Written] = [(s, e, ObjectRef(k.type, k.id)) for s, e, k in find_keys(text) if k.type in KEYED]
    seeds: list[Written] = [(m.start(), m.end(), int(m.group(1))) for m in SEED_KEY.finditer(text)]
    return sorted(typed + seeds, key=lambda w: w[0])


async def keys_in_sections(texts: Sequence[str | None], env: ToolEnv) -> tuple[list[str | None], Refs]:
    """The keys our docs write in their texts (ADR-072, ADR-075): those of objects the data holds become refs
    of the result, a seed key the backlog maps is written beside its CAD key (« CAD-31 (aussi nommé BL-30) »),
    every other one is rewritten so it is no longer a key (`_no_key`, « BL n°30 (…) »; Plane unreadable, a
    seed key says it could not be checked). Returns the texts, in order, and the refs."""
    found = [_written(t or "") for t in texts]
    typed = [w for keys in found for _, _, w in keys if isinstance(w, ObjectRef)]
    held = await _existing(typed, env) if typed else set()
    seeds = await _seed_items(env) if any(isinstance(w, int) for keys in found for _, _, w in keys) else {}
    mapped = seeds or {}
    out: list[str | None] = []
    for text, keys in zip(texts, found, strict=True):
        for start, end, key in reversed(keys):
            if text is None:
                continue
            if isinstance(key, ObjectRef):
                said = None if key in held else _no_key(key)
            elif key in mapped:
                said = f"{mapped[key]} (aussi nommé {text[start:end]})"
            else:
                said = f"BL n°{key} ({ABSENT if seeds is not None else UNCHECKED})"
            if said is not None:
                text = f"{text[:start]}{said}{text[end:]}"
        out.append(text)
    shown = held | {mapped[w] for keys in found for _, _, w in keys if isinstance(w, int) and w in mapped}
    refs = merge_refs(*({cast(RefType, r.type): [cast(int, r.id)]} for r in sorted(shown, key=str)))
    return out, refs


async def keys_in_rows(rows: Sequence[dict[str, Any]], field: str, env: ToolEnv) -> Refs:
    """`keys_in_sections` on one text field of a reader's rows (a need's `raison`, written from the wiki),
    rewritten in place; returns the refs to add to the reader's result."""
    texts, refs = await keys_in_sections([r.get(field) for r in rows], env)
    for row, text in zip(rows, texts, strict=True):
        if field in row:
            row[field] = text
    return refs


async def keys_in_lines(lines: Sequence[str], env: ToolEnv) -> tuple[list[str], Refs]:
    """`keys_in_sections` on a list of lines (a module's limits and features, the canon the wiki is written
    from)."""
    texts, refs = await keys_in_sections(list(lines), env)
    return [t or "" for t in texts], refs


def _links(sections: Sequence[KnowledgeHit | KnowledgeSection]) -> dict[str, str]:
    """The public pages the chips open (`wiki:123` → the wiki page at the section): the PO's screen only."""
    return {f"{KINDS[REF_OF[s.source]].scheme}:{s.id}": s.url for s in sections}


# ── search_wiki, search_docs ────────────────────────────────────────────────────────────────────────


async def _search(
    args: SearchKnowledgeArgs, env: ToolEnv, source: Source, langs: Sequence[Lang]
) -> ToolResult:
    """A search of one source, in the first of `langs` that finds anything; keys in the texts checked."""
    hits: list[KnowledgeHit] = []
    try:
        for lang in langs:  # the first language that gives anything
            hits = await env.data.search_knowledge(args.query, source=source, lang=lang, limit=args.limit)
            if hits:
                break
    except EmbeddingError as e:
        raise search_unavailable(e, f"réponds sans {WHERE[source]}") from e
    today = env.data.clock().date()
    rows = [hit_row(h, rank, today) for rank, h in enumerate(hits, start=1)]
    texts, quoted = await keys_in_sections([row["texte"] for row in rows], env)
    data: dict[str, Any] = {"items": [{**row, "texte": text} for row, text in zip(rows, texts, strict=True)]}
    if not hits:
        data["note"] = NOTHING_FOUND.format(where=WHERE[source])
    else:
        data["note_pertinence"] = RELEVANCE_NOTE.format(where=WHERE[source])
        if source == "docs":
            data["note"] = DOCS_NOTE
    if hits and hits[0].lang != FRENCH:
        data["langue"] = hits[0].lang
        data["note_langue"] = ENGLISH_NOTE
    # exactly the sections shown, and the objects their texts name that the data holds
    refs = merge_refs({REF_OF[source]: [h.id for h in hits]}, quoted)
    return ToolResult(data=data, refs=refs, count=len(hits), links=_links(hits))


async def search_wiki(args: SearchKnowledgeArgs, env: ToolEnv) -> ToolResult:
    """The `search_wiki` tool: the Cadenza wiki, in French."""
    return await _search(args, env, "wiki", (FRENCH,))


async def search_docs(args: SearchKnowledgeArgs, env: ToolEnv) -> ToolResult:
    """The `search_docs` tool: René's docs, in French first, English when French finds nothing."""
    return await _search(args, env, "docs", DOCS_LANGS)


# ── get_object("wiki:123"), get_object("doc:456") ───────────────────────────────────────────────────


async def _fetch(ref: ObjectRef, env: ToolEnv, source: Source) -> ToolResult:
    """One section of `source` whole, with its page's other headings; a section of the other source is
    refused with the key that reads it."""
    assert isinstance(ref.id, int)  # `parse_ref` gives a section its chunk id
    kind = KINDS[REF_OF[source]]
    section = await env.data.knowledge_section(ref.id)
    if section is None:
        raise ToolError(
            f"la {kind.label} {ref.id} n'existe pas : cherche-la avec {SEARCH_OF[source]}, puis lis-la par "
            "la référence rendue"
        )
    if section.source != source:  # a docs section asked as `wiki:`, or the reverse: its own type, no guess
        right = KINDS[REF_OF[section.source]]
        raise ToolError(
            f"{ref.id} n'est pas {kind.article} {kind.label} mais {right.article} {right.label} : "
            f"lis-la avec {right.scheme}:{ref.id}"
        )
    (text,), quoted = await keys_in_sections([page_text(section.text, SECTION_CHARS)], env)
    data: dict[str, Any] = {
        **keyed(REF_OF[source], section.id, model_text(section.heading, TITLE_CHARS)),
        "page": model_text(section.page_title, TITLE_CHARS),
        "texte": text,
        "chemin": section.url_path,
        **dated(section.released_on, env.data.clock().date()),
        "autres_sections": [
            keyed(REF_OF[source], s.id, model_text(s.heading, TITLE_CHARS))
            for s in section.page_sections
            if s.id != section.id
        ][:MAX_PAGE_SECTIONS],
    }
    if section.lang != FRENCH:
        data["langue"] = section.lang
    refs = merge_refs({REF_OF[source]: [section.id]}, quoted)
    return ToolResult(data=data, refs=refs, count=1, links=_links([section]))


async def fetch_wiki(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """A wiki section's object (`wiki:<id>`)."""
    return await _fetch(ref, env, "wiki")


async def fetch_doc(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """A docs section's object (`doc:<id>`)."""
    return await _fetch(ref, env, "docs")
