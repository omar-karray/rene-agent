"""The bug sheet draft's checks and its mapping to a sheet (plan LB.2). Pure.

`check_sheet` runs on the router's single retry (rule 2: a failure is fed back to the model, in French):

- every step cites a need shown (`need`), and its **quote is the customer's exact words**: a continuous span
  of one of that need's quotes (`domain.insight.locate_quote`: tolerant only of what copying changes, quotes,
  apostrophes, spaces, case), at least `QUOTE_MIN` characters; the span kept is the customer's own
  characters, never the model's (the needs' quotes were checked against the feedback by the reading, so a
  step's quote is a span of the feedback itself);
- the module is one of the canon's, or null;
- **no customer name** in René's words (the redaction detectors, as for a story, `stories.drafting.check.
  customer_names`): the quotes are the customer's and stay as written;
- **no invented figure** in René's words (rule 1): a figure is one the request or the needs give.

`to_sheet`: the domain sheet. Code sets the facts (severity, accounts) from `BugInput.facts`, the evidence
from the needs the steps cite (rule 5), in the order first cited.
"""

from collections.abc import Callable, Collection, Iterable
from decimal import Decimal

from app.bugs.basis import BugInput
from app.bugs.drafting.schema import BugSheetDraft
from app.bugs.model import BugSheet, BugStep
from app.core.redaction import Lexicon
from app.core.text_checks import invented_numbers, numbers_in
from app.domain.insight import QUOTE_MIN, locate_quote
from app.stories.basis.model import DraftNeed
from app.stories.drafting.check import customer_names


def quote_span(quote: str, need: DraftNeed) -> str | None:
    """The customer's own span `quote` copies from one of the need's quotes; None when it copies none."""
    for said in need.quotes:
        span = locate_quote(quote, said)
        if span is not None and len(span) >= QUOTE_MIN:
            return span
    return None


def sheet_texts(draft: BugSheetDraft) -> Iterable[str]:
    """René's words in a draft (the name and figure checks read them; the quotes are the customer's)."""
    yield from (draft.title, draft.impact, draft.expected, draft.actual)
    yield from (step.action for step in draft.steps)


def source_figures(bug: BugInput) -> set[Decimal]:
    """The figures René's words may write: those of the request and of the needs shown."""
    texts = [bug.title, bug.description, *(t for n in bug.needs for t in (n.statement, *n.quotes))]
    return {x for t in texts for x in numbers_in(t)}


def _step_problems(draft: BugSheetDraft, bug: BugInput) -> list[str]:
    found = []
    shown = len(bug.needs)
    for n, step in enumerate(draft.steps, start=1):
        if not 1 <= step.need <= shown:
            found.append(f"étape {n} : le besoin {step.need} n'existe pas (les besoins vont de 1 à {shown})")
        elif quote_span(step.quote, bug.needs[step.need - 1]) is None:
            found.append(
                f"étape {n} : « {step.quote[:80]} » n'est pas un extrait des mots du client du besoin "
                f"{step.need} ; copie un seul passage continu d'une de ses citations, mot pour mot, sans le "
                "reformuler ni le couper par « … »"
            )
    return found


def check_sheet(
    bug: BugInput, modules: Collection[str], lexicon: Lexicon
) -> Callable[[BugSheetDraft], BugSheetDraft]:
    """The checks a schema cannot make, against what the draft read; `ValueError` (French) on the first
    attempt is fed back to the model once. The answer is returned with each quote snapped to the customer's
    own characters."""
    allowed = source_figures(bug)

    def check(draft: BugSheetDraft) -> BugSheetDraft:
        problems = _step_problems(draft, bug)
        if draft.module is not None and draft.module not in modules:
            problems.append(f"module « {draft.module} » inconnu : un identifiant de la liste, ou null")
        names = list(dict.fromkeys(n for t in sheet_texts(draft) for n in customer_names(t, lexicon)))
        if names:
            problems.append(
                f"la fiche nomme un client ({', '.join(f'« {n} »' for n in names)}) dans tes mots : "
                "désigne-le par son rôle (« la cheffe de projet », « le client ») ; seules les citations "
                "gardent ses mots"
            )
        invented = list(dict.fromkeys(x for t in sheet_texts(draft) for x in invented_numbers(t, allowed)))
        if invented:
            problems.append(
                f"chiffres absents de ce que tu as lu : {', '.join(invented)} ; écris sans chiffre (le code "
                "affiche la gravité et les comptes)"
            )
        if problems:
            raise ValueError(" ; ".join(problems))
        steps = [
            step.model_copy(update={"quote": quote_span(step.quote, bug.needs[step.need - 1])})
            for step in draft.steps
        ]
        return draft.model_copy(update={"steps": steps})

    return check


def to_sheet(draft: BugSheetDraft, bug: BugInput) -> BugSheet:
    """The domain sheet from a checked draft: René's words, code's facts and evidence (rule 5)."""
    cited = [bug.needs[n - 1] for n in dict.fromkeys(step.need for step in draft.steps)]
    return BugSheet(
        title=draft.title.strip().rstrip("."),
        impact=draft.impact.strip(),
        steps=tuple(
            BugStep(
                action=step.action.strip(),
                quote=step.quote,
                feedback_id=bug.needs[step.need - 1].ref.feedback_id,
            )
            for step in draft.steps
        ),
        expected=draft.expected.strip(),
        actual=draft.actual.strip(),
        module=draft.module,
        severity=bug.facts.effective,
        accounts=bug.facts.accounts,
        evidence_ids=tuple(sorted({n.ref.feedback_id for n in cited})),
        evidence_needs=tuple(n.ref for n in cited),
    )
