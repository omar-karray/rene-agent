"""Defines the shared shapes of tool arguments: strict models, keys read as ids, and compact schemas.

Every bound tool's JSON schema is sent with every agent call. `StrictArgs` refuses unknown fields; an invalid
call gets one retry through an error message. `ThemeKey` and `RequestKey` are a string to the model
(« TH-12 ») and the object's id to code. The v2 tools' arguments derive from `CompactArgs`, whose schema keeps
what the model reads (types, enums, descriptions, real defaults) and drops what it does not (titles, `null`
alternatives, `default: null`).
"""

from collections.abc import Mapping, Sequence
from functools import partial
from typing import Annotated, Any, get_args

from pydantic import (
    AliasChoices,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationError,
    WithJsonSchema,
)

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
FeedbackKey = Annotated[
    int, BeforeValidator(partial(_key_id, "feedback")), WithJsonSchema({"type": "string"})
]
StoryKey = Annotated[int, BeforeValidator(partial(_key_id, "story")), WithJsonSchema({"type": "string"})]


def request_field(description: str) -> Any:
    """The one request a tool acts on: `request` in its schema, `ref` read as well. The readers name an
    object `ref` (`get_items`' `refs`), and a small model carries the word over: Gemma's what-if called
    `simulate_ranking` with `ref` twice and was refused twice (golden 2026-12-08, ADR-100). The schema the
    model reads is unchanged (the first choice names the field)."""
    return Field(validation_alias=AliasChoices("request", "ref"), description=description)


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


def _model_in(annotation: Any) -> type[BaseModel] | None:
    """The arguments model inside a field's type (`list[X]`, `X | None`), if any."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    return next((m for a in get_args(annotation) if (m := _model_in(a)) is not None), None)


def _model_at(model: type[BaseModel], path: Sequence[int | str]) -> type[BaseModel] | None:
    """The arguments model a location sits in (`changes.0.request` → the model of `changes`' items)."""
    for step in path:
        if isinstance(step, int):
            continue  # a list index: the same item model
        field = model.model_fields.get(step)
        inner = None if field is None else _model_in(field.annotation)
        if inner is None:
            return None
        model = inner
    return model


def invalid_args(model: type[BaseModel], error: ValidationError) -> str:
    """Why a tool call's arguments were refused, in the model's words (ADR-100): the field missing with what
    it holds, the field unknown, each other error by its place; then the fields that place accepts. The
    retry reads it: Pydantic's own dump (English, a URL per error) left Gemma repeating the same call."""
    said: list[str] = []
    places: dict[str, type[BaseModel]] = {}
    for e in error.errors():
        loc = [p for p in e["loc"] if isinstance(p, int | str)]
        where = ".".join(str(p) for p in loc) or "arguments"
        if e["type"] == "missing":
            parent = _model_at(model, loc[:-1])
            field = None if parent is None else parent.model_fields.get(str(loc[-1]))
            what = f" ({field.description})" if field is not None and field.description else ""
            said.append(f"champ manquant : {where}{what}")
        elif e["type"] == "extra_forbidden":
            said.append(f"champ inconnu : {where}")
        else:
            said.append(f"{where} : {e['msg'].removeprefix('Value error, ')}")  # our own French words
        if e["type"] in ("missing", "extra_forbidden") and (parent := _model_at(model, loc[:-1])) is not None:
            places[".".join(str(p) for p in loc[:-1] if isinstance(p, str)) or "arguments"] = parent
    fields = [f"{place} : {', '.join(m.model_fields)}" for place, m in places.items()]
    return " ; ".join(said) + (f" ; champs acceptés ({' ; '.join(fields)})" if fields else "")


MAX_LIMIT = 10  # the most rows a v1 list returns in one call


# The base of the v1 tools' arguments: an unknown field is refused, and the retry shows the model why.
class StrictArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")


def clamp(value: int) -> int:
    """A requested row count kept between 1 and `MAX_LIMIT`."""
    return max(1, min(value, MAX_LIMIT))
