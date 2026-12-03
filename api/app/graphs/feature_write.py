"""`write_requests` node of the `analyze` graph (T4.4): a request formed by code → its French title and
description.

- The model only writes. Which feedback backs the request, its kind and its backlog match are code's and the
  judge's, decided before (`domain.feature_requests`, `feature_match`); a request folded into another one
  (same work item) is not written at all.
- It reads the request's brief (`feature_llm.render_need`): theme name, distinct extracted needs, a few
  verbatim quotes, never a flagged item.
- Code checks what a schema cannot (hard rule 2), on the router's single retry: a title that reads like
  another request's (in the database or earlier in this run) is refused, and so is any figure absent from the
  brief (`prioritize_llm.invented_numbers`): counts are code's, a model's « 12 clients » would be invented.
- A request whose writing fails after the retry is not saved: its theme or items stay ungathered and the next
  run forms the same draft again and retries. An unreachable provider stops the step at once.
"""

from collections.abc import Callable, Sequence

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import LLMRouter
from app.core.prompts import load_prompt
from app.domain.feature_requests import Draft
from app.graphs.analyze_themes import label_key
from app.graphs.feature_llm import render_need
from app.graphs.prioritize_llm import Answers, CallReport, Request, ask_each, invented_numbers, numbers_in

PROMPT = load_prompt("write_feature_request")


class RequestText(BaseModel):
    title: str = Field(min_length=5, max_length=120, description="3 à 10 mots : la capacité attendue.")
    description: str = Field(
        min_length=20, max_length=800, description="Deux ou trois phrases, sans chiffre sur la demande."
    )


def messages_for(brief: str) -> list[BaseMessage]:
    return [SystemMessage(PROMPT.render_system()), HumanMessage(PROMPT.render_user(besoin=brief))]


def checked_text(brief: str, taken: set[str]) -> Callable[[RequestText], RequestText]:
    """The code check: a title of its own, no figure the brief does not hold. An accepted title is taken."""
    allowed = numbers_in(brief)

    def check(text: RequestText) -> RequestText:
        title = text.title.strip().strip(".«»\"' ")
        errors = []
        if label_key(title) in taken:
            errors.append(
                f"le titre « {title} » est déjà celui d'une autre demande : nomme ce qui distingue celle-ci"
            )
        if invented := invented_numbers(f"{title} {text.description}", allowed):
            errors.append(
                f"chiffres absents du besoin : {', '.join(invented)} ; n'écris aucun chiffre sur la demande "
                "(le code les calcule)"
            )
        if errors:
            raise ValueError(" ; ".join(errors))
        taken.add(label_key(title))
        return RequestText(title=title, description=text.description.strip())

    return check


async def write_requests(
    router: LLMRouter,
    drafts: Sequence[Draft],
    *,
    taken_titles: Sequence[str] = (),
    on_call: Callable[[CallReport], None] | None = None,
) -> Answers[RequestText]:
    """One call per draft, in order, one at a time (the local server's gate)."""
    taken = {label_key(t) for t in taken_titles}
    requests = []
    for draft in drafts:
        brief = render_need(draft)
        requests.append(Request(draft.key, messages_for(brief), checked_text(brief, taken)))
    return await ask_each(router, RequestText, requests, on_call)
