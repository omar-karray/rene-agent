"""Runs the organising proposals: René proposes, the PO decides on its card, code applies (ADR-065, ADR-117,
plan LT). Each is a thin wrapper over one operation of `changes/ops/`, through the one proposal path
(`writes/proposal.py`):

- `propose_merge(absorbed, into)`: two requests (`merge`: the absorbed one's needs join the kept one) or two
  themes (`merge_theme`: the absorbed theme's requests join the kept one);
- `propose_move(request, theme)`: a request joins another theme (`move`);
- `propose_delete(ref, besoins?)`: a request that is not one (« Pas une demande », `delete`), its needs « sans
  suite » or « plus tard » (LT 5b); or an empty theme (`delete_theme`; one with requests is refused, and the
  merge proposed instead);
- `propose_theme(label, requests, summary?)`: a new theme from requests the PO names (`create_theme`): the
  model gives only the label and at most one sentence; code fills the rest.

Bound inside the skill « Organiser les demandes » (`skills/organiser/SKILL.md`), beside the base proposals.
The operations' own rules are the service's: a request that holds a story or the PO's priority never
disappears, nothing is merged into itself, a theme with requests is never deleted.
"""

from typing import Annotated, Literal

from pydantic import AfterValidator, AliasChoices, Field, WithJsonSchema

from app.assistant.refs import ObjectRef
from app.assistant.tools.args import CompactArgs, RequestKey, ThemeKey, request_field
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.writes.proposal import propose
from app.assistant.tools.writes.rename import target_of
from app.changes.ops.create_theme import CreateThemeArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.delete_theme import DeleteThemeArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.merge_theme import MergeThemeArgs
from app.changes.ops.move import MoveArgs
from app.domain.changes import MAX_CHARS, Target
from app.domain.vocabulary import NeedAside

# A request or a theme, by its typed key (« REQ-34 », « TH-12 », or a legacy form): a string to the model,
# its normalised key to code.
TargetKey = Annotated[
    str, AfterValidator(lambda value: target_of(value).key), WithJsonSchema({"type": "string"})
]

MAX_THEME_REQUESTS = 12  # requests one new theme groups in one proposal
# A deleted request's needs, in the PO's words (`NeedAside`).
ASIDE_WORDS: dict[str, NeedAside] = {"plus_tard": "later", "sans_suite": "excluded"}


class ProposeMergeArgs(CompactArgs):
    absorbed: TargetKey = Field(
        description="ce qui disparaît : une demande REQ-<n> (ses besoins rejoignent l'autre) ou un thème "
        "TH-<n> "
        "(ses demandes rejoignent l'autre)"
    )
    into: TargetKey = Field(description="ce qui reste, du même type : REQ-<n> ou TH-<n>")


class ProposeMoveArgs(CompactArgs):
    request: RequestKey = request_field("la demande à déplacer, REQ-<n>")
    theme: ThemeKey = Field(description="le thème où elle va, TH-<n>")


class ProposeDeleteArgs(CompactArgs):
    # `request` read as well: the tool deleted requests only before rev 2 (ADR-100's alias, the other way).
    ref: TargetKey = Field(
        validation_alias=AliasChoices("ref", "request"),
        description="une demande REQ-<n> qui n'en est pas une, ou un thème TH-<n> vide (sans demande)",
    )
    besoins: Literal["sans_suite", "plus_tard"] = Field(
        "sans_suite",
        description="une demande : ses besoins ne demandent rien (sans_suite) ou reviennent à ranger "
        "(plus_tard)",
    )


class ProposeThemeArgs(CompactArgs):
    label: str = Field(
        min_length=3, max_length=MAX_CHARS["theme"], description="le nom du thème, en français"
    )
    requests: list[RequestKey] = Field(
        min_length=1, max_length=MAX_THEME_REQUESTS, description="les demandes qu'il regroupe, REQ-<n>"
    )
    summary: str | None = Field(None, max_length=300, description="une phrase qui dit ce qu'il regroupe")


async def propose_merge(args: ProposeMergeArgs, env: ToolEnv) -> ToolResult:
    """A merge proposal: two requests (`merge`) or two themes (`merge_theme`)."""
    absorbed, into = Target.parse(args.absorbed), Target.parse(args.into)
    if absorbed.type != into.type:
        raise ToolError("on fusionne deux demandes, ou deux thèmes : pas une demande avec un thème")
    named = [ObjectRef(absorbed.type, absorbed.id), ObjectRef(into.type, into.id)]
    if absorbed.type == "theme":
        body = MergeThemeArgs(absorbed=absorbed.id, into=into.id)
        return await propose(env, body, named=named, operation="fusionner les thèmes")
    return await propose(
        env, MergeArgs(absorbed=absorbed.id, into=into.id), named=named, operation="fusionner"
    )


async def propose_move(args: ProposeMoveArgs, env: ToolEnv) -> ToolResult:
    """A move proposal: `request` to `theme`."""
    named = [ObjectRef("request", args.request), ObjectRef("theme", args.theme)]
    return await propose(
        env, MoveArgs(request=args.request, theme=args.theme), named=named, operation="déplacer"
    )


async def propose_delete(args: ProposeDeleteArgs, env: ToolEnv) -> ToolResult:
    """A « Pas une demande » proposal on a request, with its needs' fate; or an empty theme deleted."""
    target = Target.parse(args.ref)
    named = [ObjectRef(target.type, target.id)]
    if target.type == "theme":
        return await propose(
            env, DeleteThemeArgs(theme=target.id), named=named, operation="supprimer le thème"
        )
    body = DeleteArgs(request=target.id, choice=ASIDE_WORDS[args.besoins])
    return await propose(env, body, named=named, operation="pas une demande")


async def propose_theme(args: ProposeThemeArgs, env: ToolEnv) -> ToolResult:
    """A new theme from the requests named: the label (and a sentence) the model's, the rest code's."""
    requests = tuple(dict.fromkeys(args.requests))
    body = CreateThemeArgs(label=args.label.strip(), summary=args.summary, requests=requests)
    named = [ObjectRef("request", r) for r in requests]
    return await propose(env, body, named=named, operation="nouveau thème")
