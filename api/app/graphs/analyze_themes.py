"""`name_themes` node of the `analyze` graph (ARCHITECTURE §4.2, T4.2): a code-made cluster → its French name.

- The model only names. Members, sizes, counts and dates are code's (hard rule 1); the prompt forbids any
  figure about the group, and the UI shows the counts next to the text.
- What it reads: at most `REPRESENTATIVES` members, chosen by code as the closest to the cluster's centroid
  (`domain.clustering.representatives`), never an item flagged `suspicious_instruction`: a text addressed to
  an AI stays a member of its theme (evidence) but cannot steer the theme's name (hard rule 11). Each one is
  delimited and defused exactly as in extraction.
- Code checks what a schema cannot (hard rule 2): a label already taken by another theme (in the database or
  earlier in this run) is refused with the reason, on the router's single retry. Two themes that would read
  the same to the PO ("Gantt" twice) are the failure this catches.
- A cluster whose naming fails after the retry is not saved: its members stay in the residual and the next run
  forms the same cluster again (the clustering is deterministic) and retries. An unreachable provider stops
  the naming at once, as in extraction.
"""

import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable
from app.core.prompts import load_prompt
from app.graphs.analyze_extract import FeedbackItem, render_blocks

# v1 reads its own frozen prompt (v1 names feedback clusters, its user part holds `{retours}`): the file in
# `app/prompts/` is analysis v2's (ADR-069, it names groups of requests). Both go at the cutover.
PROMPT = load_prompt("name_themes", Path(__file__).resolve().parent / "v1_prompts")
MAX_SHOWN_CHARS = 1500  # per item: the dataset's longest texts fit; a pasted log cannot flood the context


class ThemeName(BaseModel):
    label: str = Field(min_length=3, max_length=80, description="2 à 6 mots, le besoin ou le problème.")
    summary: str = Field(min_length=10, max_length=500, description="Une ou deux phrases, sans chiffre.")
    user_problem: str = Field(min_length=10, max_length=400, description="La douleur, côté client.")


@dataclass(frozen=True)
class NamingReport:
    key: str  # the cluster's first member id: stable for a given clustering
    ok: bool
    attempts: int
    seconds: float
    error: str = ""


@dataclass(frozen=True)
class Naming:
    names: dict[str, ThemeName] = field(default_factory=dict)  # cluster key → name
    failed: dict[str, str] = field(default_factory=dict)  # cluster key → error, after the retry
    calls: tuple[NamingReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: clusters not attempted are not named


def label_key(label: str) -> str:
    """Case, accents, punctuation and spacing ignored: « Export PDF du Gantt » = « export pdf du gantt. »"""
    letters = unicodedata.normalize("NFKD", label.casefold())
    kept = "".join(c if c.isalnum() else " " for c in letters if not unicodedata.combining(c))
    return " ".join(kept.split())


def messages_for(members: Sequence[FeedbackItem]) -> list[BaseMessage]:
    shown = [m.model_copy(update={"text": m.text[:MAX_SHOWN_CHARS]}) for m in members]
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(retours=render_blocks(shown))),
    ]


def unique_label(taken: set[str]) -> Callable[[ThemeName], ThemeName]:
    """The code check: a label must not read the same as another theme's."""

    def check(name: ThemeName) -> ThemeName:
        clean = name.label.strip().strip(".«»\"' ")
        if label_key(clean) in taken:
            raise ValueError(
                f"le libellé « {clean} » est déjà celui d'un autre thème : "
                "nomme ce qui distingue ce groupe-ci (son besoin précis)"
            )
        return name.model_copy(update={"label": clean})

    return check


async def name_clusters(
    router: LLMRouter,
    clusters: Sequence[tuple[str, Sequence[FeedbackItem]]],
    *,
    taken_labels: Sequence[str] = (),
    on_call: Callable[[NamingReport], None] | None = None,
) -> Naming:
    """Name each `(key, representatives)` in order, one call at a time (the local server's gate)."""
    taken = {label_key(label) for label in taken_labels}
    names: dict[str, ThemeName] = {}
    failed: dict[str, str] = {}
    calls: list[NamingReport] = []
    stopped: str | None = None
    for key, members in clusters:
        if not members:
            raise ValueError(f"cluster {key}: nothing to show the model")
        t0 = time.monotonic()
        try:
            result = await router.structured(ThemeName, messages_for(members), check=unique_label(taken))
        except LLMUnavailable as e:
            stopped = str(e)
            break
        except LLMOutputError as e:
            report = NamingReport(key, False, 2, time.monotonic() - t0, str(e))
            failed[key] = report.error
        else:
            report = NamingReport(key, True, result.attempts, result.seconds)
            names[key] = result.value
            taken.add(label_key(result.value.label))
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Naming(names=names, failed=failed, calls=tuple(calls), stopped=stopped)
