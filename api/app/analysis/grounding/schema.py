"""What the model answers when it judges one feedback's needs against the wiki (prompt `judge_needs` v1).

One verdict per need shown, by its number. Field order is generation order: the sections the verdict rests on
first (evidence), then the reason in one sentence, then the resolution. The need's kind is not asked: it
follows from the resolution, by code (`decide.kind_after`). Descriptions are French: the model reads them in
the JSON schema it is constrained by.

What a schema cannot say is checked by code (`judge.problems`, hard rule 2) and fed back in the one retry:
every need judged once, citations among the sections shown for that need, a resolution other than `new`
resting on at least one section, `shipped` on a release note.
"""

from pydantic import BaseModel, Field

from app.analysis.reading.schema import MAX_NEEDS
from app.domain.vocabulary import Resolution

REASON_MIN, REASON_MAX = 10, 300


class NeedVerdict(BaseModel):
    need: int = Field(ge=1, description="Le numéro du besoin jugé (l'attribut `numero` de son bloc).")
    cited: list[int] = Field(
        max_length=8,
        description=(
            "Les id des sections sur lesquelles repose le verdict, pris dans l'attribut `sections` de ce "
            "besoin. Au moins une, sauf pour `new` (liste vide si aucune section n'en parle)."
        ),
    )
    reason: str = Field(
        min_length=REASON_MIN,
        max_length=REASON_MAX,
        description=(
            "Une seule phrase en français : ce que la documentation citée dit de ce besoin, ou qu'elle n'en "
            "dit rien."
        ),
    )
    resolution: Resolution = Field(
        description=(
            "`exists` : décrit comme disponible ; `known_limit` : décrit comme une limite ou une absence ; "
            "`shipped` : livré par une note de version ; `defect` : décrit comme disponible, le client dit "
            "que ça ne marche pas ; `new` : la documentation n'en dit rien."
        )
    )


class GroundingAnswer(BaseModel):
    """The verdicts on one feedback's needs. Every field is required: no silent default."""

    verdicts: list[NeedVerdict] = Field(
        min_length=1, max_length=MAX_NEEDS, description="Un verdict par besoin, dans l'ordre des numéros."
    )
