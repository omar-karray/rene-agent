"""Runs `propose_place`: René proposes where a need goes, from anywhere (ADR-112, plan L2.3, §3c), the PO
decides on its card, code applies.

`propose_place(feedback, besoin?, into)` names the need by its feedback (« le besoin de FB-<n> ») and says
where it goes:
- `REQ-<m>`, a saved request: `place` (`changes/ops/place.py`): an open need is placed, a placed one moves
  (« Ranger le besoin de FB-<n> dans REQ-<m> »);
- `sortir`: `release` (`changes/ops/release.py`): the need leaves its request (« sortir le besoin de
  REQ-<m> »); the PO chooses on the card whether it comes back later or never (« Plus tard », « Sans suite »:
  rev 2 layer 4a, the choice is theirs at the click, not the model's). Refused for a request's last need (the
  merge is proposed instead) and for a need in no request. `plus_tard` and `sans_suite`, an older prompt's
  words, still read as `sortir`: the choice they named is dropped.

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

# Out of its request, the PO choosing at the click (« Plus tard », « Sans suite »); the two older words too.
OUT = "sortir"
OUT_WORDS = frozenset({OUT, "plus_tard", "sans_suite"})
REQUEST: tuple[ObjectType, ...] = ("request",)


def _destination(value: object) -> object:
    """`REQ-<m>` → the request's id; `sortir` → out of its request; anything else raises a `ValueError` the
    retry shows."""
    if isinstance(value, str):
        word = value.strip().lower().replace(" ", "_").replace("-", "_")
        if word in OUT_WORDS:
            return OUT
        try:
            ident = parse_ref(value, REQUEST).id
        except RefError as e:
            raise ValueError("into : REQ-<n> (une demande) ou sortir") from e
        return ident
    return value


Destination = Annotated[
    int | Literal["sortir"], BeforeValidator(_destination), WithJsonSchema({"type": "string"})
]


class ProposePlaceArgs(CompactArgs):
    feedback: FeedbackKey = Field(description="le retour d'où vient le besoin, FB-<n>")
    besoin: int | None = number_field()
    into: Destination = Field(
        description="où il va : REQ-<n> (une demande existante) ou sortir (hors de sa demande : la PO "
        "choisit sur la carte s'il reviendra plus tard ou s'il est sans suite)"
    )


OPERATION_WORDS: dict[Literal["place", "release"], str] = {
    "place": "ranger le besoin",
    "release": "sortir le besoin de sa demande",
}


async def propose_place(args: ProposePlaceArgs, env: ToolEnv) -> ToolResult:
    """A `place` proposal (into a request) or a `release` one (out of it, the PO's choice at the click)."""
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
        ReleaseArgs(need=need.id),
        named=[feedback],
        operation=OPERATION_WORDS["release"],
        flagged=need.flagged,
    )
