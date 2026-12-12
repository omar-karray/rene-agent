"""The Plane work item of an approved bug sheet, built by code (plan LB.3, ADR-123).

- **Where**: a work item in the project's backlog (`create_work_item`), never the intake, where customer
  feedback arrives (ingest reads the intake: a bug sent there would come back as feedback).
- **Labels**: « Bug », René's own (`rené`) and the sheet's module when it names one, as a story's are
  written; found or created by name at the push.
- **Priority** from the severity that counts (`facts.PRIORITY_OF`: S1 → urgent, S2 → high, S3 → medium; the
  PO's override when they set one), read when the sheet is sent, not when it was drafted.
- **Description**: the impact, the steps to reproduce (René's words, each with the feedback key it rests on,
  linking back to René), the expected and the actual behaviour, the severity and the reporting accounts by
  key. **No customer quote** leaves René (owner decision 14, as for a story): the quotes are on the PO's
  sheet, the team follows the keys.
- **Reference**: `external_source = po-copilot` (René's own: ingest never reads comments under it, LB.7),
  `external_id = bug-<sheet id>`, so the push is idempotent (`stories.delivery.plane.push`: lookup, create,
  409 → the existing item) and a retry never makes two items.

The PO sees exactly this before « Valider et envoyer dans Plane » (`preview`).
"""

from html import escape

from app.bugs.model import BugSheet
from app.connectors.plane import NewWorkItem, Priority
from app.domain.keys import format_key
from app.domain.vocabulary import Severity
from app.stories.delivery.plane import EXTERNAL_SOURCE, RENE_LABEL, feedback_url

BUG_LABEL = "Bug"
EXTERNAL_PREFIX = "bug-"


def external_id(sheet_id: int) -> str:
    return f"{EXTERNAL_PREFIX}{sheet_id}"


def sheet_id_of(external: str | None) -> int | None:
    """The sheet a work item René sent was made from (`bug-<id>`); None for any other item."""
    if not external or not external.startswith(EXTERNAL_PREFIX):
        return None
    number = external.removeprefix(EXTERNAL_PREFIX)
    return int(number) if number.isdigit() else None


def _feedback(feedback_id: int, web: str | None) -> str:
    key = escape(format_key("feedback", feedback_id))
    url = feedback_url(web, feedback_id)
    return f'<a href="{escape(url)}">{key}</a>' if url else key


def to_html(sheet: BugSheet, severity: Severity, web: str | None) -> str:
    """The work item's description: every text escaped (model text written from customer words)."""
    steps = "".join(
        f"<li>{escape(step.action)} ({_feedback(step.feedback_id, web)})</li>" for step in sheet.steps
    )
    accounts = ", ".join(escape(a) for a in sheet.accounts) or "aucun compte identifié"
    return "".join(
        (
            f"<p>{escape(sheet.impact)}</p>",
            "<h3>Étapes pour reproduire</h3>",
            f"<ol>{steps}</ol>",
            "<h3>Comportement attendu</h3>",
            f"<p>{escape(sheet.expected)}</p>",
            "<h3>Comportement constaté</h3>",
            f"<p>{escape(sheet.actual)}</p>",
            "<h3>Gravité</h3>",
            f"<p>{escape(severity)} · comptes : {accounts}</p>",
            "<p><em>Preuves : ",
            ", ".join(_feedback(i, web) for i in sheet.evidence_ids),
            "</em></p>",
        )
    )


def labels(sheet: BugSheet) -> list[str]:
    module = [sheet.module] if sheet.module and sheet.module not in (BUG_LABEL, RENE_LABEL) else []
    return [BUG_LABEL, RENE_LABEL, *module]


def bug_payload(
    sheet_id: int, sheet: BugSheet, severity: Severity, priority: Priority, web: str | None
) -> NewWorkItem:
    """The work item as code builds it (labels by name: the push resolves them to Plane ids)."""
    return NewWorkItem(
        name=sheet.title,
        description_html=to_html(sheet, severity, web),
        priority=priority,
        labels=labels(sheet),
        external_source=EXTERNAL_SOURCE,
        external_id=external_id(sheet_id),
    )
