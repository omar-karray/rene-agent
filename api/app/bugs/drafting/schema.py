"""The model's answer to `draft_bug_sheet` (plan LB.2): the words only. Code maps it to a `BugSheet`
(`check.to_sheet`): each step's need number becomes that need's feedback, the quote the customer's own span,
and the facts (severity, accounts, evidence) are code's."""

from pydantic import BaseModel, Field

from app.bugs.model import MAX_STEPS


class StepDraft(BaseModel):
    action: str = Field(
        min_length=3, max_length=200, description="Ce que fait l'utilisateur, à l'infinitif, sans nom propre."
    )
    need: int = Field(ge=1, description="Le numéro (index) du besoin dont la citation est tirée.")
    quote: str = Field(
        min_length=3,
        max_length=400,
        description="Les mots exacts du client, copiés d'une citation de ce besoin, sans les reformuler.",
    )


class BugSheetDraft(BaseModel):
    title: str = Field(min_length=5, max_length=120, description="Le défaut en une ligne, sans point final.")
    impact: str = Field(min_length=5, max_length=400, description="Qui est gêné et comment, sans chiffre.")
    steps: list[StepDraft] = Field(min_length=1, max_length=MAX_STEPS)
    expected: str = Field(min_length=3, max_length=300, description="Le comportement attendu.")
    actual: str = Field(min_length=3, max_length=300, description="Le comportement constaté.")
    module: str | None = Field(None, description="L'identifiant du module concerné, ou null.")
