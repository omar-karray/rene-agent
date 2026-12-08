"""Checks that a section link's words name the section it opens, and mends them (ADR-072, ADR-079).

`wording_error` refuses a link to a wiki or docs section whose label names nothing of that section's heading
or page. `reword_links` mends such links on the answer's last attempt: the model's words stay as prose and the
link beside them takes the section's own heading, so the PO reads what the link opens.
"""

import re
from collections.abc import Collection, Mapping, Sequence

from app.assistant.refs import LINK, REF_TYPES, SECTION_TYPES, ObjectRef, name_words, parse_ref

# Words of a link's label that name nothing in particular: a label made of them alone names no section.
_PLAIN_WORDS = frozenset(
    {
        *("avec", "dans", "pour", "sans", "sont", "cette", "comme", "plus", "entre", "leur", "leurs"),
        *("tout", "tous", "toute", "toutes", "selon", "depuis", "apres", "avant", "ainsi", "aussi"),
        *("elle", "elles", "nous", "vous", "votre", "notre", "quand", "quoi", "comment", "voir", "ici"),
        *("section", "sections", "page", "pages", "wiki", "documentation", "docs", "lien", "source"),
        *("sources", "regle", "regles", "methode", "rene"),
    }
)
STEM = 5  # letters two words share to be one (« formule » and « formules », « règle » and « règles »)


def _stems(text: str) -> set[str]:
    """The words of a label that name something: folded, alphabetic, four letters at least, cut to `STEM`."""
    return {w[:STEM] for w in name_words(text) if len(w) >= 4 and w.isalpha() and w not in _PLAIN_WORDS}


def wording_error(label: str, ref: ObjectRef, sections: Mapping[ObjectRef, Sequence[str]]) -> str | None:
    """The refusal for a section link whose label names nothing of the section's heading or page (ADR-072):
    a model may cite an unrelated section as the source of a rule. None when a word matches, or when the
    label names nothing in particular (« ici », « la section »)."""
    names = sections.get(ref)
    said = _stems(label)
    if ref.type in SECTION_TYPES and names and said and not said & set().union(*map(_stems, names)):
        return (
            f"le lien [{label}]({ref}) ne nomme pas cette section : {ref} est « {names[0]} » ; écris son "
            "titre dans le lien, ou cite la section qui dit ce que tu affirmes"
        )
    return None


def reword_links(
    text: str, worded: Collection[tuple[str, ObjectRef]], sections: Mapping[ObjectRef, Sequence[str]]
) -> str:
    """Each section link whose words do not name its section, `[label](ref)`, rewritten as
    `label ([Heading](ref))` (ADR-079): the model's words stay as prose and the link beside them takes the
    section's own heading
    (`names[0]`, as the tool rendered it), so the PO reads what the link opens. The target stays as the model
    wrote it, since the check already found it among this turn's sections. Brackets in a heading are dropped,
    as they would end the link's label."""

    def mended(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2)
        ref = parse_ref(target, REF_TYPES)
        if (label, ref) not in worded:
            return match.group(0)
        heading = re.sub(r"[\[\]\n]", " ", sections[ref][0]).strip()
        return f"{label} ([{heading}]({target}))"

    return LINK.sub(mended, text)
