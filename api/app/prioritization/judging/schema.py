"""The model answers of the three judging calls (V2 writes the prompts; review D3, D7, D8).

The fields are what the decisions fix; their French `description`s belong with the prompts, and V2 may refine
them with the prompts (rule 6: rerun the evals). Citations are indices of the needs shown (`ShownNeed.index`),
mapped back by code. `okr` is an OKR id of the canon (`strategy.yaml`) or None, checked by code.
"""

from pydantic import BaseModel, Field

from app.prioritization.rules.scoring import ImpactLevel, MoSCoW, TShirt


class ImpactAnswer(BaseModel):
    """`assess_impact` v3: the Impact level the needs describe, the OKR it serves, and a T-shirt size."""

    justification: str = Field(
        min_length=20,
        max_length=700,
        description="Deux ou trois phrases : ce que décrivent les besoins → niveau.",
    )
    impact: ImpactLevel
    okr: str | None = Field(
        default=None, max_length=8, description="L'identifiant de l'OKR servi (O1, O2…), ou null si aucun."
    )
    citations: list[int] = Field(
        min_length=1, max_length=3, description="Index des besoins (1 à 3) qui justifient le niveau."
    )
    effort_rationale: str = Field(min_length=10, max_length=400, description="Ce qu'il faudrait construire.")
    effort: TShirt


class MoscowAnswer(BaseModel):
    """`propose_moscow` v3: a ceiling from code's facts (no customer text, so no citation)."""

    justification: str = Field(
        min_length=10, max_length=500, description="Une ou deux phrases : faits et stratégie → catégorie."
    )
    category: MoSCoW


class RationaleAnswer(BaseModel):
    """`explain_ranks` v5: the customer need in plain words and the trade-off, citing needs (D8)."""

    text: str = Field(
        min_length=60,
        max_length=700,
        description="2 ou 3 phrases : le besoin, puis l'arbitrage ; aucun chiffre inventé, aucun titre de "
        "bloc.",
    )
    citations: list[int] = Field(min_length=1, max_length=3, description="Index des besoins cités (1 à 3).")
