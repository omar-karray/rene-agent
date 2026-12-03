"""`match_backlog` node of the `analyze` graph (ARCHITECTURE §4.2, §10, T4.4): is a need already a work item?

Two stages, as ADR-014 planned and the measurement confirmed (journal T4.4, ADR-037):
- **Shortlist, code.** Each request's evidence centroid (the same in-process vectors as the themes, hard rule
  12) against the title of every work item of the live Plane project: the `SHORTLIST_SIZE` closest above
  `SHORTLIST_FLOOR` (`domain.feature_requests.shortlist`). Titles, not descriptions: a backlog item is named
  by its capability, and measured, adding the descriptions (reference stories, estimate notes) pushed the
  expected item down for recurring tasks. Below the floor nothing is asked: the request is new.
- **Judge, model.** Similarity alone cannot tell "export the whole Gantt as a PDF" from "export the visible
  Gantt as a PNG" (0.83, the closest pair of the dataset, and a different need) while Slack duplicates and the
  item fixing them sit at 0.69. The model reads the need (`feature_llm.render_need`) and the shortlisted items
  (title, state, description) and names the one that answers the same need, or none
  (`prompts/match_backlog.md`). Code checks the index is one it was shown, on the router's single retry.

What comes out (`BacklogMatch`) is stored with the request (`feature_request.backlog_match`): the shortlist
with its similarities, the verdict and its reason, so the PO sees why a request is `matched` or `new`
(hard rule 5). The match is decided once per request; a request saved while Plane was unreachable has no
match yet and the next run checks it.

Work items are text written by anyone with access to Plane (an accepted intake ticket is a customer's text):
data, delimited in `<ticket>` blocks and defused like customer text.
"""

import html
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.connectors.plane import PlaneClient, PlaneError
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable
from app.core.prompts import load_prompt
from app.core.settings import Settings
from app.domain.feature_requests import SHORTLIST_FLOOR, SHORTLIST_SIZE, Vector, shortlist
from app.graphs.analyze_extract import defuse
from app.graphs.prioritize_llm import CallReport

PROMPT = load_prompt("match_backlog")
MAX_DESCRIPTION_CHARS = 600  # per work item shown: a reference story's criteria are long and add nothing

# Plane's state groups, as the PO reads them (the judge sees the state; it does not change the verdict).
STATE_TEXT = {
    "backlog": "à faire",
    "unstarted": "prévu",
    "started": "en cours",
    "completed": "livré",
    "cancelled": "annulé",
}

_TAG = re.compile(r"<[^>]+>")


class BacklogUnavailable(Exception):
    """The backlog could not be read (Plane down, project missing): requests are saved unchecked."""


class BacklogItem(BaseModel):
    """One work item of the project, as matching reads it."""

    model_config = ConfigDict(frozen=True)

    id: str  # Plane's id: what `feature_request.plane_issue_id` stores
    ref: str  # what the PO reads in Plane, e.g. CAD-7
    external_id: str | None = None  # the canon's key (BL-07) for seeded items: what the evals compare
    title: str
    description: str = ""
    state: str = ""  # Plane's state group: backlog | unstarted | started | completed | cancelled


class Backlog(Protocol):
    async def items(self) -> list[BacklogItem]:
        """Every work item of the project; `BacklogUnavailable` if it cannot be read."""
        ...


def html_text(fragment: str | None) -> str:
    """Plane's description HTML as plain text: tags dropped, entities decoded, whitespace collapsed."""
    return " ".join(html.unescape(_TAG.sub(" ", fragment or "")).split())


class PlaneBacklog:
    """The live backlog: the work items of the project ingest reads (`PLANE_PROJECT`). A client per read, so
    nothing stays open between runs."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _client(self) -> PlaneClient:
        return PlaneClient.from_settings(self._settings)

    async def items(self) -> list[BacklogItem]:
        identifier = self._settings.plane_project
        try:
            async with self._client() as plane:
                project = next((p for p in await plane.projects() if p.identifier == identifier), None)
                if project is None:
                    raise BacklogUnavailable(f"no project {identifier!r} in the Plane workspace")
                groups = {s.id: s.group for s in await plane.states(project.id)}
                items = await plane.work_items(project.id)
        except PlaneError as e:
            raise BacklogUnavailable(str(e)) from e
        return [
            BacklogItem(
                id=w.id,
                ref=f"{identifier}-{w.sequence_id}",
                external_id=w.external_id,
                title=w.name,
                description=html_text(w.description_html),
                state=groups.get(w.state or "", ""),
            )
            for w in sorted(items, key=lambda w: w.sequence_id)
        ]


# ── What is stored ──────────────────────────────────────────────────────────────────────────────────


class Shortlisted(BaseModel):
    id: str
    ref: str
    external_id: str | None
    title: str
    similarity: float


class BacklogMatch(BaseModel):
    """The backlog check of one request, as `feature_request.backlog_match` keeps it (French reason)."""

    shortlist: list[Shortlisted]  # what the judge was shown, best first; empty: nothing above the floor
    floor: float
    work_item_id: str | None  # the matched item; None: a new need
    reason: str  # the judge's justification, or why no judge was asked

    @property
    def matched(self) -> Shortlisted | None:
        return next((s for s in self.shortlist if s.id == self.work_item_id), None)


class BacklogVerdict(BaseModel):
    justification: str = Field(
        min_length=10,
        max_length=500,
        description="Ce que demande le besoin, ce que fait le ticket choisi ou pourquoi aucun ne convient.",
    )
    ticket: int = Field(ge=0, description="L'index du ticket qui répond au même besoin, 0 si aucun.")


NO_CANDIDATE = "Aucun ticket du backlog n'est assez proche de ce besoin : c'est une demande nouvelle."


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Need:
    """A request to match: its key (draft key or saved request), its evidence centroid and its brief."""

    key: str
    centroid: Vector
    brief: str  # `render_need` / `render_known`: delimited data


@dataclass(frozen=True)
class Matching:
    matches: dict[str, BacklogMatch] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # key → error after the retry: checked next run
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None


def render_tickets(items: Sequence[BacklogItem]) -> str:
    blocks = []
    for n, item in enumerate(items, start=1):
        state = STATE_TEXT.get(item.state, item.state or "inconnu")
        description = item.description[:MAX_DESCRIPTION_CHARS]
        body = f"Titre : {defuse(item.title)}"
        if description:
            body += f"\nDescription : {defuse(description)}"
        blocks.append(f'<ticket index="{n}" etat="{state}">\n{body}\n</ticket>')
    return "\n\n".join(blocks)


def messages_for(need: Need, items: Sequence[BacklogItem]) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(besoin=need.brief, tickets=render_tickets(items))),
    ]


def valid_ticket(shown: int) -> Callable[[BacklogVerdict], BacklogVerdict]:
    def check(verdict: BacklogVerdict) -> BacklogVerdict:
        if verdict.ticket > shown:
            raise ValueError(
                f"ticket {verdict.ticket} : il n'y a que les tickets d'index 1 à {shown} ; "
                "réponds par l'index d'un ticket reçu, ou 0 si aucun ne répond au même besoin"
            )
        return verdict.model_copy(update={"justification": verdict.justification.strip()})

    return check


async def match_needs(
    router: LLMRouter,
    needs: Sequence[Need],
    items: Sequence[BacklogItem],
    vectors: Sequence[Vector],
    *,
    size: int = SHORTLIST_SIZE,
    floor: float = SHORTLIST_FLOOR,
    on_call: Callable[[CallReport], None] | None = None,
) -> Matching:
    """Shortlist each need by code, then one judge call per need with a shortlist, one call at a time."""
    if len(items) != len(vectors):
        raise ValueError(f"{len(items)} work items for {len(vectors)} vectors")
    matches: dict[str, BacklogMatch] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    for need in needs:
        picked = shortlist(need.centroid, vectors, size=size, floor=floor)
        shown = [items[i] for i, _ in picked]
        listed = [
            Shortlisted(id=i.id, ref=i.ref, external_id=i.external_id, title=i.title, similarity=s)
            for i, (_, s) in zip(shown, picked, strict=True)
        ]
        if not shown:
            matches[need.key] = BacklogMatch(
                shortlist=[], floor=floor, work_item_id=None, reason=NO_CANDIDATE
            )
            continue
        t0 = time.monotonic()
        try:
            result = await router.structured(
                BacklogVerdict, messages_for(need, shown), check=valid_ticket(len(shown))
            )
        except LLMUnavailable as e:
            return Matching(matches, failed, tuple(calls), stopped=str(e))
        except LLMOutputError as e:
            report = CallReport(need.key, False, 2, time.monotonic() - t0, str(e))
            failed[need.key] = report.error
        else:
            verdict = result.value
            report = CallReport(need.key, True, result.attempts, result.seconds)
            matches[need.key] = BacklogMatch(
                shortlist=listed,
                floor=floor,
                work_item_id=shown[verdict.ticket - 1].id if verdict.ticket else None,
                reason=verdict.justification,
            )
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Matching(matches, failed, tuple(calls))
