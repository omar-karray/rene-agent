"""René's counting tool, `count_feedback` (TU.4 lane A3, TOOLS_PLAN §3): how many feedback items match a
few filters, and how they split. Hard rule 1: the model never counts; a number of feedback items in an answer
comes from here, written by SQL.

- **Flux's own count.** The filters become the feed's `FeedFilters` and the total is the feed's `count_query`:
  for the same channel, kind and period, René's « 37 » and the Flux page's total are one number. The feed's
  conditions gain what Flux does not offer yet: a theme (`feedback_theme`), a segment (the account's), an
  account. `comptes` counts the distinct accounts (`count(distinct)`), `repartition` the split by channel,
  kind or segment (`group by`); never rows fetched and counted in Python.
- **Kinds are the needs' (analysis v2).** A feedback counts under every kind it carries (`domain/needs.py`):
  `kind=bug` counts a feedback whose second need is a defect, and the split by kind puts a feedback that asks
  and reports in both groups (the note says the groups may sum past the total). `resolution` keeps the
  feedback holding a need grounding resolved so (« combien de retours butent sur une limite connue ? »).
- **Periods are « the last N days »** (1 to 366) counted back from the demo clock (rule 13), exactly as Flux's
  `days` (`feed_routes.period_start`); no calendar months (owner decision 8, TOOLS_PLAN §8).
- **An account** is named by its key (« ACC-05 ») or its name, accents and case folded. A name that fits
  several accounts is refused with their names and keys (a French `ToolError`): code never picks one, the
  model asks the PO or calls again with the key.

The result holds keys (TH-12, ACC-05), codes, counts and the account's company name (never a person: no
contact is read). Its refs are the theme and the account it was filtered on, so the answer may cite them.
"""

import re
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.vocabulary import Channel, FeedbackKind, Resolution, Segment
from app.feed_routes import MAX_DAYS, AccountRow, CountGroup, FeedFilters, period_start
from app.graphs.assistant_base import (
    ThemeKey,
    ToolEnv,
    ToolError,
    ToolResult,
    day,
    keyed,
    merge_refs,
    model_text,
)
from app.graphs.assistant_refs import ObjectRef, fits_name, fold, name_words

GroupBy = Literal["aucun", "canal", "type", "segment"]
GROUPS: dict[GroupBy, CountGroup | None] = {
    "aucun": None,
    "canal": "channel",
    "type": "kind",
    "segment": "segment",
}
GROUP_KEY: dict[CountGroup, str] = {
    "channel": "canal",
    "kind": "type",
    "segment": "segment",
    "account": "compte",  # the split `list_accounts` reads (lane B3); `group_by` does not offer it
}
# The NULL group: a feedback not analysed yet has no kind; one of no known account, no segment.
NO_GROUP: dict[CountGroup, str] = {
    "channel": "inconnu",
    "kind": "non analysé",
    "segment": "sans compte",
    "account": "sans compte",
}
MAX_CANDIDATES = 8
NOTE = (
    "total : les retours qui passent tous les filtres (le total de la page Flux pour les mêmes filtres) ; "
    "comptes : les comptes clients distincts parmi eux (un retour sans compte n'en ajoute aucun)"
)
KIND_NOTE = (
    "par type, un retour compte sous chacun de ses types (un retour qui demande une fonctionnalité et "
    "signale un bug est dans les deux) : la somme des types peut dépasser le total"
)
_KEY = re.compile(r"(?:acc(?:ount)?)\s*[-:#]?\s*(\d{1,4})")


class CountFeedbackArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: ThemeKey | None = Field(
        None, description="seulement les retours de ce thème : sa clé TH-<n> (un thème déjà vu)"
    )
    channel: Channel | None = Field(
        None, description="seulement ce canal : email, intake (tickets), comment (commentaires), inapp"
    )
    kind: FeedbackKind | None = Field(
        None,
        description="seulement ce type de retour (bug, feature_request…) ; un retour qui demande une "
        "fonctionnalité et signale un bug compte dans les deux",
    )
    resolution: Resolution | None = Field(
        None,
        description="seulement les retours dont un besoin a ce verdict de la doc : known_limit (limite "
        "connue), exists (existe déjà), shipped (déjà livré), defect (défaut), new (rien de documenté)",
    )
    segment: Segment | None = Field(None, description="seulement les clients de ce segment")
    account: str | None = Field(
        None, min_length=2, max_length=80, description="seulement ce compte : son nom, ou sa clé ACC-<n>"
    )
    days: int | None = Field(
        None,
        ge=1,
        le=MAX_DAYS,
        description="seulement les N derniers jours (1 à 366) ; sans : depuis le début",
    )
    group_by: GroupBy = Field("aucun", description="répartir le total par canal, par type ou par segment")


# ── Accounts (pure) ─────────────────────────────────────────────────────────────────────────────────


def account_number(account_id: str) -> int:
    """ACC-05 → 5: the account's id in René's grammar (`assistant_refs`)."""
    return int(account_id.rsplit("-", 1)[1])


def resolve_account(asked: str, accounts: Sequence[AccountRow]) -> AccountRow:
    """The one account `asked` names: its key (ACC-05, acc5, account:5), its exact name, or the only name that
    fits. Several fit: a `ToolError` listing them, never a guess; none: a `ToolError` saying so."""
    text = " ".join(name_words(asked))
    shown = model_text(asked, 80)
    if key := _KEY.fullmatch(fold(asked).strip()):
        number = int(key.group(1))
        by_key = [a for a in accounts if account_number(a.id) == number]
        if not by_key:
            raise ToolError(
                f"le compte ACC-{number:02d} n'existe pas : écris le nom du compte ou sa clé ACC-nn"
            )
        return by_key[0]
    exact = [a for a in accounts if " ".join(name_words(a.name)) == text]
    candidates = exact or [a for a in accounts if text and fits_name(text.split(), a.name)]
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise ToolError(
            f"aucun compte ne s'appelle « {shown} » : écris le nom d'un compte rendu par un outil, "
            "ou sa clé ACC-nn"
        )
    listed = " ; ".join(f"{model_text(a.name, 120)} ({a.id})" for a in candidates[:MAX_CANDIDATES])
    more = f" et {len(candidates) - MAX_CANDIDATES} autres" if len(candidates) > MAX_CANDIDATES else ""
    raise ToolError(
        f"« {shown} » désigne plusieurs comptes : {listed}{more}. Ne choisis pas : demande à la PO lequel, "
        "ou rappelle count_feedback avec sa clé ACC-nn"
    )


# ── The tool ────────────────────────────────────────────────────────────────────────────────────────


def _period(days: int) -> str:
    return "le dernier jour" if days == 1 else f"les {days} derniers jours"


async def feed_filters(
    env: ToolEnv,
    *,
    theme: int | None = None,
    channel: Channel | None = None,
    kind: FeedbackKind | None = None,
    resolution: Resolution | None = None,
    segment: Segment | None = None,
    account: str | None = None,
    days: int | None = None,
) -> tuple[FeedFilters, AccountRow | None]:
    """Flux's filters for these arguments, and the account `account` names (`resolve_account`); a theme that
    does not exist is refused. `count_feedback` counts with them; the six's `list_items` pages with them."""
    data = env.data
    if theme is not None and not await data.exists("theme", theme):
        raise ToolError(f"le thème {ObjectRef('theme', theme)} n'existe pas : trouve sa clé avec get_themes")
    found = None if account is None else resolve_account(account, await data.accounts())
    filters = FeedFilters(
        channels=() if channel is None else (channel,),
        kinds=() if kind is None else (kind,),
        since=period_start(data.clock(), days),
        theme_id=theme,
        segment=segment,
        account_id=None if found is None else found.id,
        resolution=resolution,
    )
    return filters, found


async def count_feedback(args: CountFeedbackArgs, env: ToolEnv) -> ToolResult:
    filters, account = await feed_filters(
        env,
        theme=args.theme,
        channel=args.channel,
        kind=args.kind,
        resolution=args.resolution,
        segment=args.segment,
        account=args.account,
        days=args.days,
    )
    data = env.data
    by = GROUPS[args.group_by]
    counted = await data.count_feedback(filters, by)

    shown: dict[str, Any] = {}
    if args.theme is not None:
        shown["theme_ref"] = str(ObjectRef("theme", args.theme))
    if args.channel is not None:
        shown["canal"] = args.channel
    if args.kind is not None:
        shown["type"] = args.kind
    if args.resolution is not None:
        shown["verdict_doc"] = args.resolution
    if args.segment is not None:
        shown["segment"] = args.segment
    if account is not None:
        number = account_number(account.id)
        shown["compte"] = {
            **keyed("account", number, model_text(account.name, 120)),
            "segment": account.segment,
        }
    if args.days is not None:
        shown["periode"] = _period(args.days)
        shown["depuis"] = day(filters.since)
    out: dict[str, Any] = {
        "filtres": shown,
        "total": counted.total,
        "comptes": counted.accounts,
        "note": NOTE if by != "kind" else f"{NOTE} ; {KIND_NOTE}",
    }
    if by is not None:
        out["repartition"] = [
            {GROUP_KEY[by]: NO_GROUP[by] if group is None else group, "retours": n}
            for group, n in counted.groups
        ]
    refs = merge_refs(
        {"theme": [] if args.theme is None else [args.theme]},
        {"account": [] if account is None else [account_number(account.id)]},
    )
    return ToolResult(data=out, refs=refs, count=counted.total)
