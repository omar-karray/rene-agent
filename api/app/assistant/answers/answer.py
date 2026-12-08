"""The answer's shape: what the answer call returns, and the citations the chat's events carry.

`Answer` is the structured output of the answer call (rule 2): `reponse` first, so it streams first, then
`refs`, written as keys (« REQ-34 », « FB-212 », « wiki:123 »), the grammar the model reads in every tool row
(ADR-060). `Ref` is a citation as the web receives it: a type and an integer id.
"""

from typing import cast

from pydantic import BaseModel, ConfigDict, Field

from app.assistant.refs import REF_TYPES, ObjectRef, RefType, parse_ref

ANSWER_CHARS = 1500
MAX_REFS = 8


class Ref(BaseModel):
    """A cited object as the chat's events carry it (the web's contract, unchanged by the keys)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: RefType
    id: int


class Answer(BaseModel):
    """What the PO reads. `reponse` comes first in the schema, so it streams first. `refs` are keys
    (« REQ-34 », « FB-212 », « wiki:123 »), the grammar the model read in every tool row (ADR-060)."""

    model_config = ConfigDict(extra="forbid")

    reponse: str = Field(min_length=1, max_length=ANSWER_CHARS)
    refs: list[str] = Field(max_length=MAX_REFS)

    def cited(self) -> list[Ref]:
        """Its refs for the chat's events; only called on a checked answer, whose refs parse."""
        return [wire(parse_ref(r, REF_TYPES)) for r in self.refs]


def wire(ref: ObjectRef) -> Ref:
    """A parsed citable key as the web receives it: its type and its integer id."""
    assert isinstance(ref.id, int)  # every citable type has an int id
    return Ref(type=cast(RefType, ref.type), id=ref.id)
