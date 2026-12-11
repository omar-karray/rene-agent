"""Runs `propose_place`: René proposes where a need goes, from anywhere (ADR-112, plan L2.3, §3c), the PO
decides on its card, code applies.

`propose_place(feedback, besoin?, into)` names the need by its feedback (« le besoin de FB-<n> ») and says
where it goes:
- `REQ-<m>`, a saved request: `place` (`changes/ops/place.py`): an open need is placed, a placed one moves
  (« Ranger le besoin de FB-<n> dans REQ-<m> »);
- `plus_tard` or `sans_suite`: `release` (`changes/ops/release.py`): the need leaves its request, to come back
  later or for good (L4.6, ADR-113); refused for a request's last need, the merge proposed instead.

A base proposal: bound outside a skill and in every skill when writes are on. The feedback and the request
are ones the PO named, had on screen, or the conversation showed before customer words were read (rule 11).
A flagged feedback's need may be placed (no word of it is written), and its sentence never reaches the model.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, WithJsonSchema

from app.assistant.refs import ObjectRef, ObjectType, RefError, parse_ref
from app.assistant.tools.args import CompactArgs, FeedbackKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolResult
from app.assistant.tools.writes.proposal import propose
from app.assistant.tools.writes.which_need import need_of, number_field
from app.changes.ops.place import PlaceArgs
from app.changes.ops.release import ReleaseArgs
from app.domain.vocabulary import NeedAside

# Where a need may go besides a request, in the PO's words (`NeedAside`).
ASIDE_WORDS: dict[str, NeedAside] = {"plus_tard": "later", "sans_suite": "excluded"}
REQUEST: tuple[ObjectType, ...] = ("request",)


def _destination(value: object) -> object:
    """`REQ-<m>` → the request's id; `plus_tard` / `sans_suite` → the PO's choice; anything else raises a
    `ValueError` the retry shows."""
    if isinstance(value, str):
        word = value.strip().lower().replace(" ", "_").replace("-", "_")
        if word in ASIDE_WORDS:
            return ASIDE_WORDS[word]
        try:
            ident = parse_ref(value, REQUEST).id
        except RefError as e:
            raise ValueError("into : REQ-<n> (une demande), plus_tard ou sans_suite") from e
        return ident
    return value


Destination = Annotated[int | NeedAside, BeforeValidator(_destination), WithJsonSchema({"type": "string"})]


class ProposePlaceArgs(CompactArgs):
    feedback: FeedbackKey = Field(description="le retour d'où vient le besoin, FB-<n>")
    besoin: int | None = number_field()
    into: Destination = Field(
        description="où il va : REQ-<n> (une demande existante), plus_tard (sorti de sa demande, il "
        "reviendra) ou sans_suite (sorti de sa demande, il ne demande rien)"
    )


OPERATION_WORDS: dict[Literal["place", "release"], str] = {
    "place": "ranger le besoin",
    "release": "sortir le besoin de sa demande",
}


async def propose_place(args: ProposePlaceArgs, env: ToolEnv) -> ToolResult:
    """A `place` proposal (into a request) or a `release` one (« plus tard », « sans suite »)."""
    need = await need_of(env, args.feedback, args.besoin)
    feedback = ObjectRef("feedback", args.feedback)
    if isinstance(args.into, int):
        request = ObjectRef("request", args.into)
        return await propose(
            env,
            PlaceArgs(need=need.id, request=args.into),
            named=[feedback, request],
            operation=OPERATION_WORDS["place"],
            flagged=need.flagged,
        )
    return await propose(
        env,
        ReleaseArgs(need=need.id, choice=args.into),
        named=[feedback],
        operation=OPERATION_WORDS["release"],
        flagged=need.flagged,
    )
