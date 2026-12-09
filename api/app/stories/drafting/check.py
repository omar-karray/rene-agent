"""The draft's checks and its mapping to a story (S1; review D1, D2, D10). Pure.

- `check_draft` (on the router's single retry, French errors): the persona is the canon's; every citation is a
  shown need; the problem number is one shown, or null; no two criteria alike (v1's normalised compare);
  **no customer name** in the text (D10: the redaction detectors of `core/redaction.py` run on the drafted
  text; the masker restores names in a cloud answer and the local path is unmasked, so the prompt alone does
  not hold); **no invented figure** (T9.8, hard rule 1: every figure of the text is one the model read in the
  request, the theme's problems, the needs' statements and quotes, the wiki headings or the modules,
  `source_figures`; the prompt's own rule text and the format example are not sources).
- `to_story`: the answer as a `UserStory`; code sets `persona_id`, `evidence_needs` (the cited needs),
  `evidence_ids` (their distinct feedback ids, as text: René's card and the Plane line read feedback ids),
  `problem` (the text of the number named) and `module` (the cited needs' majority module, ties by name).

The name check reads the lexicon the cloud masker reads (`core/pii_sources.py`: our people, the customer
organisations, their domains) plus the e-mail and phone patterns; a URL is not a name and is left to the
critic. A placeholder the masker did not restore (« [PERSONNE_3] ») stands for a name: refused too.
"""

import unicodedata
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Sequence
from decimal import Decimal

from app.core.model_io import check_citations
from app.core.redaction import PLACEHOLDER, Lexicon
from app.core.text_checks import invented_numbers, numbers_in
from app.stories.basis.model import DraftNeed, StoryInput
from app.stories.basis.problems import check_problem, chosen_problem
from app.stories.drafting.schema import StoryDraft
from app.stories.model import UserStory

NAME_KINDS = frozenset({"PERSONNE", "ORGANISATION", "EMAIL", "TELEPHONE"})


def customer_names(text: str, lexicon: Lexicon) -> list[str]:
    """The customer names, e-mails and phone numbers the redaction detectors find in a drafted text, as
    written, once each, in order."""
    found = [f.text for f in lexicon.find(text) if f.kind in NAME_KINDS]
    found += [m.group(0) for m in PLACEHOLDER.finditer(text)]
    return list(dict.fromkeys(found))


def draft_texts(draft: StoryDraft) -> Iterable[str]:
    """Every text the model wrote in a draft (what the name check reads)."""
    yield from (draft.title, draft.as_a, draft.i_want, draft.so_that)
    for criterion in draft.acceptance_criteria:
        yield from (criterion.given, criterion.when, criterion.then)
    yield from (*draft.out_of_scope, *draft.dependencies, *draft.open_questions)


def source_figures(story_input: StoryInput, modules: str) -> set[Decimal]:
    """The figures a draft may write: those of what it read as sources (the request, the theme's problems,
    the needs' statements and quotes, the cited wiki headings, the modules)."""
    texts = [
        story_input.title,
        story_input.description,
        *story_input.problems,
        *story_input.headings,
        modules,
    ]
    texts += [t for n in story_input.needs for t in (n.statement, *n.quotes)]
    return {x for t in texts for x in numbers_in(t)}


def _key(text: str) -> str:
    """Case, accents, punctuation and spacing ignored, to tell two criteria that say the same thing."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    kept = "".join(c if c.isalnum() else " " for c in letters if not unicodedata.combining(c))
    return " ".join(kept.split())


def check_draft(
    shown: int,
    problems: int,
    persona_ids: Collection[str],
    lexicon: Lexicon,
    figures: Collection[Decimal] = frozenset(),
) -> Callable[[StoryDraft], StoryDraft]:
    """The checks a schema cannot make; a failure is fed back to the model on the single retry. `shown`: the
    needs shown; `problems`: the theme's problems shown; `lexicon`: the names the text must not hold;
    `figures`: the only figures the text may write (`source_figures`)."""
    allowed = set(figures)

    def check(draft: StoryDraft) -> StoryDraft:
        persona = draft.persona.strip().strip("[]").strip().casefold()
        if persona not in persona_ids:
            raise ValueError(
                f"persona « {draft.persona} » inconnu : choisis un identifiant parmi "
                f"{', '.join(sorted(persona_ids))}"
            )
        cited = check_citations(draft.cited, shown)
        check_problem(draft.problem, problems)
        seen: set[str] = set()
        for criterion in draft.acceptance_criteria:
            key = _key(f"{criterion.given} {criterion.when} {criterion.then}")
            if key in seen:
                raise ValueError(
                    "deux critères d'acceptation disent la même chose : un critère, un comportement"
                )
            seen.add(key)
        names = list(dict.fromkeys(n for text in draft_texts(draft) for n in customer_names(text, lexicon)))
        if names:
            raise ValueError(
                f"la story nomme un client ({', '.join(f'« {n} »' for n in names)}) : retire tout nom de "
                "personne ou d'entreprise cliente, toute adresse e-mail et tout numéro de téléphone ; "
                "désigne-les par leur rôle (« la cheffe de projet », « le client »)"
            )
        invented = list(
            dict.fromkeys(x for text in draft_texts(draft) for x in invented_numbers(text, allowed))
        )
        if invented:
            raise ValueError(
                f"chiffres absents de ce que tu as lu : {', '.join(invented)} ; écris sans chiffre, ou avec "
                "un chiffre que les besoins, la demande ou la documentation donnent tels quels"
            )
        return draft.model_copy(update={"persona": persona, "cited": cited})

    return check


def majority_module(needs: Sequence[DraftNeed]) -> str | None:
    """The module most of these needs are about (ties by name); None when none names one."""
    counts = Counter(n.module for n in needs if n.module)
    if not counts:
        return None
    return min(counts, key=lambda module: (-counts[module], module))


def to_story(draft: StoryDraft, shown: Sequence[DraftNeed], problems: Sequence[str]) -> UserStory:
    """The domain story from a checked draft: the model's text, and what code sets (rule 5)."""
    cited = [shown[n - 1] for n in dict.fromkeys(draft.cited)]
    return UserStory(
        title=draft.title.strip().rstrip("."),
        persona_id=draft.persona,
        as_a=draft.as_a.strip(),
        i_want=draft.i_want.strip(),
        so_that=draft.so_that.strip().rstrip("."),
        acceptance_criteria=tuple(draft.acceptance_criteria),
        out_of_scope=tuple(draft.out_of_scope),
        dependencies=tuple(draft.dependencies),
        open_questions=tuple(draft.open_questions),
        evidence_ids=tuple(dict.fromkeys(str(n.ref.feedback_id) for n in cited)),
        evidence_needs=tuple(n.ref for n in cited),
        problem=chosen_problem(draft.problem, problems),
        module=majority_module(cited),
    )
