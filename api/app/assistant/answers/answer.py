"""The answer's shape: what the answer call returns, and the citations the chat's events carry.

`Answer` is the structured output of the answer call (rule 2): `reponse` first, so it streams first, then
`refs`, written as keys (« REQ-34 », « FB-212 », « wiki:123 »), the grammar the model reads in every tool row
(ADR-060), then `changes_announced`: what the answer says René proposed or drafted this turn, which code
compares with what the turn's tools really made (rev 2 rule 3, ADR-112). `Ref` is a citation as the web
receives it: a type and an integer id.
"""

from typing import Any, Literal, cast, get_args

from pydantic import BaseModel, ConfigDict, Field

from app.assistant.refs import REF_TYPES, ObjectRef, RefType, parse_ref

ANSWER_CHARS = 1500
MAX_REFS = 8

# What an answer may announce René did this turn: a change proposed on a card (or a card the PO decided by a
# typed « oui »), a story drafted. Code checks each against the turn's records (`answers/promises.py`).
Announced = Literal["proposition", "story"]
ANNOUNCED: tuple[Announced, ...] = get_args(Announced)
MAX_ANNOUNCED = 4
ANNOUNCED_HELP = (
    "ce que la réponse annonce comme fait dans ce message par un outil : « proposition » (une carte de "
    "changement qu'un outil a créée ou que la PO a décidée), « story » (une story qu'un outil a rédigée) ; "
    "liste vide quand la réponse n'annonce ni proposition ni story"
)


def _every_field_required(schema: dict[str, Any]) -> None:
    """The schema the model reads lists every field as required, `changes_announced` included: a json_schema
    call then always writes it (a grammar-constrained server cannot leave it out), while code still reads an
    answer without it (a test's scripted answer, an old fixture) as announcing nothing."""
    schema["required"] = list(schema["properties"])


class Ref(BaseModel):
    """A cited object as the chat's events carry it (the web's contract, unchanged by the keys)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: RefType
    id: int


class Answer(BaseModel):
    """What the PO reads. `reponse` comes first in the schema, so it streams first. `refs` are keys
    (« REQ-34 », « FB-212 », « wiki:123 »), the grammar the model read in every tool row (ADR-060)."""

    # The docstring above is the schema's description, sent to the model: kept as it was.
    model_config = ConfigDict(extra="forbid", json_schema_extra=_every_field_required)

    reponse: str = Field(min_length=1, max_length=ANSWER_CHARS)
    refs: list[str] = Field(max_length=MAX_REFS)
    # Last, so the model writes it after its text: what that text announces, never read from its words (§10).
    changes_announced: list[Announced] = Field(
        default_factory=list, max_length=MAX_ANNOUNCED, description=ANNOUNCED_HELP
    )

    def cited(self) -> list[Ref]:
        """Its refs for the chat's events; only called on a checked answer, whose refs parse."""
        return [wire(parse_ref(r, REF_TYPES)) for r in self.refs]


def wire(ref: ObjectRef) -> Ref:
    """A parsed citable key as the web receives it: its type and its integer id."""
    assert isinstance(ref.id, int)  # every citable type has an int id
    return Ref(type=cast(RefType, ref.type), id=ref.id)
