"""`GET /strategy` (TT.5, explain-only): the strategy lenses as the canon defines them, so the Priorisation
screen explains a lens instead of hard-coding it.

Each lens carries its segment weights, the only thing it changes in the ranking: Reach becomes the sum over
the evidence's distinct accounts of their segment's weight (`prioritization/rules/scoring.reach`). Impact,
Confidence and Effort are not touched: Impact stays the model's judgment, read from the last prioritize run
(owner, 2026-12-04: explain, don't distort). The OKRs each lens serves come with their key results' text, and
the link to the lens page of the Cadenza wiki.

Read from `seed/world/strategy.yaml` (the same file `rerank` reads); no model, nothing stored.
"""

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.settings import Settings, get_settings
from app.domain.vocabulary import Segment
from app.seed.world import Okr, World, load_world

router = APIRouter(tags=["strategy"])

# The wiki's lens page (seed/docs/01-vision-et-strategie/03-lentilles-strategiques.md: the folder without its
# number, then the page slug); it states the same weights and the OKRs each lens serves.
LENS_PAGE = "vision-et-strategie/lentilles-strategiques/"


class KeyResultView(BaseModel):
    id: str
    text: str


class OkrView(BaseModel):
    id: str
    objective: str
    key_results: list[KeyResultView]


class LensView(BaseModel):
    id: str
    name: str  # the canon's name (French)
    segment_weights: dict[Segment, float]  # Reach counts each account for its segment's weight
    okrs: list[OkrView]  # the objectives the lens serves, with their key results


class StrategyView(BaseModel):
    lenses: list[LensView]
    okrs: list[OkrView]  # every OKR of the semester, served by a lens or not
    wiki_url: str  # the lens page of the Cadenza wiki


def _okr(okr: Okr) -> OkrView:
    return OkrView(
        id=okr.id,
        objective=okr.objective,
        key_results=[KeyResultView(id=kr.id, text=kr.text) for kr in okr.key_results],
    )


def strategy_view(world: World, wiki_url: str) -> StrategyView:
    okrs = {o.id: _okr(o) for o in world.strategy.okrs}
    return StrategyView(
        lenses=[
            LensView(
                id=lens.id,
                name=lens.name,
                segment_weights=dict(lens.segment_weights),
                okrs=[okrs[o] for o in lens.okrs],  # the canon's integrity check: every lens OKR exists
            )
            for lens in world.strategy.lenses
        ],
        okrs=list(okrs.values()),
        wiki_url=f"{wiki_url.rstrip('/')}/{LENS_PAGE}",
    )


@lru_cache
def get_world() -> World:
    """The canon, read once (tests override it)."""
    return load_world(get_settings().repo_dir / "seed" / "world")


@router.get("/strategy")
async def strategy(
    world: Annotated[World, Depends(get_world)], settings: Annotated[Settings, Depends(get_settings)]
) -> StrategyView:
    """The lenses with their segment weights and the KR texts they serve; the OKRs; the wiki's lens page."""
    return strategy_view(world, settings.cadenza_wiki_url)
