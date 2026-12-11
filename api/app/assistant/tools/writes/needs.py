"""Runs `propose_need_change`: René proposes a correction of what he read in a feedback, the PO decides on
its card, code applies (ADR-118, plan LN.3). One tool, five kinds, to keep the skills' tool count down:

- `edit`: the PO's own sentence for a need, or its kind (feature / bug) (`edit_need`);
- `split`: one need becomes two, each with its own sentence and its share of the quotes (`split_need`);
- `merge`: two needs of the same feedback become one, with one sentence (`merge_needs`);
- `add`: a need René missed, with at least one quote (`add_need`);
- `delete`: « ce besoin n'existe pas », a need René invented (`delete_need`).

Every quote must be the feedback's own words, verbatim: the operation checks it (`not_verbatim`). Rule 11: a
flagged feedback's words are never written, so a sentence or a quote is refused there; only its need's kind
may change, or a need be deleted. Bound in « Analyser les retours » and « Organiser les demandes ».
"""

from typing import Literal

from pydantic import Field

from app.analysis.reading.schema import MAX_QUOTES, STATEMENT_MAX
from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, FeedbackKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.writes.proposal import body, check_named, port_for, propose
from app.assistant.tools.writes.which_need import flagged_feedback, need_of, needs_of, number_field
from app.changes.ops.add_need import AddNeedArgs
from app.changes.ops.base import OperationArgs
from app.changes.ops.delete_need import DeleteNeedArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.merge_needs import MergeNeedsArgs
from app.changes.ops.split_need import NeedPart, SplitNeedArgs
from app.domain.vocabulary import NeedKind

NeedChange = Literal["edit", "split", "merge", "add", "delete"]

WORDS: dict[NeedChange, str] = {
    "edit": "reformuler le besoin",
    "split": "scinder le besoin",
    "merge": "fusionner les besoins",
    "add": "ajouter un besoin",
    "delete": "supprimer le besoin",
}
FLAGGED = (
    "{feedback} est signalé (consigne suspecte) : aucun de ses mots n'est écrit ; seul le type d'un besoin "
    "peut changer (edit avec kind), ou un besoin être supprimé"
)


class SplitPart(CompactArgs):
    statement: str = Field(max_length=STATEMENT_MAX, description="la phrase de ce besoin, en français")
    quotes: list[str] = Field(
        min_length=1, max_length=MAX_QUOTES, description="ses citations, mot pour mot dans le retour"
    )


class ProposeNeedChangeArgs(CompactArgs):
    op: NeedChange = Field(
        description="edit (reformuler, ou changer son type), split (scinder en deux), merge (fusionner deux "
        "besoins du retour), add (ajouter un besoin oublié), delete (ce besoin n'existe pas)"
    )
    feedback: FeedbackKey = Field(description="le retour, FB-<n>")
    besoin: int | None = number_field()
    autre_besoin: int | None = Field(None, ge=1, description="merge : le numéro du besoin qui disparaît")
    statement: str | None = Field(
        None, max_length=STATEMENT_MAX, description="edit, merge, add : la phrase du besoin, en français"
    )
    kind: NeedKind | None = Field(None, description="edit, add : feature ou bug")
    quotes: list[str] | None = Field(
        None, max_length=MAX_QUOTES, description="add : ses citations, mot pour mot dans le retour"
    )
    parts: list[SplitPart] | None = Field(
        None, min_length=2, max_length=2, description="split : les deux besoins, chacun avec ses citations"
    )


async def propose_need_change(args: ProposeNeedChangeArgs, env: ToolEnv) -> ToolResult:
    """A correction of a need, as one of the five need operations, when the guards hold."""
    feedback = ObjectRef("feedback", args.feedback)
    port_for(env)  # the guards first: nothing is read for a proposal that cannot be written
    check_named(env, feedback)
    flagged = await flagged_feedback(env, args.feedback, await needs_of(env, args.feedback))
    writes_words = args.op in ("split", "merge", "add") or args.statement is not None
    if flagged and writes_words:
        raise ToolError(FLAGGED.format(feedback=feedback))
    operation = await _operation(args, env)
    return await propose(env, operation, named=[feedback], operation=WORDS[args.op], flagged=flagged)


async def _operation(args: ProposeNeedChangeArgs, env: ToolEnv) -> OperationArgs:
    """The operation's body: the needs found by their numbers, the model's words where the operation takes
    them; a French `ToolError` for a field the kind needs and the call left out."""
    match args.op:
        case "add":
            if args.statement is None or args.kind is None or not args.quotes:
                raise ToolError("add : donne statement, kind et au moins une citation (quotes)")
            return body(
                AddNeedArgs,
                feedback=args.feedback,
                kind=args.kind,
                statement=args.statement,
                quotes=tuple(args.quotes),
            )
        case "edit":
            if args.statement is None and args.kind is None:
                raise ToolError("edit : donne la nouvelle phrase (statement), le type (kind), ou les deux")
            need = await need_of(env, args.feedback, args.besoin)
            return body(EditNeedArgs, need=need.id, statement=args.statement, kind=args.kind)
        case "split":
            if args.parts is None:
                raise ToolError(
                    "split : donne les deux besoins (parts), chacun avec sa phrase et ses citations"
                )
            need = await need_of(env, args.feedback, args.besoin)
            parts = tuple(body(NeedPart, statement=p.statement, quotes=tuple(p.quotes)) for p in args.parts)
            return body(SplitNeedArgs, need=need.id, parts=parts)
        case "merge":
            if args.autre_besoin is None or args.besoin is None or args.statement is None:
                raise ToolError("merge : donne besoin (gardé), autre_besoin (qui disparaît) et statement")
            kept = await need_of(env, args.feedback, args.besoin)
            absorbed = await need_of(env, args.feedback, args.autre_besoin)
            return body(MergeNeedsArgs, absorbed=absorbed.id, into=kept.id, statement=args.statement)
        case "delete":
            need = await need_of(env, args.feedback, args.besoin)
            return body(DeleteNeedArgs, need=need.id)
