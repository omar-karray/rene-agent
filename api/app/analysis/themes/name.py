"""The `name_themes` step's model call (prompt `name_themes` v2). Lane T, ADR-069.

One call per new group, one at a time (the local server's gate). The model reads the group's requests, code
having picked and ordered them: at most `MAX_SHOWN_REQUESTS`, those backed by the most feedback first (ties:
request id), each with its kind, its shown title (the PO's when she set one), its description and at most
`QUOTES_PER_REQUEST` verbatim customer quote (`model.nearest_quotes`, never a flagged feedback's: rule 11). It
writes a label, a summary and 1 to 4 user problems (`model.ThemeName`). It never counts: members, sizes and
trends are code's (hard rule 1), and the UI shows them next to its words.

Code checks what a schema cannot (hard rule 2), on the router's single retry with the problem fed back:
- a label of its own: not too close to a saved theme's (the shown label) or one named earlier in the run. Too
  close = the same words once case, accents and punctuation are ignored, or the same significant words in any
  order (« Export du planning en PDF » = « Export PDF du planning »): two themes that would read the same to
  the PO are the failure this catches (v1's guard, widened to word order);
- no figure absent from what the model read (`core/text_checks.invented_numbers`).

Still wrong after the retry, the group is not saved: its requests stay unthemed and the next run forms the
same group again (grouping is deterministic) and retries (v1's rule, ADR-032). An unreachable provider stops
the naming at once and keeps what is named.

Titles and descriptions are model text written from customer words, quotes are customer words: all of it sits
in `<demande>` blocks, defused (`core/model_io.defuse`), never in the instructions.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.analysis.reading.check import statement_key
from app.analysis.themes.model import QUOTES_PER_REQUEST, ThemeGroup, ThemeName, UnthemedRequest
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, limit_of
from app.core.model_io import UNWATCHED, CallReport, Watch, defuse
from app.core.prompts import load_prompt
from app.core.text_checks import invented_numbers, numbers_in

PROMPT = load_prompt("name_themes")

MAX_SHOWN_REQUESTS = 10  # past that, more requests of one subject add words, not meaning
QUOTE_CHARS = 300
KIND_WORDS = {"bug": "bug", "feature": "fonctionnalité"}

# Words that carry no subject: labels are compared on the rest (« Export du planning » = « Export planning »).
STOP_WORDS = frozenset(
    {"a", "au", "aux", "avec", "d", "dans", "de", "des", "du", "en", "et", "l", "la", "le", "les", "par"}
    | {"pour", "sans", "sur", "un", "une"}
)


@dataclass(frozen=True)
class Naming:
    names: dict[str, ThemeName] = field(default_factory=dict)  # group key → its name
    failed: dict[str, str] = field(default_factory=dict)  # group key → error: not saved, retried next run
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: the groups not named stay unthemed
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


def shown_requests(group: ThemeGroup, limit: int = MAX_SHOWN_REQUESTS) -> list[UnthemedRequest]:
    """The requests shown to the model: those backed by the most feedback first, then by id."""
    return sorted(group.requests, key=lambda r: (-len(r.feedback_ids), r.id))[:limit]


def _quotes(request: UnthemedRequest) -> list[str]:
    return [q[:QUOTE_CHARS] for q in request.quotes[:QUOTES_PER_REQUEST]]


def render_group(group: ThemeGroup) -> str:
    """The group as delimited data: one `<demande>` block per shown request, everything in it defused."""
    blocks = []
    for request in shown_requests(group):
        lines = [
            f"Titre : {defuse(request.title)}",
            f"Description : {defuse(request.description)}",
            *(f"Extrait client : « {defuse(q)} »" for q in _quotes(request)),
        ]
        kind = KIND_WORDS.get(request.kind, KIND_WORDS["feature"])
        blocks.append(f'<demande type="{kind}">\n' + "\n".join(lines) + "\n</demande>")
    return "\n\n".join(blocks)


def messages_for(group: ThemeGroup) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(demandes=render_group(group))),
    ]


def shown_text(group: ThemeGroup) -> str:
    """The words the model read: the figures it may write."""
    parts: list[str] = []
    for request in shown_requests(group):
        parts += [request.title, request.description, *_quotes(request)]
    return "\n".join(parts)


# ── The code check ──────────────────────────────────────────────────────────────────────────────────


def label_words(label: str) -> frozenset[str]:
    """The label's significant words: case, accents, punctuation, order and small words ignored."""
    return frozenset(w for w in statement_key(label).split() if w not in STOP_WORDS)


def too_close(label: str, other: str) -> bool:
    """Two labels the PO would read as one theme: the same words, or the same significant words in any
    order."""
    words = label_words(label)
    return statement_key(label) == statement_key(other) or (bool(words) and words == label_words(other))


def clean(name: ThemeName) -> ThemeName:
    """The answer trimmed: no quotes or final full stop around the label, each problem once."""
    problems: list[str] = []
    for problem in (p.strip() for p in name.user_problems):
        if problem and statement_key(problem) not in {statement_key(p) for p in problems}:
            problems.append(problem)
    return name.model_copy(
        update={
            "label": name.label.strip().strip(".«»\"' "),
            "summary": name.summary.strip(),
            "user_problems": problems or [p.strip() for p in name.user_problems],
        }
    )


def name_problems(name: ThemeName, taken: Sequence[str], allowed: set[Decimal]) -> list[str]:
    """What a schema cannot see, in French for the retry: a label emptied by trimming, a label too close to
    another theme's, a figure absent from what the model read."""
    problems = []
    if not label_words(name.label):
        problems.append(f"le libellé « {name.label} » ne nomme aucun sujet : écris le sujet commun")
    elif clash := next((t for t in taken if too_close(name.label, t)), None):
        problems.append(
            f"le libellé « {name.label} » se lit comme celui d'un autre thème (« {clash} ») : nomme ce qui "
            "distingue ce groupe-ci, son sujet précis"
        )
    text = "\n".join([name.label, name.summary, *name.user_problems])
    if figures := invented_numbers(text, allowed):
        problems.append(
            f"chiffres absents des demandes : {', '.join(figures)} ; n'écris aucun chiffre sur le thème "
            "(le code les calcule)"
        )
    return problems


def checked_name(taken: Sequence[str], allowed: set[Decimal]) -> Callable[[ThemeName], ThemeName]:
    """The router's check: the answer cleaned, then refused with its problems (one retry)."""

    def check(name: ThemeName) -> ThemeName:
        name = clean(name)
        if problems := name_problems(name, taken, allowed):
            raise ValueError(" ; ".join(problems))
        return name

    return check


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


async def name_groups(
    router: LLMRouter,
    groups: Sequence[ThemeGroup],
    *,
    taken_labels: Sequence[str] = (),
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[ThemeGroup, ThemeName] = UNWATCHED,
) -> Naming:
    """Name each group in order; a label named here is taken for the next ones. An unreachable provider stops
    at once and keeps what is named. `watch` is told each group, and its name (None: invalid twice)."""
    taken = list(taken_labels)
    names: dict[str, ThemeName] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    for group in groups:
        if not group.requests:
            raise ValueError(f"group {group.key}: nothing to show the model")
        watch.began(group)
        t0 = time.monotonic()
        try:
            result = await router.structured(
                ThemeName, messages_for(group), check=checked_name(taken, numbers_in(shown_text(group)))
            )
        except LLMUnavailable as e:
            return Naming(names, failed, tuple(calls), stopped=str(e), stopped_limit=limit_of(e))
        except LLMOutputError as e:
            report = CallReport(group.key, False, 2, time.monotonic() - t0, str(e))
            failed[group.key] = report.error
        else:
            report = CallReport(group.key, True, result.attempts, result.seconds)
            names[group.key] = result.value
            taken.append(result.value.label)
        watch.ended(group, names.get(group.key))
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Naming(names, failed, tuple(calls))
