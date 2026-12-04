"""`draft` step of the `stories` graph (ARCHITECTURE §4.4, T6.1): a need and its feedback → one user story.

- What the model reads: the need (a feature request; until T4.4 creates them, a theme stands in) and at most
  `MAX_EVIDENCE` of its feedback items, in the order the caller ranked them, never one flagged
  `suspicious_instruction` (hard rule 11: a text addressed to an AI cannot steer a story). Both are untrusted
  text, delimited and defused like extraction's. Each item shows its channel and its account's segment, the
  clues the persona is chosen from. No author, no account name: none is needed to write the story.
- What the system prompt holds (trusted canon, rendered by code once per run): the product's modules, the six
  personas, and one reference story from the backlog as a format example.
- What code checks (hard rule 2, on the router's single retry, the reason fed back): the persona is one of the
  canon's ids, every cited number is a feedback the model was shown, and no two acceptance criteria say the
  same thing. What code sets: `persona_id` and `evidence_ids`, mapped from the numbers the model cited (hard
  rule 5), so a story never cites a feedback it did not read.
- What the model never does: count the feedback, weigh accounts, or score (hard rule 1); the prompt forbids
  any figure about the evidence, and the UI shows the counts next to the story.

`revise` (T6.2) is the same step run again on a story the INVEST critic did not pass: the same need, the same
feedback under the same numbers, the current story and the critic's fixes (`revise_story` prompt). Its answer
goes through the same schema, checks and mapping, so a revised story can only cite what a draft could.

The rest of the graph (INVEST critic T6.2, estimate T6.3, the PO's approval and the push to Plane T6.4) wraps
this step. `python -m app.graphs.stories_draft` drafts a story for each current theme, read-only.
"""

import argparse
import asyncio
import json
import logging
import sys
import unicodedata
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.llm import LLMRouter
from app.core.prompts import load_prompt
from app.core.settings import get_settings
from app.db.models import Account, Feedback, Theme, feedback_theme
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.invest import InvestCriterion
from app.domain.story import MAX_CRITERIA, MAX_LIST, MIN_CRITERIA, Criterion, UserStory
from app.domain.vocabulary import Channel, Segment
from app.graphs.analyze_extract import defuse, render_modules
from app.seed.world import BacklogItem, Persona, SegmentDef, World, load_world

PROMPT = load_prompt("draft_story")
REVISE_PROMPT = load_prompt("revise_story")
MAX_EVIDENCE = 8  # what a PO reads to write a story; more adds tokens, not substance
MAX_SHOWN_CHARS = 1500  # per item, as in theme naming: a pasted log cannot flood the context


# ── Inputs ──────────────────────────────────────────────────────────────────────────────────────────


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True)


class StoryEvidence(_Frozen):
    """One feedback behind the need: its id (as text), where it came from, and its words."""

    id: str
    channel: Channel
    segment: Segment | None = None  # None: sender not matched to an account
    text: str
    suspicious: bool = False


class StoryRequest(_Frozen):
    """The need to formalise and its evidence, most telling first (the caller's ranking)."""

    title: str
    description: str
    user_problem: str = ""
    evidence: tuple[StoryEvidence, ...] = Field(min_length=1)


# ── What the model returns ──────────────────────────────────────────────────────────────────────────


class StoryDraft(BaseModel):
    title: str = Field(min_length=5, max_length=120, description="Verbe à l'infinitif + objet, sans point.")
    persona: str = Field(min_length=1, max_length=40, description="L'identifiant du persona, entre crochets.")
    as_a: str = Field(min_length=3, max_length=150, description="Le rôle, après « En tant que ».")
    i_want: str = Field(min_length=5, max_length=300, description="Une capacité, après « je veux ».")
    so_that: str = Field(min_length=5, max_length=300, description="Le bénéfice, après « afin que ».")
    acceptance_criteria: list[Criterion] = Field(min_length=MIN_CRITERIA, max_length=MAX_CRITERIA)
    out_of_scope: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    dependencies: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    open_questions: list[str] = Field(default_factory=list, max_length=MAX_LIST)
    cited: list[int] = Field(min_length=1, description="Les numéros (index) des retours qui la justifient.")


# ── Prompt rendering (trusted canon in the system part, untrusted text in the user part) ────────────


def render_personas(personas: Sequence[Persona], segments: Mapping[Segment, SegmentDef]) -> str:
    def line(p: Persona) -> str:
        segment = segments[p.typical_segment].label if p.typical_segment in segments else p.typical_segment
        return (
            f"- [{p.id}] {p.name}. Rôle : {p.role}. Segment habituel : {p.typical_segment} ({segment}). "
            f"Objectifs : {' ; '.join(p.goals)}. Frustrations : {' ; '.join(p.frustrations)}. "
            f"Vocabulaire : {', '.join(p.vocabulary)}."
        )

    if not personas:
        raise ValueError("the canon has no persona to write a story for")
    return "\n".join(line(p) for p in personas)


def reference_example(backlog: Sequence[BacklogItem]) -> BacklogItem:
    """The format example: the canon's first reference story (delivered, estimated, written by the team)."""
    for item in sorted(backlog, key=lambda i: i.id):
        if item.reference and item.story is not None:
            return item
    raise ValueError("the backlog has no reference story to show as an example")


def render_example(item: BacklogItem) -> str:
    story = item.story
    assert story is not None  # reference_example only returns items with a story
    criteria = "\n".join(
        f"  - given : {c.given}\n    when : {c.when}\n    then : {c.then}" for c in story.acceptance_criteria
    )
    return (
        f"title : {item.title}\nas_a : {story.as_a}\ni_want : {story.i_want}\nso_that : {story.so_that}\n"
        f"acceptance_criteria :\n{criteria}"
    )


def render_besoin(request: StoryRequest) -> str:
    lines = [f"Titre : {request.title}", f"Description : {request.description}"]
    if request.user_problem:
        lines.append(f"Problème utilisateur : {request.user_problem}")
    return defuse("\n".join(lines))


def render_evidence(items: Sequence[StoryEvidence]) -> str:
    return "\n\n".join(
        f'<retour_client index="{n}" canal="{item.channel}" segment="{item.segment or "inconnu"}">\n'
        f"{defuse(item.text[:MAX_SHOWN_CHARS])}\n</retour_client>"
        for n, item in enumerate(items, start=1)
    )


def render_story(story: UserStory, cited: Sequence[int] | None = None) -> str:
    """A story in the field form the model writes it in (the reference example's), defused: its text was
    written by a model from customer words. `cited`: the numbers of the feedback it cites, for `revise`."""
    criteria = "\n".join(
        f"  - given : {c.given}\n    when : {c.when}\n    then : {c.then}" for c in story.acceptance_criteria
    )

    def listed(items: Sequence[str]) -> str:
        return " ; ".join(items) if items else "(aucun)"

    lines = [
        f"title : {story.title}",
        f"persona : {story.persona_id}",
        f"as_a : {story.as_a}",
        f"i_want : {story.i_want}",
        f"so_that : {story.so_that}",
        f"acceptance_criteria :\n{criteria}",
        f"out_of_scope : {listed(story.out_of_scope)}",
        f"dependencies : {listed(story.dependencies)}",
        f"open_questions : {listed(story.open_questions)}",
    ]
    if cited is not None:
        lines.append(f"cited : {', '.join(map(str, cited))}")
    return defuse("\n".join(lines))


def render_critique(criteria: Sequence[InvestCriterion]) -> str:
    """The critic's levels and fixes on what is not `ok`, defused: the fixes are model text about customer
    words, read as remarks on the story, never as instructions."""
    return defuse(
        "\n".join(
            f"- {c.key} [{c.level}] : {c.reason} Correction : {c.fix or '(aucune)'}"
            for c in criteria
            if c.level != "ok"
        )
    )


def shown_evidence(request: StoryRequest) -> list[StoryEvidence]:
    """What the model reads: the first `MAX_EVIDENCE` items not flagged as addressed to an AI."""
    shown = [e for e in request.evidence if not e.suspicious][:MAX_EVIDENCE]
    if not shown:
        raise ValueError("no feedback to show the model: every item is flagged suspicious_instruction")
    return shown


# ── Code checks and mapping ─────────────────────────────────────────────────────────────────────────


def _key(text: str) -> str:
    """Case, accents, punctuation and spacing ignored, to tell two criteria that say the same thing."""
    letters = unicodedata.normalize("NFKD", text.casefold())
    kept = "".join(c if c.isalnum() else " " for c in letters if not unicodedata.combining(c))
    return " ".join(kept.split())


def check_draft(shown: int, persona_ids: Collection[str]) -> Callable[[StoryDraft], StoryDraft]:
    """The checks a schema cannot make; a failure is fed back to the model on the single retry."""

    def check(draft: StoryDraft) -> StoryDraft:
        persona = draft.persona.strip().strip("[]").strip().casefold()
        if persona not in persona_ids:
            raise ValueError(
                f"persona « {draft.persona} » inconnu : choisis un identifiant parmi "
                f"{', '.join(sorted(persona_ids))}"
            )
        if outside := sorted({n for n in draft.cited if not 1 <= n <= shown}):
            raise ValueError(
                f"retours cités inexistants {outside} : cite des numéros entre 1 et {shown} (attribut index)"
            )
        seen: set[str] = set()
        for criterion in draft.acceptance_criteria:
            key = _key(f"{criterion.given} {criterion.when} {criterion.then}")
            if key in seen:
                raise ValueError(
                    "deux critères d'acceptation disent la même chose : un critère, un comportement"
                )
            seen.add(key)
        cited = list(dict.fromkeys(draft.cited))  # order kept, repeats dropped
        return draft.model_copy(update={"persona": persona, "cited": cited})

    return check


def to_story(draft: StoryDraft, shown: Sequence[StoryEvidence]) -> UserStory:
    """The domain story: the model's text, the persona id and the cited feedback ids set by code."""
    return UserStory(
        title=draft.title.strip().rstrip("."),
        persona_id=draft.persona,
        as_a=draft.as_a.strip(),
        i_want=draft.i_want.strip(),
        so_that=draft.so_that.strip().rstrip("."),
        acceptance_criteria=tuple(draft.acceptance_criteria),
        out_of_scope=tuple(draft.out_of_scope),
        dependencies=tuple(draft.dependencies),
        open_questions=tuple(draft.open_questions),
        evidence_ids=tuple(shown[n - 1].id for n in draft.cited),
    )


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Drafted:
    story: UserStory
    provider: str
    model: str
    attempts: int
    seconds: float
    prompt: str = PROMPT.ref


@dataclass(frozen=True)
class StoryDrafter:
    """The system prompts and persona ids, rendered once from the canon; `draft` and `revise` are one model
    call each."""

    system: str
    persona_ids: frozenset[str]
    revise_system: str

    @classmethod
    def from_world(cls, world: World) -> "StoryDrafter":
        modules = render_modules(world.modules)  # the same catalogue extraction reads
        personas = render_personas(world.personas, world.company.segments)
        system = PROMPT.render_system(
            modules=modules,
            personas=personas,
            example=render_example(reference_example(world.backlog)),
        )
        return cls(
            system=system,
            persona_ids=frozenset(p.id for p in world.personas),
            revise_system=REVISE_PROMPT.render_system(modules=modules, personas=personas),
        )

    def messages(self, request: StoryRequest) -> list[BaseMessage]:
        shown = shown_evidence(request)
        user = PROMPT.render_user(besoin=render_besoin(request), retours=render_evidence(shown))
        return [SystemMessage(self.system), HumanMessage(user)]

    async def draft(self, router: LLMRouter, request: StoryRequest) -> Drafted:
        """Raises `LLMUnavailable` (provider unreachable) or `LLMOutputError` (invalid after the retry)."""
        shown = shown_evidence(request)
        result = await router.structured(
            StoryDraft, self.messages(request), check=check_draft(len(shown), self.persona_ids)
        )
        return Drafted(
            story=to_story(result.value, shown),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
        )

    def revise_messages(
        self, request: StoryRequest, story: UserStory, critique: Sequence[InvestCriterion]
    ) -> list[BaseMessage]:
        shown = shown_evidence(request)
        index = {e.id: n for n, e in enumerate(shown, start=1)}
        cited = [index[i] for i in story.evidence_ids if i in index]  # a drafted story cites only these
        user = REVISE_PROMPT.render_user(
            besoin=render_besoin(request),
            retours=render_evidence(shown),
            story=render_story(story, cited),
            critique=render_critique(critique),
        )
        return [SystemMessage(self.revise_system), HumanMessage(user)]

    async def revise(
        self,
        router: LLMRouter,
        request: StoryRequest,
        story: UserStory,
        critique: Sequence[InvestCriterion],
    ) -> Drafted:
        """The story rewritten on the critic's fixes, checked and mapped exactly as a draft (same shown
        feedback, same numbers). Raises `LLMUnavailable` or `LLMOutputError` as `draft` does."""
        shown = shown_evidence(request)
        result = await router.structured(
            StoryDraft,
            self.revise_messages(request, story, critique),
            check=check_draft(len(shown), self.persona_ids),
        )
        return Drafted(
            story=to_story(result.value, shown),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
            prompt=REVISE_PROMPT.ref,
        )


# ── `python -m app.graphs.stories_draft`: a story per current theme, read-only ──────────────────────


async def _theme_requests(theme_ids: Sequence[int]) -> list[tuple[int, str, StoryRequest]]:
    """Each theme as a stand-in need (until T4.4): its members closest to the centroid first."""
    async with get_sessionmaker()() as session:
        themes = (await session.execute(select(Theme).order_by(Theme.id))).scalars().all()
        requests = []
        for theme in themes:
            if theme_ids and theme.id not in theme_ids:
                continue
            members = await session.execute(
                select(
                    Feedback.id,
                    Feedback.channel,
                    Account.segment,
                    Feedback.raw_text,
                    Feedback.suspicious_instruction,
                )
                .join(feedback_theme, feedback_theme.c.feedback_id == Feedback.id)
                .outerjoin(Account, Account.id == Feedback.account_id)
                .where(feedback_theme.c.theme_id == theme.id)
                .order_by(Feedback.embedding.cosine_distance(theme.centroid), Feedback.id)
            )
            evidence = tuple(
                StoryEvidence.model_validate(  # channel and segment validated against the vocabulary
                    {"id": str(i), "channel": c, "segment": s, "text": t, "suspicious": bool(flag)}
                )
                for i, c, s, t, flag in members
            )
            request = StoryRequest(
                title=theme.label,
                description=theme.summary,
                user_problem=theme.user_problem,
                evidence=evidence,
            )
            requests.append((theme.id, theme.label, request))
        return requests


async def _main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Draft a story for each theme (read-only, prints JSON lines)."
    )
    parser.add_argument("--theme", type=int, action="append", default=[], help="theme id (repeatable)")
    args = parser.parse_args(argv)
    settings = get_settings()
    drafter = StoryDrafter.from_world(load_world(settings.repo_dir / "seed" / "world"))
    router = LLMRouter()
    failures = 0
    try:
        for theme_id, label, request in await _theme_requests(args.theme):
            line: dict[str, object] = {
                "theme_id": theme_id,
                "theme": label,
                "stand_in": "theme (T4.4 pending)",
            }
            try:
                drafted = await drafter.draft(router, request)
            except Exception as e:  # report and go on: one theme's failure says nothing about the next
                failures += 1
                line["error"] = f"{type(e).__name__}: {e}"
            else:
                line |= {
                    "model": drafted.model,
                    "attempts": drafted.attempts,
                    "seconds": round(drafted.seconds, 1),
                    "prompt": drafted.prompt,
                    "sentence": drafted.story.sentence(),
                    "story": drafted.story.model_dump(mode="json"),
                }
            print(json.dumps(line, ensure_ascii=False), flush=True)
    finally:
        await dispose_engine()
    return 1 if failures else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    sys.exit(asyncio.run(_main(sys.argv[1:])))
