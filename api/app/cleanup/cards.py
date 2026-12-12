"""A cleanup candidate → the operation its card proposes (LT 5c). Pure: no I/O, no model.

Every card is code's: the candidate says the operation and its objects, the change service checks it as it
checks any card (a request that holds a story or the PO's priority never disappears, `has_story`,
`has_po_priority`; the rows changed since: stale) and applies it on the PO's click only.

    duplicate      merge the later request into the older one (`merge`)
    thin_request   « Pas une demande », its need « plus tard » proposed (`delete`); the PO picks
                   « Sans suite » or « Plus tard » at the click (LT 5b)
    thin_theme     an empty theme deleted (`delete_theme`), a single-request one merged into the closest
                   (`merge_theme`)
    homeless_need  a new request of the need (`create`): its title is the need's sentence, the PO may write
    waiting_need   their own (« Modifier »), or set the need aside (« Plus tard », « Sans suite »)
"""

from app.changes.ops.base import OperationArgs
from app.changes.ops.create import CreateArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from app.cleanup.candidates import Candidate
from app.cleanup.facts import NeedText
from app.domain.changes import MAX_CHARS
from app.domain.keys import format_key

# A new request's description, by code: what it holds and where it came from (the PO reads the need beside).
CREATED = "Demande créée pendant le ménage du backlog, à partir du besoin {key}."


class NoCard(LookupError):
    """The candidate's objects are gone from the backlog read now: no card to make."""


def card_of(candidate: Candidate, needs: dict[int, NeedText]) -> OperationArgs:
    """The operation the candidate's card proposes (the module's note); `NoCard` for a need gone."""
    match candidate.kind:
        case "duplicate":
            assert candidate.into is not None
            return MergeArgs(absorbed=candidate.subject, into=candidate.into)
        case "thin_request":
            return DeleteArgs(request=candidate.subject, choice="later")
        case "thin_theme":
            if candidate.into is None:
                return DeleteThemeArgs(theme=candidate.subject)
            return MergeThemeArgs(absorbed=candidate.subject, into=candidate.into)
        case "homeless_need" | "waiting_need":
            need = needs.get(candidate.subject)
            if need is None:
                raise NoCard(f"need {candidate.subject} is no longer the cleanup's")
            return CreateArgs(
                kind=need.kind,
                title=" ".join(need.statement.split())[: MAX_CHARS["request"]],
                description=CREATED.format(key=format_key("need", need.id)),
                needs=(need.id,),
            )
