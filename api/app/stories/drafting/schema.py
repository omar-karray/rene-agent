"""The model's answer to `draft_story` v2 and `revise_story` v2 (S1 writes the prompts; review D1, D2).

v1's field set is kept (the owner: « the tool for draft story is working good »): the bounds are the product's
(`model.py`). Two changes: `cited` are the indices of the **needs** shown (not of whole feedback), and
`problem` names the theme problem the story solves, by its number, or null. Code maps both (`check.to_story`).
"""

from pydantic import BaseModel, Field

from app.stories.model import MAX_CRITERIA, MAX_LIST, MIN_CRITERIA, Criterion


class StoryDraft(BaseModel):
    title: str = Field(min_length=5, max_length=120, description="Verbe à l'infinitif + objet, sans point.")
    persona: str = Field(
        min_length=1, max_length=40, description="L'identifiant du persona, sans les crochets."
    )
    as_a: str = Field(min_length=3, max_length=150, description="Le rôle, après « En tant que ».")
    i_want: str = Field(min_length=5, max_length=300, description="Une capacité, après « je veux ».")
    so_that: str = Field(min_length=5, max_length=300, description="Le bénéfice, après « afin que ».")
    acceptance_criteria: list[Criterion] = Field(min_length=MIN_CRITERIA, max_length=MAX_CRITERIA)
    out_of_scope: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    dependencies: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    open_questions: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    problem: int | None = Field(
        default=None, ge=1, description="Le numéro du problème du thème que la story résout, ou null."
    )
    cited: list[int] = Field(min_length=1, description="Les numéros (index) des besoins qui la justifient.")
