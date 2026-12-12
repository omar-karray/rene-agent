"""What the guided cleanup walks (LT 5c): the candidates in a fixed order, each once. Pure: no I/O, no model.

Code finds them with `changes/cleanup.py`'s finders, in this order, so the same backlog always gives the same
queue (the PO meets the strongest signal first):

1. `duplicate`: two requests of one kind as close as a need that joins a request → merge the later into the
   older. A request is absorbed once: a pair whose request was absorbed by an earlier pair is left out.
2. `thin_request`: a request left with a single need → « Pas une demande », its need « plus tard » (back with
   the needs to place) or « sans suite », the PO's choice at the click. Not one a merge above absorbs.
3. `thin_theme`: a theme with no request → delete it; with a single request → merge it into the closest
   other theme that holds requests (by centroid). One with no such theme, or no centroid, is left out.
4. `homeless_need`: an open need close to no request → a new request of it (or set it aside).
5. `waiting_need`: a need set aside for `REVIEW_AFTER` or more → a new request of it, or leave it aside.

What the PO ignored in an earlier session (`ignored`, by `Candidate.key`) is not proposed again; what they
passed (« Passer ») comes back next time.
"""

from collections.abc import Collection, Mapping
from datetime import datetime
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

from app.changes.cleanup import (
    REVIEW_AFTER,
    Vector,
    duplicates,
    homeless_needs,
    thin_requests,
    thin_themes,
    waiting_needs,
)
from app.cleanup.facts import Backlog
from app.domain.clustering import unit
from app.domain.vocabulary import NeedAside

Kind = Literal["duplicate", "thin_request", "thin_theme", "homeless_need", "waiting_need"]
KINDS: tuple[Kind, ...] = ("duplicate", "thin_request", "thin_theme", "homeless_need", "waiting_need")


class Candidate(BaseModel):
    """One thing to tidy, as code found it: `subject` (a request, a theme or a need, by id), `into` (where a
    merge goes), and what its line says: `similarity` (a duplicate), `requests` (a thin theme's count),
    `aside` and `waited_days` (a need waiting aside)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Kind
    subject: int
    into: int | None = None
    similarity: float | None = None
    requests: int | None = None
    aside: NeedAside | None = None
    waited_days: int | None = None

    @property
    def key(self) -> str:
        """What « Ignorer » remembers: the same candidate in a later session has the same key."""
        return f"{self.kind}:{self.subject}" + ("" if self.into is None else f">{self.into}")


def candidates_of(backlog: Backlog, *, now: datetime, ignored: Collection[str] = ()) -> list[Candidate]:
    """The cleanup's queue (the module's note); `now` is the caller's clock (`DEMO_NOW`)."""
    left_out = set(ignored)
    found: list[Candidate] = []
    absorbed: set[int] = set()
    for pair in duplicates(backlog.requests):
        merge = Candidate(kind="duplicate", subject=pair.absorbed, into=pair.into, similarity=pair.similarity)
        if merge.key in left_out or pair.absorbed in absorbed or pair.into in absorbed:
            continue
        absorbed.add(pair.absorbed)
        found.append(merge)
    thin = [r for r in thin_requests(backlog.requests) if r not in absorbed]
    found += [Candidate(kind="thin_request", subject=r) for r in thin]
    sizes = {t.id: t.requests for t in backlog.themes}
    for theme in thin_themes(backlog.themes):
        if sizes[theme] == 0:
            found.append(Candidate(kind="thin_theme", subject=theme, requests=0))
        elif (closest := closest_theme(theme, backlog.theme_vectors, sizes)) is not None:
            found.append(Candidate(kind="thin_theme", subject=theme, into=closest, requests=sizes[theme]))
    found += [
        Candidate(kind="homeless_need", subject=n)
        for n in homeless_needs(backlog.open_needs, backlog.requests)
        if n in backlog.needs
    ]
    since = {n.id: n for n in backlog.aside_needs}
    for need in waiting_needs(backlog.aside_needs, now=now, after=REVIEW_AFTER):
        if need in backlog.needs:
            days = (now - since[need].since).days
            aside = since[need].aside
            found.append(Candidate(kind="waiting_need", subject=need, aside=aside, waited_days=days))
    return [c for c in found if c.key not in left_out]


def closest_theme(theme: int, vectors: Mapping[int, Vector], sizes: Mapping[int, int]) -> int | None:
    """The other theme closest to `theme` by centroid (the lower id on a tie), among those that hold a request
    (an empty one is the cleanup's to delete, not a destination); None without one to compare."""
    if theme not in vectors:
        return None
    others = sorted(t for t in vectors if t != theme and sizes.get(t, 0) > 0)
    if not others:
        return None
    rows = unit(np.asarray([vectors[theme], *(vectors[t] for t in others)], dtype=np.float64))
    scores = rows[1:] @ rows[0]
    return others[int(np.argmax(scores))]  # argmax keeps the first of equal scores: the lower id
