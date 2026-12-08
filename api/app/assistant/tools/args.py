"""Defines the shared shapes of tool arguments: strict models, keys read as ids, and compact schemas.

Every bound tool's JSON schema is sent with every agent call. `StrictArgs` refuses unknown fields; an invalid
call gets one retry through an error message. `ThemeKey` and `RequestKey` are a string to the model
(« TH-12 ») and the object's id to code. The v2 tools' arguments derive from `CompactArgs`, whose schema keeps
what the model reads (types, enums, descriptions, real defaults) and drops what it does not (titles, `null`
alternatives, `default: null`).
"""

from collections.abc import Mapping
from functools import partial
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, WithJsonSchema

from app.assistant.refs import RefType, parse_ref


def _key_id(kind: RefType, value: object) -> object:
    """The id behind a tool argument naming one object of `kind`: its key (« TH-12 », or a legacy form) or
    its number."""
    if isinstance(value, str):
        ident = parse_ref(value, (kind,)).id  # a `RefError` (a ValueError) shows the grammar for the retry
        assert isinstance(ident, int)  # every keyed type has an int id
        return ident
    return value  # an int, checked as such; anything else is refused by the field's type


# Tool arguments naming one object by its key: a string to the model (« TH-12 »), the object's id to code.
ThemeKey = Annotated[int, BeforeValidator(partial(_key_id, "theme")), WithJsonSchema({"type": "string"})]
RequestKey = Annotated[int, BeforeValidator(partial(_key_id, "request")), WithJsonSchema({"type": "string"})]


def compact_schema(schema: Any) -> Any:
    """A JSON schema without what a model does not read: every `title`, a `default` of null, and the `null`
    branch of an optional field (`anyOf: [X, {type: null}]` becomes X, its description kept)."""
    if isinstance(schema, list):
        return [compact_schema(s) for s in schema]
    if not isinstance(schema, Mapping):
        return schema
    out = {k: compact_schema(v) for k, v in schema.items() if k != "title" or not isinstance(v, str)}
    if "default" in out and out["default"] is None:
        del out["default"]
    branches = out.get("anyOf")
    if isinstance(branches, list):
        kept = [b for b in branches if b != {"type": "null"}]
        if len(kept) == 1 and len(kept) < len(branches):
            del out["anyOf"]
            out = {**kept[0], **out}
    return out


class CompactArgs(BaseModel):
    """Tool arguments whose schema is `compact_schema`'s (the module's docstring says why)."""

    model_config = ConfigDict(extra="forbid")

    @classmethod
    def model_json_schema(cls, *args: Any, **kwargs: Any) -> dict[str, Any]:
        return compact_schema(super().model_json_schema(*args, **kwargs))  # type: ignore[no-any-return]


MAX_LIMIT = 10  # the most rows a v1 list returns in one call


# The base of the v1 tools' arguments: an unknown field is refused, and the retry shows the model why.
class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def clamp(value: int) -> int:
    """A requested row count kept between 1 and `MAX_LIMIT`."""
    return max(1, min(value, MAX_LIMIT))
