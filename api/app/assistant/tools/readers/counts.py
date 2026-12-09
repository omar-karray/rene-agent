"""`count_feedback`: how many feedback items match a few filters, and how they split, counted by SQL.

Hard rule 1: the model never counts; a number of feedback items in an answer comes from here.

- **Flux's own count.** The filters become the feed's `FeedFilters` and the total is the feed's `count_query`:
  for the same channel, kind and period, René's « 37 » and the Flux page's total are one number. The feed's
  conditions gain what Flux does not offer: a theme (`feedback_theme`), a segment (the account's), an
  account. `comptes` counts the distinct accounts (`count(distinct)`), `repartition` the split by channel,
  kind or segment (`group by`); never rows fetched and counted in Python.
- **Kinds are the needs'.** A feedback counts under every kind it carries (`domain/needs.py`): `kind=bug`
  counts a feedback whose second need is a defect, and the split by kind puts a feedback that asks and
  reports in both groups (the note says the groups may sum past the total). `resolution` keeps the feedback
  holding a need grounding resolved so (« combien de retours butent sur une limite connue ? »).
- **Periods are « the last N days »** (1 to 366) counted back from the demo clock (rule 13), exactly as Flux's
  `days` (`screens.feed.period_start`); no calendar months. With no period, the result says it counted the
  whole history (`counted_over`).
- **An account** is named by its key (« ACC-05 ») or its name, accents and case folded. A name that fits
  several accounts is refused with their names and keys (a French `ToolError`): code never picks one, the
  model asks the PO or calls again with the key.
- **A subject** (`sujet`, ADR-076): the feedback whose text holds every word of it, by Postgres French full
  text (`screens.feed.mentions`: « exporter », « exports », « export » are one stem), with every other filter
  and split; said « N retours mentionnent « … » ». Exact and repeatable: a search by meaning has no natural
  cutoff (its count would be its limit), so it never counts. The count also gives its leads (`pistes`): the
  themes and requests holding most of the matched feedback, counted by SQL, so no model maps a word to a
  theme by guess.

The result holds keys (TH-12, ACC-05), codes, counts and the account's company name (never a person: no
contact is read). Its refs are the theme and the account it was filtered on, so the answer may cite them,
and a subject's leads.
"""

import re
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Select, func, select

from app.assistant.refs import ObjectRef, fits_name, fold, name_words
from app.assistant.tools.args import ThemeKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import SubjectLeads
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import amount, day, keyed
from app.assistant.tools.text import model_text
from app.changes.shown import request_title, theme_label
from app.db.models import CustomerRequest, Evidence, Theme, feedback_theme
from app.domain.vocabulary import Channel, FeedbackKind, Resolution, Segment
from app.screens.feed import MAX_DAYS, AccountRow, CountGroup, FeedFilters, ids_query, period_start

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
    "account": "compte",  # the split `list_accounts` reads; `group_by` does not offer it
}
# The NULL group: a feedback not analysed yet has no kind; one of no known account, no segment.
NO_GROUP: dict[CountGroup, str] = {
    "channel": "inconnu",
    "kind": "non analysé",
    "segment": "sans compte",
    "account": "sans compte",
}
MAX_CANDIDATES = 8
MAX_LEADS = 3  # themes and requests a count by subject names as leads
SUBJECT_CHARS = 80
NOTE = (
    "total : les retours qui passent tous les filtres (le total de la page Flux pour les mêmes filtres) ; "
    "comptes : les comptes clients distincts parmi eux (un retour sans compte n'en ajoute aucun)"
)
KIND_NOTE = (
    "par type, un retour compte sous chacun de ses types (un retour qui demande une fonctionnalité et "
    "signale un bug est dans les deux) : la somme des types peut dépasser le total"
)
SUBJECT_NOTE = (
    "sujet : les retours dont le texte contient chacun de ces mots, toutes formes comprises (exporter, "
    "exports, export) ; un retour qui dit la chose avec d'autres mots n'est pas compté : search_feedback "
    "cherche par le sens, sans total ; pistes : les thèmes et demandes qui regroupent le plus de ces retours"
)
NO_MENTION = (
    "aucun retour ne contient ce mot : essaie un autre mot (ou un seul mot), ou search_feedback pour "
    "chercher par le sens"
)
ALL_TIME = "tout l'historique (aucune période demandée)"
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
        description="seulement les N derniers jours (1 à 366), quand la question nomme une période ; "
        "sinon rien : tout l'historique",
    )
    sujet: str | None = Field(
        None,
        min_length=2,
        max_length=SUBJECT_CHARS,
        description="seulement les retours dont le texte contient ce mot (ou ces mots), toutes formes "
        "comprises : un ou deux mots du sujet, en français",
    )
    group_by: GroupBy = Field("aucun", description="répartir le total par canal, par type ou par segment")


# ── Accounts (pure) ─────────────────────────────────────────────────────────────────────────────────


def account_number(account_id: str) -> int:
    """ACC-05 → 5: the account's id in René's grammar (`refs.py`)."""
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
    """« the last N days », in French."""
    return "le dernier jour" if days == 1 else f"les {days} derniers jours"


def counted_over(days: int | None) -> str:
    """The period a count ran over, said by code beside the total (ADR-082): with no period asked, the
    whole history. A model may add a period the question did not name; the result says which period its
    number is for, in words the answer can reuse."""
    return f"sur {ALL_TIME if days is None else _period(days)}"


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
    subject: str | None = None,
) -> tuple[FeedFilters, AccountRow | None]:
    """Flux's filters for these arguments, and the account `account` names (`resolve_account`); a theme that
    does not exist is refused. `count_feedback` counts with them; v2's `list_items` pages with them."""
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
        subject=subject,
    )
    return filters, found


# ── A subject's leads: SQL (compiled in the tests) ──────────────────────────────────────────────────


def subject_themes_query(filters: FeedFilters, limit: int = MAX_LEADS) -> Select[*tuple[Any, ...]]:
    """The themes holding the most feedback that pass `filters`, the largest first (ties by id)."""
    n = func.count()
    return (
        select(Theme.id, theme_label(), n)
        .select_from(feedback_theme)
        .join(Theme, Theme.id == feedback_theme.c.theme_id)
        .where(feedback_theme.c.feedback_id.in_(ids_query(filters)))
        .group_by(Theme.id)  # the label depends on the id (its row's key)
        .order_by(n.desc(), Theme.id)
        .limit(limit)
    )


def subject_requests_query(filters: FeedFilters, limit: int = MAX_LEADS) -> Select[*tuple[Any, ...]]:
    """The requests whose evidence holds the most feedback that pass `filters`, the largest first."""
    n = func.count(Evidence.feedback_id.distinct())
    return (
        select(CustomerRequest.id, request_title(), CustomerRequest.kind, n)
        .select_from(Evidence)
        .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
        .where(Evidence.feedback_id.in_(ids_query(filters)))
        .group_by(CustomerRequest.id)  # title and kind depend on the id (its row's key)
        .order_by(n.desc(), CustomerRequest.id)
        .limit(limit)
    )


def leads_view(leads: SubjectLeads) -> dict[str, Any]:
    """A subject's leads as the model reads them: each theme and request with its share of the matches."""
    return {
        "themes": [
            {**keyed("theme", t.id, model_text(t.label, 120)), "retours_du_sujet": t.feedback}
            for t in leads.themes
        ],
        "requests": [
            {
                **keyed("request", r.id, model_text(r.title, 120)),
                "kind": r.kind,
                "retours_du_sujet": r.feedback,
            }
            for r in leads.requests
        ],
    }


def shown_filters(args: CountFeedbackArgs, account: AccountRow | None) -> dict[str, Any]:
    """The filters a count ran with, by their canonical names, for the PO's tool row: a key for a theme
    and an account, the subject as typed (capped), the period in days, the split."""
    shown: dict[str, Any] = {
        "days": args.days,
        "channel": args.channel,
        "kind": args.kind,
        "resolution": args.resolution,
        "segment": args.segment,
        "theme": None if args.theme is None else str(ObjectRef("theme", args.theme)),
        "account": None if account is None else str(ObjectRef("account", account_number(account.id))),
        "subject": None if args.sujet is None else model_text(args.sujet, SUBJECT_CHARS),
        "group_by": None if args.group_by == "aucun" else args.group_by,
    }
    return {k: v for k, v in shown.items() if v is not None}


async def count_feedback(args: CountFeedbackArgs, env: ToolEnv) -> ToolResult:
    """The `count_feedback` tool: the total, distinct accounts, the split, a subject's mention and leads."""
    filters, account = await feed_filters(
        env,
        theme=args.theme,
        channel=args.channel,
        kind=args.kind,
        resolution=args.resolution,
        segment=args.segment,
        account=args.account,
        days=args.days,
        subject=args.sujet,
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
    subject = None if args.sujet is None else model_text(args.sujet, SUBJECT_CHARS)
    if subject is not None:
        shown["sujet"] = subject
    out: dict[str, Any] = {
        "filtres": shown,
        "periode": counted_over(args.days),
        "total": counted.total,
        "comptes": counted.accounts,
        "note": NOTE if by != "kind" else f"{NOTE} ; {KIND_NOTE}",
    }
    if by is not None:
        out["repartition"] = [
            {GROUP_KEY[by]: NO_GROUP[by] if group is None else group, "retours": n}
            for group, n in counted.groups
        ]
    leads = SubjectLeads()
    if subject is not None:
        out["mention"] = f"{amount(counted.total, 'retour mentionne', 'retours mentionnent')} « {subject} »"
        out["note_sujet"] = SUBJECT_NOTE if counted.total else NO_MENTION
        if counted.total:
            leads = await data.subject_leads(filters)
            out["pistes"] = leads_view(leads)
    refs = merge_refs(
        {"theme": [] if args.theme is None else [args.theme]},
        {"account": [] if account is None else [account_number(account.id)]},
        {"theme": [t.id for t in leads.themes]},
        {"request": [r.id for r in leads.requests]},
    )
    return ToolResult(data=out, refs=refs, count=counted.total, filters=shown_filters(args, account))
