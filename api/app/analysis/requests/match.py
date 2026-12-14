"""`match_to_backlog` node of the `analyze` graph (ARCHITECTURE §4.2, §10, T4.4, TR.2): is a need already a
work item?

Two stages, as ADR-014 planned and the measurement confirmed (journal T4.4, ADR-037):
- **Candidates, code.** Each request's evidence centroid (the same vectors as the themes, from the configured
  embedder, hard rule 12) against the title of every work item of the live Plane project: the `SHORTLIST_SIZE`
  closest above `SHORTLIST_FLOOR`, plus the work item a request's comments sit under, whatever its similarity,
  with a count (`domain.requests.candidates`). Titles, not descriptions: a backlog item is named by its
  capability, and measured, adding the descriptions pushed the expected item down for recurring tasks. Nothing
  to show: the request is new, no call.
- **Judge, model; decision, code.** Similarity alone cannot tell "export the whole Gantt as a PDF" from
  "export the visible Gantt as a PNG" (0.83, the closest pair of the dataset, and a different need) while
  Slack duplicates and the item fixing them sit at 0.69. The model reads the request (`backlog.brief_of`:
  kind, title, description) and every candidate (title, state, description, the parent hint) and says how
  each relates to it (`prompts/match_to_backlog.md` v4: same need, covers it, part of it, a neighbour,
  different). Code checks it judged every ticket it was shown, once, on the router's single retry, then
  decides (`decide`): the only same need, else the only ticket covering it; a tie or nothing is a new need.

The parent hint (TR.2): G1's misses were thread replies (« Pareil chez nous », « +1 ») that name no subject
of their own: their subject is the ticket they sit under. The judge is told so as a count computed by code
(« 1 des 1 retours de cette demande sont des commentaires sous ce ticket »), never as a match: customers also
comment under a ticket to say it does not answer them (the Gantt PDF comments under the PNG export).

What comes out (`BacklogMatch`) is stored with the request (`request.backlog_match`): the candidates
with their similarities and hints, each relation and its reason, the decision, so the PO sees why a request
is `matched` or `new` (hard rule 5). A v1 row (no relations) still loads. The match is decided once per
request; a request saved while Plane was unreachable has no match yet and the next run checks it.

Work items are text written by anyone with access to Plane (an accepted intake ticket is a customer's text):
data, delimited in `<ticket>` blocks and defused like customer text.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.analysis.requests.brief import render_known, render_need
from app.connectors.plane import PlaneClient, PlaneError, html_text
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, limit_of
from app.core.model_io import UNWATCHED, CallReport, Watch, defuse
from app.core.prompts import load_prompt
from app.core.settings import Settings
from app.domain.requests import (
    MATCHING,
    PARENT_LIMIT,
    RELATIONS,
    SHORTLIST_FLOOR,
    SHORTLIST_SIZE,
    Candidate,
    Draft,
    KnownRequest,
    Relation,
    Vector,
    Voice,
    candidates,
    comments_under,
    decide,
)

PROMPT = load_prompt("match_to_backlog")
MAX_DESCRIPTION_CHARS = 600  # per work item shown: a reference story's criteria are long and add nothing

# Plane's state groups, as the PO reads them (the judge sees the state; it does not change the verdict).
STATE_TEXT = {
    "backlog": "à faire",
    "unstarted": "prévu",
    "started": "en cours",
    "completed": "livré",
    "cancelled": "annulé",
}


class BacklogUnavailable(Exception):
    """The backlog could not be read (Plane down, project missing): requests are saved unchecked."""


class BacklogItem(BaseModel):
    """One work item of the project, as matching reads it."""

    model_config = ConfigDict(frozen=True)

    id: str  # Plane's id: what `request.plane_issue_id` stores
    ref: str  # what the PO reads in Plane, e.g. CAD-7
    external_id: str | None = None  # the canon's key (BL-07) for seeded items: what the evals compare
    external_source: str | None = None  # who wrote it: `cadenza-seed`, `po-copilot` (our approved stories)
    title: str
    description: str = ""
    state: str = ""  # Plane's state group: backlog | unstarted | started | completed | cancelled
    comment_ids: tuple[
        str, ...
    ] = ()  # the comments under it: a customer's comment is a feedback's source_ref


class Backlog(Protocol):
    async def items(self) -> list[BacklogItem]:
        """Every work item of the project; `BacklogUnavailable` if it cannot be read."""
        ...


class PlaneBacklog:
    """The live backlog: the work items of the project ingest reads (`PLANE_PROJECT`), each with the ids of
    the comments under it (one read per item, as ingest does). A client per read: nothing stays open."""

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
                items = sorted(await plane.work_items(project.id), key=lambda w: w.sequence_id)
                comments = {w.id: [c.id for c in await plane.comments(project.id, w.id)] for w in items}
        except PlaneError as e:
            raise BacklogUnavailable(str(e)) from e
        return [
            BacklogItem(
                id=w.id,
                ref=f"{identifier}-{w.sequence_id}",
                external_id=w.external_id,
                external_source=w.external_source,
                title=w.name,
                description=html_text(w.description_html),
                state=groups.get(w.state or "", ""),
                comment_ids=tuple(comments[w.id]),
            )
            for w in items
        ]


# ── What is stored ──────────────────────────────────────────────────────────────────────────────────


class Shortlisted(BaseModel):
    id: str
    ref: str
    external_id: str | None
    title: str
    similarity: float
    under: int = 0  # the request's items that are comments under it: the parent hint shown (v2)
    hinted: bool = False  # shown for the hint only, not for its similarity (v2)


class Judged(BaseModel):
    """What the judge said of one shown work item (v2)."""

    id: str
    relation: Relation
    justification: str


class BacklogMatch(BaseModel):
    """The backlog check of one request, as `request.backlog_match` keeps it (French reason). A row
    written by v1 has no relations, no need and no prompt: it loads with their defaults."""

    shortlist: list[Shortlisted]  # what the judge was shown, best first; empty: nothing to show
    floor: float
    work_item_id: str | None  # the matched item; None: a new need
    reason: str  # why: the matched ticket's justification, or why none was matched
    need: str | None = None  # the need as the judge restated it
    relations: list[Judged] = []  # one per shown item, in shortlist order
    prompt: str | None = None  # `match_to_backlog v4`: which judge decided

    @property
    def matched(self) -> Shortlisted | None:
        return next((s for s in self.shortlist if s.id == self.work_item_id), None)


class TicketVerdict(BaseModel):
    index: int = Field(ge=1, description="L'index du ticket jugé, tel que reçu.")
    justification: str = Field(
        min_length=10,
        max_length=400,
        description="Ce que ferait ce ticket une fois livré, au regard du besoin. Sans chiffre.",
    )
    relation: Relation = Field(description="Le lien entre ce ticket et le besoin, selon les définitions.")


class MatchVerdict(BaseModel):
    besoin: str = Field(
        min_length=10,
        max_length=300,
        description="Ce que demandent les clients, en une phrase, sans chiffre.",
    )
    candidats: list[TicketVerdict] = Field(description="Un avis par ticket reçu, chacun une fois.")


NO_CANDIDATE = "Aucun ticket du backlog n'est assez proche de ce besoin : c'est une demande nouvelle."


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Need:
    """A request to match: its key (draft key or saved request), its evidence centroid, its brief, and the
    comment ids among the evidence the judge reads (the parent hint counts them)."""

    key: str
    centroid: Vector
    brief: str  # `render_need` / `render_known`: delimited data
    comment_refs: tuple[str | None, ...] = ()  # one per item shown: its comment id, None if not a comment

    @property
    def voices(self) -> int:
        return len(self.comment_refs)


def _refs(voices: Sequence[Voice]) -> tuple[str | None, ...]:
    return tuple(v.comment_ref for v in voices if not v.suspicious)


def need_of(draft: Draft) -> Need:
    return Need(draft.key, draft.centroid, render_need(draft), _refs(draft.evidence))


def need_of_known(request: KnownRequest, key: str) -> Need:
    return Need(key, request.centroid, render_known(request), _refs(request.evidence))


@dataclass(frozen=True)
class Matching:
    matches: dict[str, BacklogMatch] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # key → error after the retry: checked next run
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )


def hint_text(under: int, voices: int) -> str:
    """The parent hint, written by code: a count, never a verdict."""
    return f"Indice : {under} des {voices} retours de cette demande sont des commentaires sous ce ticket."


def render_tickets(items: Sequence[BacklogItem], hints: Sequence[int] = (), voices: int = 0) -> str:
    """The tickets as delimited data, numbered from 1; `hints[n]`: the request's comments under ticket n+1."""
    blocks = []
    for n, item in enumerate(items, start=1):
        state = STATE_TEXT.get(item.state, item.state or "inconnu")
        description = item.description[:MAX_DESCRIPTION_CHARS]
        body = f"Titre : {defuse(item.title)}"
        if description:
            body += f"\nDescription : {defuse(description)}"
        under = hints[n - 1] if n <= len(hints) else 0
        if under:
            body += f"\n{hint_text(under, voices)}"
        blocks.append(f'<ticket index="{n}" etat="{state}">\n{body}\n</ticket>')
    return "\n\n".join(blocks)


def messages_for(need: Need, items: Sequence[BacklogItem], hints: Sequence[int] = ()) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(
            PROMPT.render_user(besoin=need.brief, tickets=render_tickets(items, hints, need.voices))
        ),
    ]


def valid_verdict(shown: int) -> Callable[[MatchVerdict], MatchVerdict]:
    """One verdict per ticket shown (indices 1..shown), each once, in index order once checked."""

    def check(verdict: MatchVerdict) -> MatchVerdict:
        given = [c.index for c in verdict.candidats]
        expected = set(range(1, shown + 1))
        missing = sorted(expected - set(given))
        unknown = sorted(set(given) - expected)
        twice = sorted({i for i in given if given.count(i) > 1})
        if missing or unknown or twice:
            problems = [
                f"{label} {values}"
                for label, values in (("manquent", missing), ("inconnus", unknown), ("en double", twice))
                if values
            ]
            raise ValueError(
                f"il faut un avis par ticket reçu, index 1 à {shown}, chacun une fois : "
                + " ; ".join(problems)
            )
        judged = sorted(
            (c.model_copy(update={"justification": c.justification.strip()}) for c in verdict.candidats),
            key=lambda c: c.index,
        )
        return MatchVerdict(besoin=verdict.besoin.strip(), candidats=judged)

    return check


_PRUDENCE = RELATIONS  # closest to the need first


def decided(
    verdict: MatchVerdict, shown: Sequence[BacklogItem], picked: Sequence[Candidate], floor: float
) -> BacklogMatch:
    """The stored check of one judged request: code decides from the relations (`domain.decide`)."""
    relations = [c.relation for c in verdict.candidats]
    winner = decide(relations)
    deciding = next((r for r in MATCHING if r in relations), None)  # several of it, when no winner: a tie
    if winner is not None:
        reason = verdict.candidats[winner].justification
    elif deciding is not None:
        tied = ", ".join(shown[n].ref for n, r in enumerate(relations) if r == deciding)
        reason = (
            f"Plusieurs tickets répondent à ce besoin selon le juge ({tied}) : "
            "c'est à la PO de choisir lequel relier."
        )
    else:  # the ticket closest to the need, by relation then shortlist order, says why it is not the one
        n = min(range(len(relations)), key=lambda n: (_PRUDENCE.index(relations[n]), n))
        reason = f"Aucun ticket ne répond à ce besoin. {shown[n].ref} : {verdict.candidats[n].justification}"
    return BacklogMatch(
        shortlist=[
            Shortlisted(
                id=i.id,
                ref=i.ref,
                external_id=i.external_id,
                title=i.title,
                similarity=c.similarity,
                under=c.under,
                hinted=c.hinted,
            )
            for i, c in zip(shown, picked, strict=True)
        ],
        floor=floor,
        work_item_id=shown[winner].id if winner is not None else None,
        reason=reason,
        need=verdict.besoin,
        relations=[
            Judged(id=i.id, relation=c.relation, justification=c.justification)
            for i, c in zip(shown, verdict.candidats, strict=True)
        ],
        prompt=PROMPT.ref,
    )


async def match_needs(
    router: LLMRouter,
    needs: Sequence[Need],
    items: Sequence[BacklogItem],
    vectors: Sequence[Vector],
    *,
    size: int = SHORTLIST_SIZE,
    floor: float = SHORTLIST_FLOOR,
    parent_limit: int = PARENT_LIMIT,
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[str, BacklogMatch] = UNWATCHED,
) -> Matching:
    """Candidates for each need by code, then one judge call per need with candidates, one at a time; `watch`
    is told each need by its key, and its match (None: judged invalid twice)."""
    if len(items) != len(vectors):
        raise ValueError(f"{len(items)} work items for {len(vectors)} vectors")
    comments = [set(i.comment_ids) for i in items]
    matches: dict[str, BacklogMatch] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    for need in needs:
        watch.began(need.key)
        under = comments_under(need.comment_refs, comments)
        picked = candidates(need.centroid, vectors, under, size=size, floor=floor, parent_limit=parent_limit)
        if not picked:
            matches[need.key] = BacklogMatch(
                shortlist=[], floor=floor, work_item_id=None, reason=NO_CANDIDATE, prompt=PROMPT.ref
            )
            watch.ended(need.key, matches[need.key])
            continue
        shown = [items[c.index] for c in picked]
        t0 = time.monotonic()
        try:
            result = await router.structured(
                MatchVerdict,
                messages_for(need, shown, [c.under for c in picked]),
                check=valid_verdict(len(shown)),
            )
        except LLMUnavailable as e:
            return Matching(matches, failed, tuple(calls), stopped=str(e), stopped_limit=limit_of(e))
        except LLMOutputError as e:
            report = CallReport(need.key, False, 2, time.monotonic() - t0, str(e))
            failed[need.key] = report.error
        else:
            report = CallReport(need.key, True, result.attempts, result.seconds)
            matches[need.key] = decided(result.value, shown, picked, floor)
        watch.ended(need.key, matches.get(need.key))
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Matching(matches, failed, tuple(calls))


# ── What a run reports (G1: the drafts are scored before the fold) ──────────────────────────────────


class DraftCheck(BaseModel):
    """One draft's backlog decision, as the run's stats keep it: the e2e scores the judge on these, before
    `fold_by_backlog` merges a matched residual into the request holding its work item."""

    key: str
    evidence: list[str]  # feedback ids
    work_item_id: str | None
    shortlist: list[str]  # work item ids shown to the judge, best first
    hinted: list[str] = []  # those shown with a parent hint (comments under them)


def draft_checks(drafts: Sequence[Draft], matches: Mapping[str, BacklogMatch]) -> list[DraftCheck]:
    return [
        DraftCheck(
            key=d.key,
            evidence=[v.feedback_id for v in d.evidence],
            work_item_id=m.work_item_id,
            shortlist=[s.id for s in m.shortlist],
            hinted=[s.id for s in m.shortlist if s.under],
        )
        for d in drafts
        if (m := matches.get(d.key)) is not None
    ]
