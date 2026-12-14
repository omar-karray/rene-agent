"""A user story as René keeps it, from the draft to the Plane work item (ARCHITECTURE §4.4, T6.1).

This is the payload of the `story` table (`story.payload`) and what the PO edits before approving: the
classic three-part sentence, Gherkin acceptance criteria, and what keeps a story small and honest (what is
out of scope, what it depends on, what the evidence leaves open). Field names follow the canon's own
stories (`seed/world/backlog.yaml`: `as_a`, `i_want`, `so_that`, `acceptance_criteria` with `given`, `when`,
`then`), so a drafted story reads like the reference stories the team already wrote.

Fields set by code, never by the model: `persona_id`, checked against the canon's personas; `evidence_ids`,
the feedback the story rests on (hard rule 5), mapped from what the model cited, and kept as **feedback ids**
(René's story card and the Plane line read them so); since TV.1, `evidence_needs`, the same citations at need
level (`NeedRef`), `problem`, the theme problem the story solves (the model names its number, code checks it
and stores the text), and `module`, the cited needs' majority module (Plane's label). A story drafted before
TV.1 has none of the three.

`StoryBasis` is what a draft read (`story.basis`, migration 0022): the needs shown, the theme's problem it
chose, the ranking run and rank it was drafted from. A later diff against the request's needs tells the PO
« N nouveaux retours depuis la rédaction » (S5); P6's ledger keys a set-aside story on it. The bounds
below are the product's, not the prompt's: a story with one criterion is not testable enough to approve, a
story with more than six is two stories.

How a story leaves René (the exported Markdown copy, the Plane description) is `delivery/render.py`'s job.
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


class NeedRef(_Frozen):
    """A need by its stable key: its feedback and its position in that feedback's reading (`feedback_need`),
    which survives a re-analysis of other feedback (the ledger's anchor, P6)."""

    feedback_id: int
    position: int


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
    evidence_needs: tuple[NeedRef, ...] = ()  # the cited needs (TV.1); their feedback is `evidence_ids`
    problem: str | None = None  # the theme problem it solves, as stored by code (TV.1)
    module: str | None = None  # the cited needs' majority module, by code (TV.1)

    def sentence(self) -> str:
        """The story in one line, as the backlog shows it. `so_that` is the clause after « afin que », as the
        canon writes it (« je puisse les retravailler dans un tableur »). « que » elides before a vowel
        (« En tant qu'engineering manager », « afin qu'il soit prévenu »)."""
        return f"En tant {_que(self.as_a)}, je veux {self.i_want}, afin {_que(self.so_that)}."


def _que(clause: str) -> str:
    return f"qu'{clause}" if clause[:1].casefold() in _VOWELS else f"que {clause}"


class StoryBasis(_Frozen):
    """What a draft read (`story.basis`): the needs shown, the theme problem chosen, where it came from."""

    needs: tuple[NeedRef, ...]  # the needs shown to the model, in the order shown
    theme_id: int | None = None
    problem_index: int | None = None  # 1-based among the theme's problems; None: the story solves none
    problem: str | None = None
    ranking_run_id: int | None = None  # the prioritization run the request's rank was read from
    rank: int | None = None  # its plan position then; None: drafted outside the plan
