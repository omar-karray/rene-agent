"""A user story as PO Copilot keeps it, from the draft to the Plane work item (ARCHITECTURE §4.4, T6.1).

This is the payload of the `story` table (`story.payload`) and what the PO edits before approving: the
classic three-part sentence, Gherkin acceptance criteria, and what keeps a story small and honest (what is
out of scope, what it depends on, what the evidence leaves open). Field names follow the canon's own
stories (`seed/world/backlog.yaml`: `as_a`, `i_want`, `so_that`, `acceptance_criteria` with `given`, `when`,
`then`), so a drafted story reads like the reference stories the team already wrote.

Two fields are set by code, never by the model: `persona_id`, checked against the canon's personas, and
`evidence_ids`, the feedback the story rests on (hard rule 5), mapped from what the model cited. The bounds
below are the product's, not the prompt's: a story with one criterion is not testable enough to approve, a
story with more than six is two stories.
"""

from pydantic import BaseModel, ConfigDict, Field

_VOWELS = frozenset("aeiouyàâäéèêëîïôöûüœæ")

MIN_CRITERIA = 2
MAX_CRITERIA = 6
MAX_LIST = 5  # out of scope, dependencies, open questions: more is a sign the story should be split


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Criterion(_Frozen):
    """One acceptance criterion, in Gherkin form: one behaviour, testable as written."""

    given: str = Field(min_length=3, max_length=300, description="Le contexte de départ.")
    when: str = Field(min_length=3, max_length=300, description="L'action de l'utilisateur.")
    then: str = Field(
        min_length=3, max_length=400, description="Le résultat observable, vérifiable par un test."
    )


class UserStory(_Frozen):
    title: str = Field(min_length=5, max_length=120)
    persona_id: str = Field(min_length=1, max_length=40)
    as_a: str = Field(min_length=3, max_length=150)
    i_want: str = Field(min_length=5, max_length=300)
    so_that: str = Field(min_length=5, max_length=300)
    acceptance_criteria: tuple[Criterion, ...] = Field(min_length=MIN_CRITERIA, max_length=MAX_CRITERIA)
    out_of_scope: tuple[str, ...] = Field(default=(), max_length=MAX_LIST)
    dependencies: tuple[str, ...] = Field(default=(), max_length=MAX_LIST)
    open_questions: tuple[str, ...] = Field(default=(), max_length=MAX_LIST)
    evidence_ids: tuple[str, ...] = Field(min_length=1)

    def sentence(self) -> str:
        """The story in one line, as the backlog shows it. `so_that` is the clause after « afin que », as the
        canon writes it (« je puisse les retravailler dans un tableur »). « que » elides before a vowel
        (« En tant qu'engineering manager », « afin qu'il soit prévenu »)."""
        return f"En tant {_que(self.as_a)}, je veux {self.i_want}, afin {_que(self.so_that)}."


def _que(clause: str) -> str:
    return f"qu'{clause}" if clause[:1].casefold() in _VOWELS else f"que {clause}"
