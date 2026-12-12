"""The work item of a bug sheet (plan LB.3, ADR-123) and LB.7: a bug René sent never comes back as feedback.

The payload is code's: the backlog (no state given: the project's default, never the intake), « Bug », René's
label and the module, the priority from the severity, René's reference (`po-copilot`, `bug-<id>`), every text
escaped, the feedback keys linked back, and no customer quote. LB.7 runs the real `ingest` graph on the
frozen dataset with the real payload sent to its fake Plane, a customer's comment under it.
"""

from datetime import datetime
from pathlib import Path

import pytest

from app.bugs.delivery import BUG_LABEL, bug_payload, external_id, labels, sheet_id_of, to_html
from app.bugs.model import BugSheet, BugStep
from app.seed import load
from app.seed.scenario import FeedbackItem, default_seed_dir
from app.stories.delivery.plane import EXTERNAL_SOURCE
from tests.ingest.support.graph import NOW, PARIS, Sources, _sources

QUOTE = "la page reste blanche et rien ne se télécharge"


def sheet(**changes: object) -> BugSheet:
    values: dict[str, object] = {
        "title": "L'export PDF du Gantt produit une page blanche",
        "impact": "Les cheffes de projet <b>ne peuvent plus</b> envoyer le planning.",
        "steps": (BugStep(action="Cliquer sur Exporter en PDF", quote=QUOTE, feedback_id=21),),
        "expected": "Le PDF contient les tâches.",
        "actual": "Une page blanche.",
        "module": "gantt",
        "severity": "S2",
        "accounts": ("ACC-03",),
        "evidence_ids": (21,),
    }
    return BugSheet.model_validate(values | changes)


def test_the_payload_is_codes_in_the_backlog_with_the_bug_label_and_the_priority() -> None:
    item = bug_payload(36, sheet(), "S1", "urgent", "http://rene.test")
    assert (item.name, item.priority, item.state) == (
        "L'export PDF du Gantt produit une page blanche",
        "urgent",
        None,
    )
    assert item.labels == [BUG_LABEL, "rené", "gantt"]
    assert (item.external_source, item.external_id) == (EXTERNAL_SOURCE, "bug-36") == ("po-copilot", "bug-36")
    assert (
        sheet_id_of(external_id(36)) == 36 and sheet_id_of("story-36") is None and sheet_id_of(None) is None
    )


def test_the_description_escapes_links_the_evidence_and_carries_no_quote() -> None:
    html = to_html(sheet(), "S1", "http://rene.test")
    assert "&lt;b&gt;ne peuvent plus&lt;/b&gt;" in html and "<b>" not in html
    assert '<a href="http://rene.test/demandes?feedback=21">FB-21</a>' in html
    assert "S1 · comptes : ACC-03" in html
    assert QUOTE not in html
    no_web = to_html(sheet(accounts=()), "S3", None)
    assert "FB-21" in no_web and "href" not in no_web and "aucun compte identifié" in no_web


def test_a_sheet_without_a_module_is_labelled_bug_and_rene_only() -> None:
    assert labels(sheet(module=None)) == ["Bug", "rené"]


# ── LB.7 ──────────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="module")
def items() -> list[FeedbackItem]:
    return load.load_feedback(default_seed_dir())


@pytest.fixture(scope="module")
def dates(items: list[FeedbackItem]) -> dict[str, datetime]:
    return load.dated(items, NOW, PARIS)


@pytest.mark.anyio
async def test_a_bug_rene_sent_is_never_ingested_back(
    items: list[FeedbackItem], dates: dict[str, datetime], tmp_path: Path
) -> None:
    sources: Sources = await _sources(items, dates, tmp_path)
    before = await sources.ingest()

    sent = await sources.plane.create_work_item(
        "p", bug_payload(36, sheet(), "S2", "high", "http://rene.test")
    )
    await sources.plane.create_comment("p", sent.id, f"<p>Toujours pareil chez nous : {QUOTE}.</p>")
    after = await sources.ingest()

    assert after.total.new == 0  # neither the item (not in the intake) nor the comment under it
    assert after.channels["comment"].fetched == before.channels["comment"].fetched
    assert after.channels["intake"].fetched == before.channels["intake"].fetched
    assert not [row for row in sources.store.rows.values() if QUOTE in str(row)]
