"""Code's counts beside a story's « Pourquoi » (« 2 retours · 2 comptes »), from the needs it cites. Pure.

A feedback is counted once however many of its needs the story cites; an account once however many of its
feedback; a segment by its accounts (one loud account is one account, as triage counts them). A feedback whose
sender matched no account counts in the retours, not in the accounts.
"""

from collections import Counter
from collections.abc import Sequence
from typing import NamedTuple

from app.stories.basis.model import CitedNeed


class EvidenceTally(NamedTuple):
    feedback: int
    accounts: int
    segments: dict[str, int]  # accounts per segment, the segments with none left out


def tally_evidence(cited: Sequence[CitedNeed]) -> EvidenceTally:
    feedback = {need.ref.feedback_id for need in cited}
    accounts = {need.account_id: need.segment for need in cited if need.account_id is not None}
    segments = Counter(segment for segment in accounts.values() if segment is not None)
    return EvidenceTally(
        feedback=len(feedback), accounts=len(accounts), segments=dict(sorted(segments.items()))
    )
