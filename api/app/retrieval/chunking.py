"""Knowledge chunking (TU.4 lane B1, ADR-052): a public page becomes self-contained sections. Pure.

Two sources, both published (rule 14): the Cadenza wiki (`seed/docs`, French) and the docs site
(`docs/site/src/content/docs`, English at the root, French under `fr/`). Which files are read is decided in
`knowledge.py`; this module never opens a file.

How a page is cut, in order:
1. **Front matter** is parsed and dropped; its `title` is the page title, and a release note's `days_ago` (an
   offset from the demo clock, rule 13) goes into the chunk's `meta`, never a date.
2. **MDX is stripped**: `import`/`export` lines, components (`<SystemFilm />`), HTML wrappers (`<figure>`),
   the markers of asides (`:::note[…]` keeps its title). A link keeps its words, not its URL. A Mermaid block
   is replaced by one line naming the diagram (its `accTitle`): a diagram's source is not prose. Other code
   blocks stay, fences included, and a `#` inside them is never a heading.
3. **Sections**: the text before the first `##` (the page's opening), then one section per `##`. A section of
   more than `MAX_WORDS` words is split at its `###` headings, and a part still too long into runs of whole
   paragraphs of about equal size (a paragraph, a table or a code block is never cut).
4. **Decisions**: on the docs site's decisions page every ADR (a paragraph opening `**ADR-NNN · …**`) is a
   chunk of its own, whatever its length, so a search lands on one decision, not on a section of eight.

Each chunk links to the published page: `fragment` is the id the site gives the heading the chunk starts at,
computed as the site's Markdown renderer does (`slugify`: GitHub's slugger, with `-1`, `-2` for repeats,
checked against the built sites). `anchor` is the chunk's key within its page: the fragment itself for a chunk
that starts at its own heading, `<fragment>~2` for the second part of a split section, `adr-052` for an ADR
(the site has no anchor per ADR: the link opens its section), `_top` for the opening (Starlight's top-of-page
id).

`content_hash` covers what the chunk's vector is computed from (`embed_text`): the indexer re-embeds a chunk
only when it changes.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from app.core.yaml_io import safe_load

Source = Literal["wiki", "docs"]
Lang = Literal["fr", "en"]

MAX_WORDS = 350  # above this a section is split; ~500 French tokens, far below the model's 2 048
TOP = "_top"  # the anchor of a page's opening: Starlight's id for the top of every page
DECISIONS_PAGE = "core/decisions"  # the docs site's page whose ADRs are chunked one by one (Core, 2026-12-07)
DIAGRAM = {"fr": "Diagramme", "en": "Diagram"}

_FRONT_MATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w-]*)")
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_IMPORT = re.compile(
    r"^(import\s.+\sfrom\s+['\"].+['\"]|import\s+['\"].+['\"]|export\s+(const|default|function)\b.*);?\s*$"
)
_ASIDE_OPEN = re.compile(r"^:::(\w+)(?:\[(.*)\])?\s*$")
_ASIDE_CLOSE = re.compile(r"^:::\s*$")
# A JSX component (capitalised) or one of the few HTML wrappers the pages use; inline code is left alone
_TAG = re.compile(
    r"</?(?:[A-Z][\w.]*|figure|figcaption|div|span|details|summary|kbd|sup|sub|p|a|img)\b[^<>]*?/?>"
    r"|<br\s*/?>"
)
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_ACC_TITLE = re.compile(r"^\s*accTitle\s*:\s*(.+?)\s*$")
_ADR = re.compile(r"^\*\*(ADR-\d{3})\s*·\s*(.+?)\*\*")
_LIST_ITEM = re.compile(r"^(?:[-*+]|\d+\.)\s")  # a top-level item: no indent
_CODE_SPAN = re.compile(r"`+([^`]*)`+")
_EMPHASIS = re.compile(r"(\*{1,3}|_{1,3})(\S(?:.*?\S)?)\1")


# ── Slugs: the ids the published sites give their headings ─────────────────────────────────────────


def _kept(char: str) -> bool:
    """GitHub's slugger keeps letters, marks, decimal and letter numbers, `_`, `-` and the ASCII space."""
    if char in " -_":
        return True
    category = unicodedata.category(char)
    return category[0] in "LM" or category in ("Nd", "Nl", "Pc")


def slug(text: str) -> str:
    """The slug of a heading's text, before de-duplication: « Vue Gantt : limites » → `vue-gantt--limites`."""
    return "".join(c for c in text.lower() if _kept(c)).replace(" ", "-")


@dataclass
class Slugger:
    """One per page, fed every heading in order (the `#` title included): a repeat gets `-1`, `-2`…"""

    seen: dict[str, int] = field(default_factory=dict)

    def __call__(self, text: str) -> str:
        base = result = slug(text)
        while result in self.seen:
            self.seen[base] += 1
            result = f"{base}-{self.seen[base]}"
        self.seen[result] = 0
        return result


def plain(markdown: str) -> str:
    """A heading's text as the site renders it: code spans, links and emphasis reduced to their words."""
    text = _IMAGE.sub(r"\1", markdown)
    text = _LINK.sub(r"\1", text)
    text = _CODE_SPAN.sub(r"\1", text)
    text = _EMPHASIS.sub(r"\2", text)
    return _TAG.sub("", text).strip()


# ── Pages and chunks ────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Page:
    """One published page, as `knowledge.py` found it: who it is, where it is published, its raw file text."""

    source: Source
    lang: Lang
    page_slug: (
        str  # wiki: the front matter `slug`; docs: the path without `fr/` and extension (twins share it)
    )
    url_path: str  # the page on its public site, `/produit/module-vue-gantt/`
    text: str


def section_text(page_title: str, heading: str, text: str) -> str:
    """What a section's vector is made of: the page title and heading give an out-of-page section its context.
    Also rebuilt from a stored row (`app/retrieval/reembed.py`), which checks it against the row's
    `content_hash`."""
    lead = page_title if heading == page_title else f"{page_title} · {heading}"
    return f"{lead}\n\n{text}"


@dataclass(frozen=True)
class Chunk:
    source: Source
    lang: Lang
    page_slug: str
    page_title: str
    anchor: str  # unique within the page (see the module docstring)
    heading: (
        str  # « Vue Gantt : limites connues », « Parent / Child » for a `###` part, the title for the opening
    )
    position: int  # order in the page, from 0
    text: str
    url_path: str
    meta: Mapping[str, Any]  # always `fragment`; `days_ago` (release notes), `book` (wiki), `adr`, `part`

    @property
    def key(self) -> tuple[str, str, str, str]:
        return (self.source, self.lang, self.page_slug, self.anchor)

    @property
    def fragment(self) -> str:
        return str(self.meta["fragment"])

    @property
    def embed_text(self) -> str:
        return section_text(self.page_title, self.heading, self.text)

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.embed_text.encode()).hexdigest()

    @property
    def words(self) -> int:
        return len(self.text.split())


def front_matter(text: str) -> tuple[dict[str, Any], str]:
    """The YAML front matter (empty when there is none) and the body after it."""
    found = _FRONT_MATTER.match(text)
    if found is None:
        return {}, text
    data = safe_load(found.group(1)) or {}
    if not isinstance(data, dict):
        raise ValueError("front matter is not a mapping")
    return data, text[found.end() :]


@dataclass
class _Line:
    text: str
    heading: tuple[int, str, str] | None = None  # (level, plain text, slug) for a heading outside code
    in_code: bool = False


def _diagram_note(source: list[str], lang: Lang) -> str:
    """The one line a Mermaid block leaves: « (Diagramme : <accTitle>) », every diagram has an accTitle."""
    title = next((m.group(1) for m in map(_ACC_TITLE.match, source) if m), None)
    if title is None:
        return f"({DIAGRAM[lang]})"
    return f"({DIAGRAM[lang]} : {title})" if lang == "fr" else f"({DIAGRAM[lang]}: {title})"


def _clean(body: str, lang: Lang, slugger: Slugger) -> list[_Line]:
    """MDX stripped, Mermaid replaced, headings found (and slugged in order) outside code blocks."""
    lines: list[_Line] = []
    fence: str | None = None  # the opening fence while inside a code block
    mermaid: list[str] | None = None  # the lines of a Mermaid block being skipped
    for raw in body.splitlines():
        if fence is not None:
            if raw.strip().startswith(fence) and raw.strip().strip(fence[0]) == "":
                fence = None
                if mermaid is not None:
                    lines.append(_Line(_diagram_note(mermaid, lang)))
                    mermaid = None
                else:
                    lines.append(_Line(raw, in_code=True))
            elif mermaid is not None:
                mermaid.append(raw)
            else:
                lines.append(_Line(raw, in_code=True))
            continue
        opened = _FENCE.match(raw)
        if opened:
            fence = opened.group(1)
            if opened.group(2) == "mermaid":
                mermaid = []
            else:
                lines.append(_Line(raw, in_code=True))
            continue
        if _IMPORT.match(raw) or _ASIDE_CLOSE.match(raw):
            continue
        aside = _ASIDE_OPEN.match(raw)
        if aside:
            if aside.group(2):  # `:::note[Built and proven live]`: the title stays, as a line of its own
                lines.append(_Line(aside.group(2)))
            continue
        heading = _HEADING.match(raw)
        if heading:
            text = plain(heading.group(2))
            lines.append(_Line(raw, heading=(len(heading.group(1)), text, slugger(text))))
            continue
        cleaned = _LINK.sub(r"\1", _IMAGE.sub(r"\1", _TAG.sub("", raw)))
        if raw.strip() and not cleaned.strip():  # a line that was only a component or a wrapper
            continue
        lines.append(_Line(cleaned.rstrip()))
    return lines


def _text(lines: list[_Line]) -> str:
    """Lines joined, runs of blank lines collapsed, trimmed."""
    out = "\n".join(line.text for line in lines)
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def _blocks(lines: list[_Line]) -> Iterator[list[_Line]]:
    """The places a long part may be cut: each paragraph and each top-level list item (a long list is one
    paragraph), never inside a code block or a table. Joined back, the blocks are the lines unchanged."""
    block: list[_Line] = []
    after_blank = False
    for line in lines:
        blank = not line.text.strip() and not line.in_code
        item = not line.in_code and _LIST_ITEM.match(line.text) is not None
        if block and not blank and (after_blank or item):
            yield block
            block = []
        block.append(line)
        after_blank = blank
    if block:
        yield block


def _parts(lines: list[_Line]) -> list[list[_Line]]:
    """One part if short enough, else whole blocks packed into parts of about equal size."""
    words = len(_text(lines).split())
    if words <= MAX_WORDS:
        return [lines]
    target = words / math.ceil(words / MAX_WORDS)
    parts: list[list[_Line]] = []
    current: list[_Line] = []
    for block in _blocks(lines):
        current += block
        if len(_text(current).split()) >= target:
            parts.append(current)
            current = []
    if current:
        parts.append(current)
    return parts


@dataclass
class _Section:
    heading: str
    fragment: str
    lines: list[_Line]


def _sections(lines: list[_Line], title: str) -> list[_Section]:
    """The opening (before the first `##`, the `#` title line dropped), then one section per `##`."""
    sections = [_Section(title, TOP, [])]
    for line in lines:
        if line.heading is not None and line.heading[0] == 1:
            continue  # the wiki's `# Title`: the page title already says it (and the site does not show it)
        if line.heading is not None and line.heading[0] == 2:
            sections.append(_Section(line.heading[1], line.heading[2], []))
        else:
            sections[-1].lines.append(line)
    return sections


@dataclass
class _Draft:
    anchor: str
    fragment: str
    heading: str
    text: str
    meta: dict[str, Any] = field(default_factory=dict)


def _split(section: _Section) -> list[_Draft]:
    """A section in one chunk, or cut at its `###` headings and then into paragraph runs."""
    if len(_text(section.lines).split()) <= MAX_WORDS:
        return [_Draft(section.fragment, section.fragment, section.heading, _text(section.lines))]
    pieces: list[tuple[str, str, list[_Line]]] = [(section.heading, section.fragment, [])]
    for line in section.lines:
        if line.heading is not None and line.heading[0] == 3:
            pieces.append((f"{section.heading} / {line.heading[1]}", line.heading[2], []))
        else:
            pieces[-1][2].append(line)
    drafts: list[_Draft] = []
    for heading, fragment, piece in pieces:
        for n, part in enumerate(_parts(piece), start=1):
            anchor = fragment if n == 1 else f"{fragment}~{n}"
            meta = {"part": n} if n > 1 else {}
            drafts.append(_Draft(anchor, fragment, heading, _text(part), meta))
    return drafts


def _decisions(section: _Section) -> list[_Draft]:
    """The decisions page: the section's own text (if any), then one chunk per ADR, linked to its section."""
    drafts = [_Draft(section.fragment, section.fragment, section.heading, "")]
    lines: list[_Line] = []
    for line in section.lines:
        adr = _ADR.match(line.text)
        if adr:
            drafts[-1].text = _text(lines)
            lines = []
            number, title = adr.group(1), plain(adr.group(2)).rstrip(".")
            drafts.append(
                _Draft(number.lower(), section.fragment, f"{number} · {title}", "", {"adr": number})
            )
        lines.append(line)
    drafts[-1].text = _text(lines)
    return drafts


def chunk_page(page: Page) -> list[Chunk]:
    """The page's chunks in reading order; empty sections (a heading with no text of its own) give none."""
    data, body = front_matter(page.text)
    title = str(data.get("title") or "").strip()
    if not title:
        raise ValueError(f"{page.source}:{page.page_slug}: front matter has no title")
    page_meta: dict[str, Any] = {}
    if isinstance(data.get("days_ago"), int):
        page_meta["days_ago"] = data["days_ago"]
    if isinstance(data.get("book"), str):
        page_meta["book"] = data["book"]
    decisions = page.source == "docs" and page.page_slug == DECISIONS_PAGE
    drafts: list[_Draft] = []
    for section in _sections(_clean(body, page.lang, Slugger()), title):
        drafts += _decisions(section) if decisions and section.fragment != TOP else _split(section)
    chunks = [
        Chunk(
            source=page.source,
            lang=page.lang,
            page_slug=page.page_slug,
            page_title=title,
            anchor=draft.anchor,
            heading=draft.heading,
            position=position,
            text=draft.text,
            url_path=page.url_path,
            meta={"fragment": draft.fragment, **page_meta, **draft.meta},
        )
        for position, draft in enumerate(d for d in drafts if d.text.split())
    ]
    keys = [c.anchor for c in chunks]
    if len(set(keys)) != len(keys):  # the index's natural key: a clash would overwrite a section
        raise ValueError(f"{page.source}:{page.lang}:{page.page_slug}: two chunks share an anchor")
    return chunks
