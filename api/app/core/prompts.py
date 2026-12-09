"""Versioned prompt files (hard rule 6): `app/prompts/<name>.md`, French, read once at import by their node.

Format, kept minimal so a prompt reads as plain text in review:

    <!-- version: 2 -->
    <!-- v2: what changed and the eval delta (human notes: every HTML comment is stripped before sending) -->
    <!-- system -->
    instructions…, with {placeholders} for trusted context filled by code (e.g. the product's modules)
    <!-- user -->
    the user message, with {placeholders} filled by code (customer text, delimited)

Both parts are templates: send `render_system(…)` and `render_user(…)`, never the raw fields. Placeholders are
filled in one pass, so a value is never scanned for placeholders. Only trusted context (the canon) goes in the
system part; customer text only ever goes in the user part (hard rule 11).

The version travels with every eval run, so a delta between two runs (the console's eval history, ADR-095) is
attributable to a prompt change.
"""

import re
from dataclasses import dataclass
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parents[1] / "prompts"
_VERSION = re.compile(r"\A<!--\s*version:\s*(?P<version>[\w.-]+)\s*-->")
_SECTION = re.compile(r"^<!--\s*(system|user)\s*-->\s*$", re.MULTILINE)
_COMMENT = re.compile(r"<!--.*?-->\n?", re.DOTALL)
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
_NOTE = re.compile(r"<!--(.*?)-->", re.DOTALL)
_NOTE_ENTRY = re.compile(r"\n\s*(?=v\d+\b)")  # a note may hold several entries, each on a line `vN …`


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str
    user: str
    history: tuple[str, ...] = ()  # the notes after the header, one per `vN …` entry, as text; never sent

    @property
    def ref(self) -> str:
        """`read_feedback v3`: how runs, reports and the journal name this prompt."""
        return f"{self.name} v{self.version}"

    def render_system(self, **values: str) -> str:
        """The instructions, with their trusted context filled in (never customer text)."""
        return self._fill("system", self.system, values)

    def render_user(self, **values: str) -> str:
        """The user message: a value (customer text) is never scanned for placeholders."""
        return self._fill("user", self.user, values)

    def _fill(self, part: str, template: str, values: dict[str, str]) -> str:
        """One pass over the template: every placeholder needs a value and every value a placeholder."""
        expected = set(_PLACEHOLDER.findall(template))
        if missing := expected - values.keys():
            raise KeyError(f"{self.ref} ({part}): missing values {sorted(missing)}")
        if unknown := values.keys() - expected:
            raise KeyError(f"{self.ref} ({part}): unknown placeholders {sorted(unknown)}")
        return _PLACEHOLDER.sub(lambda m: values[m.group(1)], template)


def placeholders(template: str) -> list[str]:
    """The slots of a template, in order of first appearance (the console shows them; code fills them)."""
    return list(dict.fromkeys(_PLACEHOLDER.findall(template)))


def load_prompt(name: str, directory: Path = PROMPTS_DIR) -> Prompt:
    text = (directory / f"{name}.md").read_text(encoding="utf-8")
    header = _VERSION.match(text)
    if header is None:
        raise ValueError(f"prompt {name}: first line must be '<!-- version: N -->'")
    parts = _SECTION.split(text)  # [preamble, "system", body, "user", body]
    if parts[1::2] != ["system", "user"]:
        raise ValueError(f"prompt {name}: needs a '<!-- system -->' then a '<!-- user -->' section")
    system, user = (_COMMENT.sub("", body).strip() for body in parts[2::2])
    notes = _NOTE.findall(parts[0][header.end() :])
    history = tuple(" ".join(entry.split()) for note in notes for entry in _NOTE_ENTRY.split(note.strip()))
    return Prompt(name=name, version=header["version"], system=system, user=user, history=history)
