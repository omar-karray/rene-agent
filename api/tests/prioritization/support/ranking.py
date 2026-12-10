"""Helpers other test files import, first written for `tests/prioritization/test_ranking.py`."""

from app.prioritization.context import PrioritizationContext
from tests.prioritization.support.fakes import MemoryJudgmentStore, MemoryOverrideStore, MemoryRunStore
from tests.prioritization.support.judging import INJECTION, ScriptedModel, context, need, report, request

SMS = request(
    1,
    "Rappels par SMS",
    [need(1, 10, "A", "smb"), need(2, 11, "B", "mid", "inapp"), need(3, 12, "C", "enterprise", "comment")],
)


EXPORT = request(2, "Export comptable", [need(4, 13, "A", "smb"), need(5, 14, "D", "mid")])


LABELS = request(
    3, "Étiquettes de chantier", [need(6, 15, "E", suspicious=True, statement=INJECTION), need(7, 16, "F")]
)


FLAGGED = request(4, "Thème personnalisé", [need(8, 17, "G", suspicious=True, statement=INJECTION)])


CRASH = request(5, "Plantage à l'export", [], kind="bug")


REQUESTS = (SMS, EXPORT, LABELS, FLAGGED, CRASH)


REPORTS = {5: [report(20, "A", urgency=3), report(21, "C", "enterprise", urgency=3)]}


IMPACTS = {
    "Rappels par SMS": ("high", "XL", None),
    "Export comptable": ("medium", "XL", None),
    "Étiquettes de chantier": ("low", "XL", None),
}


def setup(*requests: object, overrides: MemoryOverrideStore | None = None) -> PrioritizationContext:
    chosen = requests or REQUESTS
    return context(
        chosen,  # type: ignore[arg-type]
        ScriptedModel(impacts=IMPACTS),  # type: ignore[arg-type]
        reports=REPORTS,
        judgments=MemoryJudgmentStore(),
        overrides=overrides or MemoryOverrideStore(),
        runs=MemoryRunStore(),
    )
