"""The one way René proposes a change (ADR-112, ADR-117, plan §3c): every proposal tool goes through
`propose`.

A proposal tool builds the operation's typed arguments (`changes/ops/`, the same body `POST /changes` takes)
and hands them here with the objects they name. `propose` then, in this order:
- takes the proposals port, when a proposal may be written now (`port_for`): writes are on
  (`ASSISTANT_WRITES`), no proposal ran yet this turn (the PO decides one change at a time), and the PO
  asks for a change (the intent reader's reading, or none read: `ToolEnv.asks_change`; never a word list,
  ADR-112);
- checks that every object it names may be written to this turn (`check_named`): one the PO named, had on
  screen, or the conversation showed before this turn read customer words (`ToolEnv.writable`, rule 11);
- refuses a change whose card already waits in this conversation (`waiting_card`, René logic 2): the same
  operation on the same keys (a rename: with the same title), said as a fact by its id (ADR-125 (4));
- writes the waiting proposal through the changes service, whose operation checks its own rules (a story or
  the PO's priority holds a request, the same request twice…): a refusal comes back as a French `ToolError`
  the model reads, never as a failed turn;
- returns the card as the model reads it (`card_data`), and the proposal's id the tools node records in the
  turn (`ToolResult.proposal_id`: one change at a time, and what the answer check compares with).

Nothing here applies anything: the PO's card (or her typed « oui ») is the only way a proposal applies (hard
rule 4).
"""

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import BaseModel, ValidationError

from app.assistant.refs import ObjectRef, RefType
from app.assistant.tools.args import invalid_args
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import Proposals
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.text import model_text
from app.changes.ops.base import OperationArgs
from app.changes.service import ProposalView
from app.domain.changes import (
    ChangeDetail,
    Named,
    NeedNamed,
    OperationRefused,
    Refusal,
    TargetNotFound,
    TitleProblem,
    TitleRefused,
)

ORGANISE = "organiser"  # « Organiser les demandes » (`skills/organiser/SKILL.md`)
ANALYSE = "analyser"  # « Analyser les retours » (`skills/analyser/SKILL.md`)

NOT_ENABLED = "les modifications ne sont pas activées : réponds sans rien proposer"
ONE_AT_A_TIME = "une proposition par message : la PO décide d'abord de celle-ci avec sa carte"
NOT_ASKED = (
    "la PO n'a pas demandé de changement dans ce message : ne propose rien ; si un changement serait utile, "
    "dis-le-lui en une phrase et laisse-la le demander"
)
NOT_NAMED = (
    "{key} n'a été ni nommé par la PO, ni sélectionné à l'écran, ni vu dans la conversation avant la lecture "
    "de textes clients : demande-lui si c'est bien de {key} qu'il s'agit"
)

# What the model reads when the service refuses an operation, by `OperationRefused.reason`: each says what
# René can do instead, so a refusal leads somewhere (plan LT 5b).
REFUSED: dict[Refusal, str] = {
    "same_request": "c'est la même demande des deux côtés : rien à proposer",
    "same_theme": "c'est déjà là : la demande est dans ce thème, ou c'est le même thème des deux côtés",
    "last_need": (
        "c'est le seul besoin de sa demande : propose plutôt de fusionner les deux demandes (propose_merge)"
    ),
    "has_story": (
        "une story a été rédigée à partir de cette demande : elle ne peut pas disparaître ; propose plutôt "
        "de la renommer ou de la déplacer"
    ),
    "has_po_priority": (
        "la PO a fixé la priorité de cette demande : elle ne peut pas disparaître tant que cette priorité "
        "reste ; dis-le-lui"
    ),
    "is_bug": "c'est un bug : il passe par sa sévérité (propose_bug_change), pas par une priorité RICE",
    "same_priority": "la demande a déjà ces valeurs : rien ne change, aucune proposition",
    "not_open": "ce besoin a été rangé ou mis de côté entre-temps : relis le retour avant de proposer",
    "not_empty": (
        "ce thème contient encore des demandes : il ne peut pas être supprimé ; propose plutôt de le "
        "fusionner dans un autre thème (propose_merge)"
    ),
    "other_feedback": "deux besoins ne se fusionnent que s'ils viennent du même retour",
    "not_verbatim": (
        "chaque citation doit être recopiée mot pour mot du retour : relis le retour (get_items) et cite-le "
        "exactement"
    ),
    "not_placed": "ce besoin n'est dans aucune demande : il n'y a rien dont le sortir",
    "unchanged": "c'est déjà le cas : rien ne change, aucune proposition",
    "same_need": "c'est le même besoin des deux côtés : rien à proposer",
    "not_bug": "cette demande n'est pas un bug : cette action ne vaut que pour un bug",
}

REFUSED_TITLE: dict[TitleProblem, str] = {
    "empty": "le titre proposé est vide",
    "too_long": "le titre proposé est trop long",
    "unchanged": "c'est déjà le titre affiché : rien à proposer",
}

# René logic 1: a refusal that means « it is already so » states the fact, by key and value, and why when a
# proposal of this conversation did it (« TH-124 s'appelle déjà « … » (proposition 123 appliquée) »): the
# model then tells the PO what is true instead of « rien n'a changé ».
ALREADY_TITLED = "{key} s'appelle déjà « {title} »{why} : rien à proposer"
ALREADY_IN = "{key} est déjà dans {theme}{why} : rien à proposer"
ALREADY_SO = "{key} : c'est déjà le cas{why} ; rien ne change, aucune proposition"
ALREADY_WAITING = (
    "la proposition {id} ({keys}) attend déjà la décision de la PO : ne la propose pas une seconde fois ; "
    "dis-lui que sa carte l'attend dans la conversation"
)
# The operations whose keys say the whole change (a rename: with its title): a second card for them is the
# same card. The others carry a value (a status, a sentence, a priority) that two cards may differ by.
SAME_BY_KEYS = frozenset(
    {"rename", "merge", "move", "delete", "merge_theme", "delete_theme", "exclude", "include"}
)
APPLIED_BY = " (proposition {id} appliquée)"

NEXT = (
    "la PO applique ou ignore la proposition avec les boutons de sa carte ; rien ne change sans sa décision"
)


def body[M: BaseModel](model: type[M], **fields: Any) -> M:
    """An operation's arguments (or a part of them) built from what the model gave; a French `ToolError`
    saying which field is wrong (a sentence too short, a quote missing) otherwise, never a failed turn."""
    try:
        return model(**fields)
    except ValidationError as e:
        raise ToolError(f"proposition invalide : {invalid_args(model, e)}") from e


def port_for(env: ToolEnv) -> Proposals:
    """The proposals port when a proposal may be written now; a `ToolError` saying why not otherwise."""
    if env.changes is None:
        raise ToolError(NOT_ENABLED)
    if env.proposed:
        raise ToolError(ONE_AT_A_TIME)
    if not env.asks_change:
        raise ToolError(NOT_ASKED)
    return env.changes


def check_named(env: ToolEnv, *refs: ObjectRef) -> None:
    """Every object a proposal names may be written to this turn (rule 11); a `ToolError` otherwise."""
    for ref in refs:
        if ref.id not in env.writable.get(ref.type, frozenset()):
            raise ToolError(NOT_NAMED.format(key=ref))


async def propose(
    env: ToolEnv,
    args: OperationArgs,
    *,
    named: Sequence[ObjectRef],
    operation: str,
    shown: Mapping[str, Any] | None = None,
    annex: Mapping[str, Any] | None = None,
    preview: dict[str, Any] | None = None,
    flagged: bool = False,
) -> ToolResult:
    """The proposal of `args`, written when the guards hold (the module's docstring): its card as the model
    reads it, the objects it names as citable refs, and its id. `operation`: the card's word for the model
    (« fusionner »); `shown`: what the tool adds to the card (the titles, a priority's moves); `annex`: what
    the PO's card shows beside the diff; `preview`: a priority's what-if, for the chat's card; `flagged`: the
    need comes from a flagged feedback, whose words never reach the model (rule 11)."""
    port = port_for(env)
    check_named(env, *named)
    if (same := await waiting_card(env, args, named)) is not None:
        keys = ", ".join(map(str, named))
        raise ToolError(ALREADY_WAITING.format(id=same.id, keys=keys))
    try:
        view = await port.propose(args, env.thread_id, annex)
    except TargetNotFound as e:
        if len(named) == 1:
            raise ToolError(f"{named[0]} n'existe pas (ou plus)") from e
        raise ToolError(f"{', '.join(map(str, named))} : l'un d'eux n'existe pas (ou plus)") from e
    except OperationRefused as e:
        raise ToolError(await refused(env, e.reason, args, named)) from e
    except TitleRefused as e:
        title = getattr(args, "title", None)
        if e.problem == "unchanged" and isinstance(title, str) and named:
            why = await applied_by(env, named[0])
            raise ToolError(
                ALREADY_TITLED.format(key=named[0], title=model_text(" ".join(title.split()), 300), why=why)
            ) from e
        raise ToolError(REFUSED_TITLE[e.problem]) from e
    refs = merge_refs(*({_ref_type(r): [int(r.id)]} for r in named))
    return ToolResult(
        data=card_data(view, operation, flagged=flagged, **(shown or {})),
        refs=refs,
        count=1,
        proposal_id=view.id,
        preview=preview,
    )


async def refused(env: ToolEnv, reason: Refusal, args: OperationArgs, named: Sequence[ObjectRef]) -> str:
    """What the model reads for a refused operation: the fact, by key, when the refusal means « it is already
    so » (a move to the request's own theme, a need already set aside that way), with the proposal of this
    conversation that did it; the reason's words (`REFUSED`) otherwise."""
    if not named:
        return REFUSED[reason]
    if reason == "same_theme" and args.operation == "move" and len(named) == 2:
        return ALREADY_IN.format(key=named[0], theme=named[1], why=await applied_by(env, named[0]))
    if reason == "unchanged":
        return ALREADY_SO.format(key=named[0], why=await applied_by(env, named[0]))
    return REFUSED[reason]


async def waiting_card(env: ToolEnv, args: OperationArgs, named: Sequence[ObjectRef]) -> ProposalView | None:
    """The card of this conversation that still waits with this very change (`SAME_BY_KEYS`): the same
    operation on the same keys, a rename with the same title. None: no such card, or no conversation."""
    if env.changes is None or env.thread_id is None or args.operation not in SAME_BY_KEYS or not named:
        return None
    keys = {str(r) for r in named}
    title = getattr(args, "title", None)
    for view in await env.changes.in_thread(env.thread_id, APPLIED_LOOKBACK):
        if view.status != "waiting" or view.operation != args.operation or not keys <= _keys_of(view):
            continue
        if args.operation == "rename" and not (isinstance(title, str) and _same_title(title, view.after)):
            continue
        return view
    return None


def _keys_of(view: ProposalView) -> set[str]:
    """The keys a card's change names: its target, the request absorbed or moved, where it goes, the feedback
    (never the theme a move leaves: a move back there is another change)."""
    detail = view.detail
    named = (detail.subject, detail.destination)
    return {
        view.target.key,
        *(n.key for n in named if n is not None),
        *([detail.feedback] if detail.feedback else []),
    }


def _same_title(a: str, b: str) -> bool:
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


async def applied_by(env: ToolEnv, ref: ObjectRef) -> str:
    """« (proposition <n> appliquée) » when the latest proposal of this conversation on `ref` was applied:
    why the object already is what the model proposes; empty otherwise."""
    if env.changes is None or env.thread_id is None:
        return ""
    key = str(ref)
    for view in await env.changes.in_thread(env.thread_id, APPLIED_LOOKBACK):  # newest first
        if view.target.key == key:
            return APPLIED_BY.format(id=view.id) if view.status == "applied" else ""
    return ""


APPLIED_LOOKBACK = 20  # the thread's latest proposals read for `applied_by`


def _ref_type(ref: ObjectRef) -> RefType:
    assert ref.type in ("request", "theme", "feedback")  # what a proposal names (`check_named`)
    return ref.type


def card_data(view: ProposalView, operation: str, *, flagged: bool = False, **shown: Any) -> dict[str, Any]:
    """The card as the model reads it: which proposal, what it does (code's diff, by key), and that the PO
    decides. Titles and needs' sentences are generated from customer words: capped and defused; a flagged
    feedback's need is named by its feedback only."""
    return {
        "proposal_id": view.id,
        "cible": view.target.key,
        "operation": operation,
        **{k: v for k, v in diff_words(view.detail, flagged=flagged).items() if v is not None},
        **values(view, flagged=flagged),
        **shown,
        "statut": view.status,
        "next": NEXT,
    }


def diff_words(detail: ChangeDetail, *, flagged: bool = False) -> dict[str, Any]:
    """Code's diff as the model reads it: each object by its key and capped title, each need by its feedback
    and René's sentence (none for a flagged feedback); nothing is the model's own wording."""
    return {
        "sujet": _named(detail.subject),
        "source": _named(detail.source),
        "destination": _named(detail.destination),
        "besoin": _need(detail.need, flagged),
        "autre_besoin": _need(detail.other, flagged),
        "besoins": detail.needs,
        "demandes": detail.requests,
        "retour": detail.feedback,
        "choix": None if detail.choice is None else ASIDE[detail.choice],
    }


ASIDE = {"later": "plus tard", "excluded": "sans suite"}  # `NeedAside`, as the PO's card says it

# The operations whose diff is a value that changes (`ChangeDetail.before` / `after`): a need's sentence, a
# bug's status or severity, a request's kind. A priority's card says its own (`writes/priority.py`).
VALUE_OPERATIONS = frozenset(
    {"edit_need", "split_need", "merge_needs", "add_need", "bug_status", "bug_severity", "reclassify"}
)
NEED_SENTENCES = frozenset({"edit_need", "split_need", "merge_needs", "add_need"})  # René's or the PO's words


def values(view: ProposalView, *, flagged: bool = False) -> dict[str, Any]:
    """The value a proposal changes, before and after: a rename's titles; a need's sentence (none from a
    flagged feedback), a bug's status or severity, a request's kind. Capped and defused: a title or a
    sentence comes from customer words."""
    if view.operation == "rename":
        return {"titre_actuel": model_text(view.before, 300), "titre_propose": model_text(view.after, 300)}
    if view.operation not in VALUE_OPERATIONS or (flagged and view.operation in NEED_SENTENCES):
        return {}
    detail = view.detail
    return {"avant": model_text(detail.before, 300) or None, "apres": model_text(detail.after, 300) or None}


def _named(named: Named | None) -> dict[str, Any] | None:
    return None if named is None else {"ref": named.key, "label": model_text(named.title, 120)}


def _need(need: NeedNamed | None, flagged: bool) -> dict[str, Any] | None:
    if need is None:
        return None
    if flagged:
        return {"retour": need.feedback_key, "signale": True}
    return {"retour": need.feedback_key, "enonce": model_text(need.statement, 160)}
