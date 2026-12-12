"""Runs `propose_rename`: René proposes a new title for a request or a theme, the PO decides (Appliquer,
Modifier, Ignorer), code applies (ADR-063, ADR-112).

`propose_rename(ref, title)` writes a `rename` proposal through the one proposal path (`writes/proposal.py`)
and nothing else; its card's buttons (`POST /proposals/{id}/decision`) or her typed « oui » apply it. A base
proposal: bound outside a skill and in every skill when writes are on. Bounded by provenance, never by her
wording (ADR-112): the target is one the PO named, had on screen or the conversation showed before this turn
read customer words (rule 11); the title is checked by code (`domain/changes.clean_title`): trimmed,
non-empty, at most the column's length, different from what is shown.

The target is a typed key, `REQ-34` or `TH-12` (D1); the legacy forms `request:34` and `theme:12` are read
too.
"""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.assistant.refs import ObjectRef, RefError, parse_ref
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolResult
from app.assistant.tools.writes.proposal import propose
from app.changes.ops.rename import RenameArgs
from app.domain.changes import MAX_CHARS, Target, TargetKeyError


def target_of(ref: str) -> Target:
    """The target a key names: `REQ-34` / `TH-12`, or the legacy `request:34` / `theme:12`. Anything else
    raises a `ValueError`, whose message the retry shows the model."""
    try:
        return Target.parse(ref)
    except TargetKeyError:
        pass
    try:
        parsed = parse_ref(ref, ("request", "theme"))
    except RefError as e:
        raise ValueError(f"référence invalide {ref[:40]!r} : REQ-<n> (demande) ou TH-<n> (thème)") from e
    return Target("request" if parsed.type == "request" else "theme", int(parsed.id))


class ProposeRenameArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str = Field(
        min_length=3, max_length=40, description="la demande ou le thème à renommer : REQ-<n> ou TH-<n>"
    )
    title: str = Field(
        min_length=1,
        max_length=MAX_CHARS["request"],
        description="le nouveau titre, en français : celui de la PO, sinon le tien d'après les données",
    )

    @field_validator("ref")
    @classmethod
    def _target(cls, value: str) -> str:
        """Normalises the key to its typed form (`request:34` → `REQ-34`)."""
        return target_of(value).key

    def target(self) -> Target:
        """The proposal's target, parsed from the normalised key."""
        return Target.parse(self.ref)


async def propose_rename(args: ProposeRenameArgs, env: ToolEnv) -> ToolResult:
    """A `rename` proposal; its card says the title shown now and the one proposed (`proposal.card_data`)."""
    target = args.target()
    named = [ObjectRef(target.type, target.id)]
    return await propose(
        env, RenameArgs(target=target.key, title=args.title), named=named, operation="renommer"
    )
