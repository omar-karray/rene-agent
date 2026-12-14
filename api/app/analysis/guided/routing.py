"""Step 2 of the two-step analysis (ADR-127, the analysis-flow board 4, pick A): where each need of one
feedback goes, one route per need on one card. Pure: no I/O, no model.

Once the PO validated the needs (step 1), René proposes a route for each need still in play (no request, not
« sans suite », a verdict that asks for one; « plus tard » ones included: a partial feedback comes back for
them):

- **an existing request** (`request`): the one clustering would join it to (`requests/group.attach`, the
  automated run's rule);
- **a new request** (`new`): one René wrote for it, feature or bug, his title (`requests/write`); two needs of
  the feedback may share one (`draft`, its place in `Drafted`);
- **nowhere for now** (`later`): no request close and none written (`no_request`), or the feedback is flagged
  and no model writes from its words (`flagged`, rule 11).

Each route also names the nearest saved request of its kind (`near`, code's cosine), shown as « peut
rejoindre REQ-306 » whether René chose it or not. The PO may answer each need otherwise before validating
(`choose`): another request (the @ search), a new request of theirs (kind and title; René's words for it are
the need's own statement until they type theirs), « plus tard » or « sans suite »; the theme, optional, for a
new request. Their choice is kept beside René's (`chosen`), so the card shows both and the log says whose each
route was. « Valider » applies each need's final route (`applied`): René's as he proposed it, the PO's as they
chose it.
"""

from collections.abc import Mapping, Sequence
from typing import Literal, Self

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.requests.model import OpenNeed, WrittenRequest
from app.analysis.requests.place import Placement
from app.analysis.requests.store import SavedRequest
from app.domain.clustering import unit
from app.domain.vocabulary import AsideWhy, NeedKind

RouteTo = Literal["request", "new", "later", "excluded"]
MAX_TITLE = 300  # a request's title, as `create` takes it


class Route(BaseModel):
    """Where one need goes: a saved request (`request`), a new request (`kind`, `title`; `draft`: René's
    written request it shares with other needs, None for the PO's own; `theme`: optional), or nowhere for now,
    « plus tard » or « sans suite » (`why`: René's reason when the route is his)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    to: RouteTo
    request: int | None = None
    kind: NeedKind | None = None
    title: str | None = Field(default=None, max_length=MAX_TITLE)
    draft: int | None = None
    theme: int | None = None
    why: AsideWhy | None = None

    @model_validator(mode="after")
    def _fields_with_their_destination(self) -> Self:
        if (self.request is not None) != (self.to == "request"):
            raise ValueError("a request comes with `request`, and only with it")
        new = self.to == "new"
        if (self.kind is not None) != new or (self.title is not None) != new:
            raise ValueError("a kind and a title come with `new`, and only with it")
        if not new and (self.draft is not None or self.theme is not None):
            raise ValueError("a draft or a theme come with `new` only")
        if self.why is not None and self.to != "later":
            raise ValueError("a why comes with `later` only")
        return self


class Drafted(BaseModel):
    """A request René wrote for some of the feedback's needs (`requests/write`), as the card proposes it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: NeedKind
    title: str
    description: str
    needs: tuple[int, ...]
    recovered: bool = False  # code completed it after the model's retry failed


class NeedRoute(BaseModel):
    """One need's line on the card: its id and number in the reading, the nearest saved request, René's route
    and why (one sentence, his; None: not written), and the PO's own choice when they changed it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    need: int
    n: int  # its number in the reading, from 1
    near: int | None = None
    suggested: Route
    chosen: Route | None = None
    why: str | None = None

    @property
    def final(self) -> Route:
        """The route « Valider » applies: the PO's when they chose one, else René's."""
        return self.chosen or self.suggested

    @property
    def by_rene(self) -> bool:
        return self.chosen is None


class RouteChoice(BaseModel):
    """The PO's answer for one need (the routes card, or the panel): `to`, and what that destination takes:
    the request (`request`), the new request's kind and title (both optional: René's draft, or the need's
    own kind and words), its theme."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    need: int
    to: RouteTo
    request: int | None = None
    kind: NeedKind | None = None
    title: str | None = Field(default=None, min_length=1, max_length=MAX_TITLE)
    theme: int | None = None

    @model_validator(mode="after")
    def _fields_with_their_destination(self) -> Self:
        if (self.request is not None) != (self.to == "request"):
            raise ValueError("a request comes with `request`, and only with it")
        if self.to != "new" and (self.kind is not None or self.title is not None or self.theme is not None):
            raise ValueError("a kind, a title or a theme come with `new` only")
        return self


class RouteRefused(ValueError):
    """A choice for a need the card does not route."""


# ── René's routes ───────────────────────────────────────────────────────────────────────────────────


def nearest(needs: Sequence[OpenNeed], saved: Sequence[SavedRequest]) -> dict[int, int]:
    """Each need's nearest saved request of its kind: the highest mean cosine similarity to the request's
    needs (the measure `group.attach` joins on), the lowest id on a tie; a need with no request of its kind
    has none. Same input in any order → same result."""
    found: dict[int, int] = {}
    for need in needs:
        best: tuple[float, int] | None = None
        mine = np.asarray([need.vector], dtype=np.float64)
        for request in sorted(saved, key=lambda r: r.id):
            if request.kind != need.kind or not request.need_vectors:
                continue
            members = unit(np.asarray(request.need_vectors, dtype=np.float64))
            score = float((unit(mine) @ members.T).mean())
            if best is None or score > best[0] + 1e-12:
                best = (score, request.id)
        if best is not None:
            found[need.id] = best[1]
    return found


def drafted_of(written: Sequence[WrittenRequest]) -> list[Drafted]:
    return [
        Drafted(
            kind=r.kind, title=r.title, description=r.description, needs=r.need_ids, recovered=r.recovered
        )
        for r in written
    ]


def routes_of(placement: Placement, near: Mapping[int, int], positions: Mapping[int, int]) -> list[NeedRoute]:
    """René's route for each need placed, in reading order (`positions`: need id → its place, from 0): the
    request it joins, the new request written for it, or « plus tard » with his reason."""
    joined = {n: request for request, ids in placement.joins.items() for n in ids}
    written = {n: i for i, r in enumerate(placement.writing.written) for n in r.need_ids}
    routes = []
    for need in sorted(placement.needs, key=lambda n: (positions.get(n.id, 0), n.id)):
        if need.id in joined:
            route = Route(to="request", request=joined[need.id])
        elif need.id in written:
            draft = placement.writing.written[written[need.id]]
            route = Route(to="new", kind=draft.kind, title=draft.title, draft=written[need.id])
        else:
            route = Route(to="later", why="flagged" if need.suspicious else "no_request")
        near_one = joined.get(need.id, near.get(need.id))
        routes.append(
            NeedRoute(need=need.id, n=positions.get(need.id, 0) + 1, near=near_one, suggested=route)
        )
    return routes


# ── The PO's choices ────────────────────────────────────────────────────────────────────────────────


def choose(
    routes: Sequence[NeedRoute], choice: RouteChoice, needs: Mapping[int, tuple[str, NeedKind]]
) -> list[NeedRoute]:
    """The routes with the PO's answer for one need: kept beside René's, or cleared when it is his again
    (`needs`: need id → the sentence shown and its kind). `RouteRefused` for a need the card does not
    route."""
    found = next((r for r in routes if r.need == choice.need), None)
    if found is None or found.need not in needs:
        raise RouteRefused(f"need {choice.need} is not on this card")
    route = _route_of(found, choice, needs[found.need])
    chosen = None if route == found.suggested else route
    return [r.model_copy(update={"chosen": chosen}) if r.need == choice.need else r for r in routes]


def _route_of(found: NeedRoute, choice: RouteChoice, need: tuple[str, NeedKind]) -> Route:
    """A new request keeps the one the card shows (René's draft, or the PO's earlier answer) but what the PO
    gives now; with none, the need's own kind and words, as René read them. It stays René's draft while it
    keeps his kind (a need the PO makes a bug leaves his feature draft for a request of its own)."""
    if choice.to == "request":
        return Route(to="request", request=choice.request)
    if choice.to in ("later", "excluded"):
        # René's own « plus tard » keeps his why when the PO picks it back
        why = found.suggested.why if choice.to == "later" and found.suggested.to == "later" else None
        return Route(to=choice.to, why=why)
    words, own_kind = need
    rene = found.suggested if found.suggested.to == "new" else None
    shown = found.final if found.final.to == "new" else rene
    kind = choice.kind or (shown.kind if shown is not None else None) or own_kind
    title = choice.title or (shown.title if shown is not None else None) or words
    theme = choice.theme if choice.theme is not None else (shown.theme if shown is not None else None)
    draft = rene.draft if rene is not None and kind == rene.kind else None
    return Route(to="new", kind=kind, title=" ".join(title.split())[:MAX_TITLE], draft=draft, theme=theme)


# ── What « Valider » applies ────────────────────────────────────────────────────────────────────────


class NewOne(BaseModel):
    """A request to create on « Valider »: René's draft for the needs that kept it (`draft`; `own`: the PO's
    title over his, when they typed one), or the PO's own (`draft` None: their kind and title)."""

    model_config = ConfigDict(frozen=True)

    needs: tuple[int, ...]
    kind: NeedKind
    title: str
    description: str
    theme: int | None
    draft: int | None
    own: str | None = None


def new_requests(routes: Sequence[NeedRoute], drafted: Sequence[Drafted]) -> list[NewOne]:
    """The requests « Valider » creates, René's drafts first in writing order, then the PO's own in reading
    order. A draft kept by some of its needs only is created for those; its title the PO's when they typed
    one for any of them (the first in reading order), its theme the first chosen."""
    made: list[NewOne] = []
    for i, draft in enumerate(drafted):
        kept = [r for r in routes if r.final.to == "new" and r.final.draft == i]
        if not kept:
            continue
        typed = next((r.final.title for r in kept if r.final.title not in (None, draft.title)), None)
        made.append(
            NewOne(
                needs=tuple(r.need for r in kept),
                kind=draft.kind,
                title=draft.title,
                description=draft.description,
                theme=next((r.final.theme for r in kept if r.final.theme is not None), None),
                draft=i,
                own=typed,
            )
        )
    for r in routes:
        final = r.final
        if final.to == "new" and final.draft is None:
            assert final.kind is not None and final.title is not None  # a `new` route holds both
            made.append(
                NewOne(
                    needs=(r.need,),
                    kind=final.kind,
                    title=final.title,
                    description="",
                    theme=final.theme,
                    draft=None,
                )
            )
    return made
