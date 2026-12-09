"""From the model's answers to the judgments a run saves, and back to what the factors read (review D4, D6).
Pure: the graph's nodes call these, the plan's readers can too.

- **What to judge** (`needs_judging`): a feature with no stored judgment, or whose fingerprint (the hash of
  what the model read: title, description, open needs) changed, or whose stored judgment has no ceiling (the
  provider was lost before the proposal, or it failed twice: the judgment is incomplete, so the next run
  finishes it). « Tout réévaluer » judges every feature.
- **A judgment** (`new_judgment`, `with_proposal`, `with_rationale`): the answers, their citations mapped
  from shown indices to need ids and their feedback ids (hard rule 5).
- **What scoring reads of it** (`impact_of`): the Impact level, the PO's when she overrode it, and the cited
  feedback ids; the T-shirt size goes to `factors.request_effort`.
"""

from collections.abc import Sequence

from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import ShownNeed, cited_needs, open_need_ids
from app.prioritization.judging import assess, explain, propose
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer, RationaleAnswer
from app.prioritization.judging.store import Judgment, StoredJudgment
from app.prioritization.overrides.model import Override
from app.prioritization.rules import plan as planning
from app.prioritization.rules.scoring import ImpactAssessment

# The prompts a judgment of this run is written with (`Facts.prompt_versions`): « assess_impact v3 »…
PROMPT_VERSIONS: dict[str, str] = {p.name: p.ref for p in (assess.PROMPT, propose.PROMPT, explain.PROMPT)}


def fingerprint_of(source: RequestSource) -> str:
    """What the model judges of a request, hashed (`rules.plan.fingerprint`)."""
    return planning.fingerprint(source.title, source.description, open_need_ids(source))


def needs_judging(source: RequestSource, stored: StoredJudgment | None, *, rejudge_all: bool = False) -> bool:
    """A feature the run judges: new, changed, incomplete, or every one with « Tout réévaluer »."""
    if source.kind != "feature":
        return False
    return (
        rejudge_all
        or stored is None
        or stored.fingerprint != fingerprint_of(source)
        or stored.judgment.moscow_proposed is None
    )


def _cited(shown: Sequence[ShownNeed], citations: Sequence[int]) -> tuple[tuple[int, ...], tuple[str, ...]]:
    needs = cited_needs(shown, citations)
    need_ids = tuple(dict.fromkeys(n.evidence.need_id for n in needs))
    feedback_ids = tuple(dict.fromkeys(n.evidence.feedback_id for n in needs))
    return need_ids, feedback_ids


def new_judgment(answer: ImpactAnswer, shown: Sequence[ShownNeed]) -> Judgment:
    """The assessment as a judgment, before its ceiling is proposed."""
    need_ids, feedback_ids = _cited(shown, answer.citations)
    return Judgment(
        impact_level=answer.impact,
        impact_justification=answer.justification,
        okr=answer.okr,
        cited_need_ids=need_ids,
        cited_feedback_ids=feedback_ids,
        effort_tshirt=answer.effort,
        effort_rationale=answer.effort_rationale,
        moscow_proposed=None,
        moscow_justification=None,
    )


def with_proposal(judgment: Judgment, proposal: MoscowAnswer) -> Judgment:
    return judgment.model_copy(
        update={"moscow_proposed": proposal.category, "moscow_justification": proposal.justification}
    )


def with_rationale(
    judgment: Judgment, answer: RationaleAnswer, shown: Sequence[ShownNeed], run_id: int
) -> Judgment:
    need_ids, feedback_ids = _cited(shown, answer.citations)
    return judgment.model_copy(
        update={
            "rationale": answer.text,
            "rationale_cited_need_ids": need_ids,
            "rationale_cited_feedback_ids": feedback_ids,
            "rationale_run_id": run_id,
        }
    )


def impact_of(judgment: Judgment, override: Override | None) -> ImpactAssessment:
    """The Impact the factors read: the PO's level when she set one, the model's otherwise; the model's
    citations either way (what the need looks like does not change with her level)."""
    level = override.impact_level if override and override.impact_level else judgment.impact_level
    return ImpactAssessment(level=level, cited_feedback_ids=judgment.cited_feedback_ids)
