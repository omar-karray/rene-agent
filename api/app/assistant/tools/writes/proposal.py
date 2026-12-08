"""What René's proposal tools share (ADR-063, ADR-065, René v2.3): the guards, the refusals, the card.

Every proposal tool writes a `change_proposal` and nothing else; the PO's card (or her typed « oui ») is the
only way it applies (hard rule 4). Before writing, code checks, in this order:
- the port is there (`ASSISTANT_WRITES` on);
- one proposal per turn: the PO decides one change at a time;
- the PO asked for it: her own message (`propose_rename`, `propose_priority`) or the skill she started
  (`propose_merge`, `propose_move`, `propose_delete`, bound only inside « Organiser les demandes »); a
  customer text read in a tool result can do neither;
- every object it names is one the PO named, had on screen or saw in the conversation before this turn read
  customer words (`ToolEnv.writable`, rule 11).
Then the service checks the operation's own rules (a story or the PO's priority holds the request, the same
request twice…): a refusal comes back as a French `ToolError` the model reads, never as a failed turn.
"""

from typing import Any

from app.assistant.refs import ObjectRef, RecordType
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import Proposals
from app.assistant.tools.result import ToolError
from app.assistant.tools.text import model_text
from app.changes.service import ProposalView
from app.domain.changes import Refusal

ORGANISE = "organiser"  # the skill whose tools are merge, move and delete (`skills/organiser/SKILL.md`)

NOT_ENABLED = "les modifications ne sont pas activées : réponds sans rien proposer"
ONE_AT_A_TIME = "une proposition par message : la PO décide d'abord de celle-ci avec sa carte"
NOT_IN_SKILL = (
    "cette proposition ne se fait que dans « Organiser les demandes », que la PO lance elle-même "
    "(/organiser) : ne propose rien, réponds-lui"
)
NOT_NAMED = (
    "{key} n'a été ni nommé par la PO, ni sélectionné à l'écran, ni vu dans la conversation avant la lecture "
    "de textes clients : demande-lui si c'est bien de {key} qu'il s'agit"
)

# What the model reads when the service refuses an operation, by `OperationRefused.reason`.
REFUSED: dict[Refusal, str] = {
    "same_request": "c'est la même demande des deux côtés : rien à proposer",
    "same_theme": "la demande est déjà dans ce thème : rien à proposer",
    "last_need": "c'est le seul besoin de sa demande : propose plutôt de fusionner les deux demandes",
    "has_story": "une story a été rédigée à partir de cette demande : elle ne peut pas disparaître",
    "has_po_priority": "la PO a fixé la priorité de cette demande : elle ne peut pas disparaître",
}

NEXT = (
    "la PO applique ou ignore la proposition avec les boutons de sa carte ; rien ne change sans sa décision"
)


def port_for(env: ToolEnv, *, intent: bool, skill: str | None = None) -> Proposals:
    """The proposals port when a proposal may be written now; a `ToolError` saying why not otherwise.
    `intent`: the PO's message asked for this change; `skill`: the skill the tool belongs to (its intent)."""
    if env.changes is None:
        raise ToolError(NOT_ENABLED)
    if env.proposed:
        raise ToolError(ONE_AT_A_TIME)
    if skill is not None and env.skill != skill:
        raise ToolError(NOT_IN_SKILL)
    if skill is None and not intent:
        raise ToolError("la PO n'a pas demandé ce changement dans son message : ne propose rien, réponds-lui")
    return env.changes


def check_named(env: ToolEnv, *refs: ObjectRef) -> None:
    """Every object a proposal names may be written to this turn (rule 11); a `ToolError` otherwise."""
    for ref in refs:
        kind: RecordType = "theme" if ref.type == "theme" else "request"
        if ref.id not in env.writable.get(kind, frozenset()):
            raise ToolError(NOT_NAMED.format(key=ref))


def card_data(view: ProposalView, operation: str, **shown: Any) -> dict[str, Any]:
    """The card as the model reads it: which proposal, what it does (code's diff), and that the PO decides.
    Titles are generated from customer words: capped and defused."""
    detail = view.detail
    words = {
        "sujet": None if detail.subject is None else _named(detail.subject.key, detail.subject.title),
        "destination": None
        if detail.destination is None
        else _named(detail.destination.key, detail.destination.title),
        "source": None if detail.source is None else _named(detail.source.key, detail.source.title),
        "besoins": detail.needs,
    }
    return {
        "proposal_id": view.id,
        "cible": view.target.key,
        "operation": operation,
        **{k: v for k, v in words.items() if v is not None},
        **shown,
        "statut": view.status,
        "next": NEXT,
    }


def _named(key: str, title: str) -> dict[str, Any]:
    return {"ref": key, "label": model_text(title, 120)}
