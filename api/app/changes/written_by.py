"""Who wrote the words shown now (owner, 2026-12-12: whoever wrote the final words): a request's title, a
theme's label, a need's statement. Derived from the change log, never stored.

The PO's columns (`request.po_title`, `theme.po_label`, `feedback_need.po_statement`) hold any words set after
the analysis, René's accepted proposals included, so a column alone cannot say who wrote them. The log can:

- an entry of the PO's own (`actor` `po`: a page's rename, create, need edit, split, merge or added need)
  wrote the PO's words;
- an entry decided from René's card (`actor` `rene`) wrote René's words when what it applied is what the card
  proposed (`change_proposal.payload`), the PO's when they edited it first (« Modifier »);
- an undo brings back the words of the entry before it: only the entries still standing are read (neither an
  undo nor undone), and the newest of them wrote the words shown, when its words are the ones shown now.

`written_by` is « rene », « po », or None: the analysis's own words, no change (an edit that typed René's
own sentence back is his again). Words the PO's column holds that the log does not explain (set before the log
kept them) are the PO's: the column is theirs. Stories are not here: they have no log, and the PO's edit of a
story says which parts it changed in `story.edited` (`app/stories/written_by.py`). While the PO's words stand,
`rene_words` gives René's last words for the same object: the web marks the PO's words against them (the
marked edit, ADR-127 rule 5).

One statement reads every standing entry that wrote words (`standing_entries`), once per screen read, never
per row: the readers that serve words (`screens/catalog.py`, the needs of `screens/feedback.py` and of a
request, `screens/feed.py`) group them by key and call `written_by`.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.db.models import ChangeLog, ChangeProposal
from app.domain.changes import need_key, shown
from app.domain.vocabulary import ChangeActor, ChangeOperation, WrittenBy

# A log row as the statement reads it: operation, actor, targets, before, after, the card's payload (None: no
# card).
LogRow = tuple[str, ChangeActor, list[str], dict[str, Any], dict[str, Any], dict[str, Any] | None]

# The operations that write words: a title or a label, a need's statement.
WORD_OPERATIONS: tuple[ChangeOperation, ...] = (
    "rename",
    "create",
    "create_theme",
    "edit_need",
    "split_need",
    "merge_needs",
    "add_need",
)
NEED = "need"  # where a need operation's entry keeps the need (`ops/_needs.NEED`)


@dataclass(frozen=True)
class Written:
    """A standing log entry's words for one object: its key, who applied them, the words, René's words on the
    card they came from (None: no card), and whether the entry made the object (its words are then in the
    generated column: a request, a theme or a need created, the second need of a split)."""

    key: str
    actor: ChangeActor
    words: str | None
    proposed: str | None
    creates: bool = False

    @property
    def writer(self) -> WrittenBy | None:
        """The PO's own change; René's card applied as he wrote it; his card edited first: the PO's."""
        if self.actor == "po":
            return "po"
        if self.actor == "rene":
            return "rene" if _same(self.words, self.proposed) else "po"
        return None  # the pipeline writes no words: it only takes a change back


def _same(a: str | None, b: str | None) -> bool:
    """The same words, spaces aside (a need's statement is stored with its spaces folded)."""
    return a is not None and b is not None and " ".join(a.split()) == " ".join(b.split())


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def entries_of(row: LogRow) -> list[Written]:
    """A log row → the words it wrote, per object (a split writes two needs; a need edit that changed only the
    kind writes none). The object is the entry's first key, a created need's the key of its id."""
    operation, actor, targets, before, after, payload = row
    card = payload or {}
    first = targets[0]
    match operation:
        case "rename":
            return [Written(first, actor, _text(after[first].get("own")), _text(card.get("title")))]
        case "create":
            return [Written(first, actor, _text(after[first].get("title")), _text(card.get("title")), True)]
        case "create_theme":
            return [Written(first, actor, _text(after[first].get("title")), _text(card.get("label")), True)]
        case "edit_need":
            now = _text(after[NEED].get("statement"))
            if now == _text((before.get(NEED) or {}).get("statement")):
                return []  # the kind alone changed
            return [Written(first, actor, now, _text(card.get("statement")))]
        case "merge_needs":
            return [Written(first, actor, _text(after[NEED].get("statement")), _text(card.get("statement")))]
        case "split_need":
            parts = card.get("parts") or [{}, {}]
            new = after["new"]
            return [
                Written(first, actor, _text(after[NEED].get("statement")), _text(parts[0].get("statement"))),
                Written(
                    need_key(int(new["id"])),
                    actor,
                    _text(new.get("statement")),
                    _text(parts[1].get("statement")),
                    True,
                ),
            ]
        case "add_need":
            made = after[NEED]
            words, proposed = _text(made.get("statement")), _text(card.get("statement"))
            return [Written(need_key(int(made["id"])), actor, words, proposed, True)]
    return []


def written_by(entries: Sequence[Written], generated: str, own: str | None) -> WrittenBy | None:
    """Who wrote the words shown now, from the object's standing entries (oldest first) and its two texts
    (the generated one, the PO's column). An edit's entry speaks only while the column holds its words: an
    edit that typed the generated words back leaves them the analysis's."""
    if entries:
        last = entries[-1]
        writer = last.writer
        if (
            writer is not None
            and _same(last.words, shown(own, generated))
            and (own is not None or last.creates)
        ):
            return writer
    return "po" if own is not None else None


def rene_words(entries: Sequence[Written], generated: str, own: str | None) -> str | None:
    """René's last words for an object whose words shown are the PO's (`written_by` « po »): the base the
    marked edit compares the PO's words with (ADR-127 rule 5, the web's word diff). Walking the standing
    entries from the newest: his card applied as he wrote it gives its words, his card the PO edited first
    gives what he proposed, an entry where the PO made the object ends the walk with none (every word is
    theirs); no entry left: the analysis's own words. None when the words shown are not the PO's (they are
    René's, or the analysis's: the shown text is the base itself)."""
    if written_by(entries, generated, own) != "po":
        return None
    for entry in reversed(entries):
        if entry.actor == "rene":
            words = entry.words if entry.writer == "rene" else entry.proposed
            if words is not None:
                return words
        if entry.creates:
            return None
    return generated


def standing_entries() -> Select[*LogRow]:
    """Every entry that wrote words and still stands (not an undo, not undone), oldest first, with the payload
    of the card it came from."""
    undo = aliased(ChangeLog)
    undone = exists().where(undo.undoes_id == ChangeLog.id)
    log = ChangeLog
    return (
        select(log.operation, log.actor, log.targets, log.before, log.after, ChangeProposal.payload)
        .outerjoin(ChangeProposal, ChangeProposal.id == ChangeLog.proposal_id)
        .where(ChangeLog.operation.in_(WORD_OPERATIONS), ChangeLog.undoes_id.is_(None), ~undone)
        .order_by(ChangeLog.id)
    )


def entries_by_key(rows: Iterable[LogRow]) -> dict[str, list[Written]]:
    """The statement's rows, each object's entries oldest first."""
    grouped: dict[str, list[Written]] = defaultdict(list)
    for row in rows:
        if row[2]:  # a row names its object first; none: nothing to attribute
            for entry in entries_of(row):
                grouped[entry.key].append(entry)
    return grouped


async def read_written(session: AsyncSession) -> Mapping[str, list[Written]]:
    """One query: every object's standing entries that wrote words, by key."""
    return entries_by_key(await session.execute(standing_entries()))
