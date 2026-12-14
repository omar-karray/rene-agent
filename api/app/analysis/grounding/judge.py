"""The `judge_needs` step's model call (prompt `judge_needs` v1): a feedback's needs judged against the wiki.

- **One call per feedback**, every need of it above the floor, each with the sections retrieved for it
  (`retrieve.py`); a need below the floor is decided by code (`decide.decided_by_code`), and a feedback whose
  needs are all below it costs no call. Calls run one after another (the local server takes one request at a
  time), on whatever provider the router has active (hard rule 3).
- **Two kinds of text, both delimited** (hard rule 11): the wiki's sections are the product's own published
  documentation, trusted, in one `<documentation>` block, each section in a `<section id=…>` tag; the needs
  are written from customer text, each in a `<besoin numero=…>` block with its quotes in a `<retour_client>`
  block, defused so it can neither close its block nor open another. A flagged feedback (`suspicious`) shows
  its statements, never its quotes. The instructions (the rubric) are the system message, the same for every
  call.
- **Code checks the answer** (`problems`, hard rule 2), French, fed back in the router's single retry: every
  need shown judged exactly once, each citation among the sections shown for that need, a resolution other
  than `new` resting on at least one section, `shipped` on a release note. Invalid twice: code decides the
  needs the model was shown on the floor's rule (`decide.fallback_by_code`, marked `fallback`), the ones below
  the floor keep code's own decision; the provider unreachable: `LLMUnavailable` propagates and the run stops.
- **Code writes the groundings** (`groundings_of`): the kind after grounding (`decide.kind_after`), the
  sections retrieved with their scores, the ones cited, the model's reason.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.analysis.grounding.decide import below_floor, decided_by_code, fallback_by_code, kind_after
from app.analysis.grounding.model import FeedbackToGround, Grounding, NeedToGround, Section
from app.analysis.grounding.schema import GroundingAnswer
from app.core.llm import LLMOutputError, LLMRouter
from app.core.model_io import defuse
from app.core.prompts import load_prompt

PROMPT = load_prompt("judge_needs")
FLAGGED_QUOTES = "(citations retenues : le retour contient une consigne adressée à une IA)"


@dataclass(frozen=True)
class Shown:
    """A need as the model sees it: its number in the call, its sections."""

    number: int
    need: NeedToGround
    sections: tuple[Section, ...]

    @property
    def section_ids(self) -> tuple[int, ...]:
        return tuple(s.id for s in self.sections)


@dataclass(frozen=True)
class JudgeCall:
    """One model call, for the run log and the evals."""

    feedback_id: int
    ok: bool
    attempts: int  # 1 = valid at once, 2 = valid after the retry (or invalid twice when not ok)
    seconds: float
    needs: int  # needs the model judged
    error: str = ""


@dataclass(frozen=True)
class Judged:
    """One feedback's groundings, all its needs: the model's, or code's fallback when its answer was invalid
    twice."""

    feedback_id: int
    groundings: tuple[Grounding, ...]
    call: JudgeCall | None  # None: every need was below the floor, decided by code with no call

    @property
    def failed(self) -> bool:
        return self.call is not None and not self.call.ok


def split(
    item: FeedbackToGround, retrieved: Mapping[int, Sequence[Section]], floor: float
) -> tuple[list[Shown], list[Grounding]]:
    """The needs the model judges (numbered from 1, in reading order) and the ones code decides alone."""
    shown: list[Shown] = []
    decided: list[Grounding] = []
    for need in item.needs:
        sections = tuple(retrieved[need.id])
        if below_floor(sections, floor):
            decided.append(decided_by_code(item.id, need, sections, floor))
        else:
            shown.append(Shown(len(shown) + 1, need, sections))
    return shown, decided


def _attribute(text: str) -> str:
    """A value inside a tag's attribute: our own titles, kept on one line and unable to close the quote."""
    return " ".join(defuse(text).replace('"', "'").split())


def render_documentation(shown: Sequence[Shown]) -> str:
    """Every section shown for the call, once, in order of first appearance."""
    seen: dict[int, Section] = {}
    for s in shown:
        for section in s.sections:
            seen.setdefault(section.id, section)
    blocks = []
    for section in seen.values():
        note = ' note_de_version="oui"' if section.release_note else ""
        blocks.append(
            f'<section id="{section.id}" page="{_attribute(section.page)}" '
            f'titre="{_attribute(section.heading)}"{note}>\n{defuse(section.text)}\n</section>'
        )
    return "\n\n".join(blocks)


def render_needs(shown: Sequence[Shown], *, suspicious: bool) -> str:
    """Each need in its block: René's statement, the customer's quotes (withheld when flagged)."""
    blocks = []
    for s in shown:
        ids = ", ".join(str(i) for i in s.section_ids)
        quotes = (
            FLAGGED_QUOTES
            if suspicious
            else "<retour_client>\n"
            + "\n".join(f"« {defuse(q)} »" for q in s.need.quotes)
            + "\n</retour_client>"
        )
        blocks.append(
            f'<besoin numero="{s.number}" lu_comme="{s.need.read_kind}" sections="{ids}">\n'
            f"Énoncé : {defuse(s.need.statement)}\n{quotes}\n</besoin>"
        )
    return "\n\n".join(blocks)


def messages_for(shown: Sequence[Shown], *, suspicious: bool) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(
            PROMPT.render_user(
                documentation=render_documentation(shown), besoins=render_needs(shown, suspicious=suspicious)
            )
        ),
    ]


def problems(answer: GroundingAnswer, shown: Sequence[Shown]) -> list[str]:
    """What the retry must fix, in French; empty when the answer can be kept."""
    by_number = {s.number: s for s in shown}
    numbers = [v.need for v in answer.verdicts]
    found = [f"besoin {n} sans verdict : juge chaque besoin, une fois" for n in by_number if n not in numbers]
    found += [f"besoin {n} jugé deux fois" for n in sorted({n for n in numbers if numbers.count(n) > 1})]
    found += [f"besoin {n} : aucun besoin ne porte ce numéro" for n in sorted(set(numbers) - set(by_number))]
    for verdict in answer.verdicts:
        s = by_number.get(verdict.need)
        if s is None:
            continue
        allowed = ", ".join(str(i) for i in s.section_ids)
        if outside := [i for i in verdict.cited if i not in s.section_ids]:
            found.append(
                f"besoin {s.number} : la section {', '.join(map(str, outside))} ne fait pas partie de ses "
                f"sections ({allowed}) ; cite seulement parmi elles"
            )
        if verdict.resolution != "new" and not verdict.cited:
            found.append(
                f"besoin {s.number} : `{verdict.resolution}` doit citer au moins une section qui le dit "
                f"(parmi {allowed}), sinon c'est `new`"
            )
        notes = {x.id for x in s.sections if x.release_note}
        if verdict.resolution == "shipped" and not notes & set(verdict.cited):
            found.append(
                f"besoin {s.number} : `shipped` doit citer une note de version "
                + (f"(parmi {', '.join(map(str, sorted(notes)))})" if notes else "et aucune n'a été montrée")
                + " ; sinon choisis une autre résolution"
            )
    return found


def groundings_of(answer: GroundingAnswer, item: FeedbackToGround, shown: Sequence[Shown]) -> list[Grounding]:
    """The checked answer (`problems` empty) as saved groundings, in reading order."""
    verdicts = {v.need: v for v in answer.verdicts}
    out = []
    for s in shown:
        v = verdicts[s.number]
        out.append(
            Grounding(
                need_id=s.need.id,
                feedback_id=item.id,
                resolution=v.resolution,
                kind=kind_after(v.resolution, s.need.read_kind),
                read_kind=s.need.read_kind,
                sections=tuple((x.id, x.score) for x in s.sections),
                cited=tuple(dict.fromkeys(v.cited)),
                reason=" ".join(v.reason.split()),
                skipped=False,
            )
        )
    return out


def checker(shown: Sequence[Shown]) -> Callable[[GroundingAnswer], GroundingAnswer]:
    def check(answer: GroundingAnswer) -> GroundingAnswer:
        if found := problems(answer, shown):
            raise ValueError("Les verdicts doivent être corrigés : " + " ; ".join(found) + ".")
        return answer

    return check


async def judge_feedback(
    router: LLMRouter, item: FeedbackToGround, retrieved: Mapping[int, Sequence[Section]], floor: float
) -> Judged:
    """One feedback's needs grounded: code below the floor, one model call for the rest. `LLMUnavailable`
    propagates: the caller stops."""
    shown, decided = split(item, retrieved, floor)
    if not shown:
        return Judged(item.id, tuple(decided), None)
    t0 = time.monotonic()
    try:
        result = await router.structured(
            GroundingAnswer, messages_for(shown, suspicious=item.suspicious), check=checker(shown)
        )
    except LLMOutputError as e:
        call = JudgeCall(item.id, False, 2, time.monotonic() - t0, len(shown), error=str(e))
        fallen = [fallback_by_code(item.id, s.need, s.sections) for s in shown]
        by_need = {g.need_id: g for g in [*decided, *fallen]}
        return Judged(item.id, tuple(by_need[n.id] for n in item.needs), call)
    call = JudgeCall(item.id, True, result.attempts, result.seconds, len(shown))
    by_need = {g.need_id: g for g in [*decided, *groundings_of(result.value, item, shown)]}
    return Judged(item.id, tuple(by_need[n.id] for n in item.needs), call)
