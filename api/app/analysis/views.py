"""What the read endpoints show of a reading (contract for lane D and the console's Analysis page).

A feedback's reading as the API answers it: its needs in reading order, each with what grounding said of it
(`resolution`, the wiki sections the verdict cites, its one-sentence reason: ADR-059), and `mixed` computed by
code (`domain.needs.is_mixed`: open needs of both kinds, never a stored kind). The routes that build these
(feedback detail, a request's page, Flux, the console) are lane D's and lane C's; the rows come from
`app/analysis/need_reader.py`.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.domain.needs import NeedFacts, is_mixed
from app.domain.vocabulary import AsideWhy, ChangeActor, NeedAside, NeedKind, Resolution, WrittenBy


class AsideView(BaseModel):
    """A need set aside now (the two-step analysis, ADR-127, board 6): « plus tard » or « sans suite », since
    when, who chose it (`rene`: his route the PO validated; `po`; None: no `release` entry says it), and
    René's reason when the route was his (`changes/asides.py`)."""

    choice: NeedAside
    at: datetime
    by: ChangeActor | None = None
    why: AsideWhy | None = None


class NeedView(BaseModel):
    id: int
    feedback_id: int
    position: int
    kind: NeedKind
    # René's words (AI-written: the violet of the UI). The screens' readers (`need_views(written=…)`) give the
    # sentence shown instead (the PO's correction first, as the feed does) and who wrote it (`statement_by`,
    # `changes/written_by.py`; None: the analysis's own).
    statement: str
    statement_by: WrittenBy | None = None
    # René's last words for it while the PO's stand (`statement_by` « po », `written_by.rene_words`): what the
    # web marks the PO's words against. None otherwise, or when the PO wrote the need itself.
    statement_rene: str | None = None
    quotes: list[str]  # the customer's own words, verbatim
    module: str | None
    request_id: int | None  # the request it backs; None while open, or answered by the documentation
    resolution: Resolution | None = None  # what grounding found; None: not grounded yet
    cited: list[int] = []  # the knowledge sections (`knowledge_chunk.id`, René's `wiki:<id>`) it rests on
    reason: str | None = None  # grounding's one French sentence (AI-written)
    flagged: bool = False  # its feedback is flagged `suspicious_instruction`: its words never reach a model
    # Set aside now (« plus tard », « sans suite »), with who and why; None: in play, or placed. The screens'
    # read only (`need_views(asides=…)`).
    aside: AsideView | None = None

    def facts(self) -> NeedFacts:
        return NeedFacts(self.kind, self.resolution)


def cited_sections(grounding: Any) -> list[int]:
    """The section ids a grounding verdict cites (`feedback_need.grounding["cited"]`), in its order; [] for a
    need not grounded, or one decided without a model call (no section close enough)."""
    cited = grounding.get("cited") if isinstance(grounding, dict) else None
    if not isinstance(cited, list):
        return []
    return [i for i in cited if isinstance(i, int) and not isinstance(i, bool)]


def grounding_reason(grounding: Any) -> str | None:
    """Grounding's one-sentence reason, or None when it gave none."""
    reason = grounding.get("reason") if isinstance(grounding, dict) else None
    return reason if isinstance(reason, str) and reason.strip() else None


class ReadingView(BaseModel):
    needs: list[NeedView]
    mixed: bool  # open needs of both kinds: a feature asked and a defect reported in one message

    @classmethod
    def of(cls, needs: list[NeedView]) -> "ReadingView":
        ordered = sorted(needs, key=lambda n: n.position)
        return cls(needs=ordered, mixed=is_mixed(n.facts() for n in ordered))
