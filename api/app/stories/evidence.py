"""What a story's page shows under « Pourquoi » (TV.1 S5, rev 2 Stories): the needs it cites, read back with
their feedback's channel and account, code's counts of them, and the retours its request gained since the
draft. Read on `GET /stories/{id}`; nothing here is stored.

- The cited needs are the story's `evidence_needs` (TV.1); a story drafted before has none, and shows none.
- « N nouveaux retours depuis la rédaction » only while the story waits: once approved, Plane is the record
  (`basis/diff.py`). A story with no basis (drafted before TV.1) says nothing (None, not 0).
"""

from app.domain.keys import format_key
from app.stories.basis.cited import tally_evidence
from app.stories.basis.diff import Since, since_draft
from app.stories.context import StoriesContext
from app.stories.store import StoryRecord
from app.stories.views import EvidenceCounts, NeedCited


async def cited_evidence(
    context: StoriesContext, record: StoryRecord
) -> tuple[list[NeedCited], EvidenceCounts | None]:
    """The story's cited needs as evidence cards, and code's counts of them (None when it cites none)."""
    cited = await context.basis.cited_needs(record.story.evidence_needs)
    if not cited:
        return [], None
    needs = [
        NeedCited(
            ref=need.ref,
            need_id=need.need_id,
            feedback_key=format_key("feedback", need.ref.feedback_id),
            statement=need.statement,
            quotes=list(need.quotes),
            module=need.module,
            channel=need.channel,
            account_id=need.account_id,
            account_name=need.account_name,
            segment=need.segment,
        )
        for need in cited
    ]
    tally = tally_evidence(cited)
    return needs, EvidenceCounts(feedback=tally.feedback, accounts=tally.accounts, segments=tally.segments)


async def new_since_draft(context: StoriesContext, record: StoryRecord, waiting: bool) -> Since | None:
    """What the request gained since the waiting story's draft read it; None when it does not wait, has no
    basis, or no request."""
    if not waiting or record.basis is None or record.request_id is None:
        return None
    request = await context.basis.request_for_draft(record.request_id)
    return since_draft(record.basis, [c.need.ref for c in request.needs if not c.need.flagged])
