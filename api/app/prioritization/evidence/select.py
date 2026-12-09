"""The needs the model is shown for one request (review D3), chosen by code. Pure, deterministic.

At most `MAX_SHOWN` needs, never one of a flagged feedback (hard rule 11), never one the factors do not count
(a need the documentation answers, `exists` or `shipped`, is not a request): one per account in turn, so the
model hears as many customers as possible. Inside a turn, the next need is the one that brings a segment, then
a channel, the model has heard least; then needs with verified quotes before those without; then the lowest
need id. The same request always shows the same needs, in the same order. Each shown need gets the `index` the
model cites; code maps it back to the need and its feedback (hard rule 5).

`open_need_ids` are the ids the judgment's fingerprint is made of (`rules.plan.fingerprint`): every need of
the request still to build or fix (`domain/needs.is_open`), flagged or not: a new need re-judges it.
"""

from collections import Counter
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from app.domain.needs import is_open
from app.prioritization.evidence.model import RequestNeed, RequestSource
from app.prioritization.rules.factors import NeedEvidence
from app.prioritization.rules.scoring import SCORABLE_KINDS

MAX_SHOWN = 8  # needs per request: enough voices to judge depth, short enough for an 8K context
MAX_QUOTE_CHARS = 400  # per quote, as the explain step cut quotes in v1
MAX_QUOTES = 2  # per shown need: the reading keeps 1 to 3; two give the voice without the length


class ShownNeed(BaseModel):
    """One need shown to the model, under the index it cites."""

    model_config = ConfigDict(frozen=True)

    index: int  # 1-based
    need: RequestNeed

    @property
    def quotes(self) -> tuple[str, ...]:
        """The quotes the model reads: the first `MAX_QUOTES`, each cut at `MAX_QUOTE_CHARS`."""
        return tuple(q[:MAX_QUOTE_CHARS] for q in self.need.quotes[:MAX_QUOTES])


def scored_evidence(source: RequestSource) -> tuple[NeedEvidence, ...]:
    """The evidence the factors count: one item per need of an account; flagged needs included (the scoring
    sets them aside and says so), needs of no account left out (`unattributed`)."""
    return tuple(n.evidence for n in source.needs if n.evidence.account_id)


def open_need_ids(source: RequestSource) -> tuple[int, ...]:
    """The request's open needs (still to build or fix), sorted: what the fingerprint hashes."""
    return tuple(sorted(n.evidence.need_id for n in source.needs if is_open(n.evidence.resolution)))


def showable(need: RequestNeed) -> bool:
    """A need the model may read: of an account, not flagged, a feature ask the factors count."""
    e = need.evidence
    return bool(e.account_id) and not e.suspicious_instruction and e.kind in SCORABLE_KINDS


def select_needs(source: RequestSource, limit: int = MAX_SHOWN) -> tuple[ShownNeed, ...]:
    """The needs shown to the model, numbered from 1 (D3's order). Empty: nothing to judge (`no_evidence`)."""
    queues: dict[str, list[RequestNeed]] = {}
    for need in sorted(
        (n for n in source.needs if showable(n)), key=lambda n: (not n.quotes, n.evidence.need_id)
    ):
        queues.setdefault(need.evidence.account_id, []).append(need)
    segments: Counter[str] = Counter()
    channels: Counter[str] = Counter()
    picked: list[RequestNeed] = []
    while len(picked) < limit and any(queues.values()):
        waiting = [account for account, queue in queues.items() if queue]  # this turn: one need per account
        while waiting and len(picked) < limit:
            account = min(
                waiting,
                key=lambda a: (
                    segments[queues[a][0].evidence.segment],
                    channels[queues[a][0].evidence.channel],
                    not queues[a][0].quotes,
                    queues[a][0].evidence.need_id,
                ),
            )
            need = queues[account].pop(0)
            waiting.remove(account)
            segments[need.evidence.segment] += 1
            channels[need.evidence.channel] += 1
            picked.append(need)
    return tuple(ShownNeed(index=n, need=need) for n, need in enumerate(picked, start=1))


def cited_needs(shown: Sequence[ShownNeed], citations: Sequence[int]) -> tuple[RequestNeed, ...]:
    """The needs behind checked citations (indices already validated by `model_io.check_citations`)."""
    by_index = {s.index: s.need for s in shown}
    return tuple(by_index[i] for i in citations)
