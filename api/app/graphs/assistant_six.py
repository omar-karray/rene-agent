"""René's six general read tools (René v2 P5, plan §5.2, ADR-068), the set `ASSISTANT_TOOLS=v2` binds
(`assistant_toolsets`) instead of the classic thirteen:

- `get_items(refs, detail, expand)`: objects by their keys (`assistant_items`);
- `list_items(type, filters, sort, lens, limit, cursor)`, `count_items(type, filters, group_by)`: every type
  listed or counted by code (`assistant_lists`);
- `search(query, scope, …)`: one search over feedback, requests, themes, backlog, wiki and docs
  (`assistant_search`);
- `get_method(topic)`: the classic tool, unchanged but for its description;
- `get_activity`: P4's (`ACTIVITY`, ADR-064), shared with the classic set.

`draft_story` stays, and `propose_rename` is bound by the flag `ASSISTANT_WRITES` as in the classic set.

**One vocabulary per set.** The six reuse the classic readers, whose notes and refusals name classic tools
(« trouve sa clé avec get_themes »): a model of the six would call a tool it does not have. `in_six_words`
rewrites those names in a refusal and in a result's notes (`note…` keys: code's own words, never a customer's)
through one table, `SIX_NAMES`; the classic readers are left as they are.

**Descriptions** say, in French, which questions each tool answers; their examples are invented (checked
absent from `evals/` and `seed/`). Arguments are `CompactArgs`: their JSON schema drops what the model does
not read (`assistant_base.compact_schema`).
"""

import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from typing import Any

from app.core.llm import ToolSpec
from app.graphs.assistant_activity import SPEC as GET_ACTIVITY
from app.graphs.assistant_activity import get_activity
from app.graphs.assistant_base import CompactArgs, ToolEnv, ToolError, ToolResult
from app.graphs.assistant_items import GetItemsArgs, get_items
from app.graphs.assistant_lists import CountItemsArgs, ListItemsArgs, count_items, list_items
from app.graphs.assistant_method import GetMethodArgs, get_method
from app.graphs.assistant_search import SearchArgs, search
from app.graphs.assistant_tools import DraftStoryArgs, Tool, draft_story

# P4's `get_activity` (ADR-064), the same tool as in the classic set.
ACTIVITY = Tool(GET_ACTIVITY, get_activity)

# The classic tools a reused reader may name, and what the six say instead.
SIX_NAMES: dict[str, str] = {
    "get_object": "get_items",
    "get_ranking": "list_items(type=request, sort=rank)",
    "get_bug_triage": "list_items(type=request, kind=bug)",
    "get_themes": "list_items(type=theme)",
    "list_accounts": "list_items(type=account)",
    "get_product_modules": "list_items(type=module)",
    "count_feedback": "count_items(type=feedback)",
    "search_feedback": "search(scope=feedback)",
    "search_backlog": "search(scope=backlog)",
    "search_wiki": "search(scope=wiki)",
    "search_docs": "search(scope=docs)",
}
_CLASSIC_NAME = re.compile(r"\b(" + "|".join(SIX_NAMES) + r")\b")


def six_words(text: str) -> str:
    """A text of code's with every classic tool name replaced by the six's call."""
    return _CLASSIC_NAME.sub(lambda m: SIX_NAMES[m.group(1)], text)


def six_notes(value: Any) -> Any:
    """A result's data with its notes (every `note…` key, at any depth) in the six's words; the rest as is."""
    if isinstance(value, Mapping):
        return {k: _note(v) if k.startswith("note") else six_notes(v) for k, v in value.items()}
    if isinstance(value, list):
        return [six_notes(v) for v in value]
    return value


def _note(value: Any) -> Any:
    if isinstance(value, str):
        return six_words(value)
    if isinstance(value, list):
        return [six_words(v) if isinstance(v, str) else v for v in value]
    return value


Run = Callable[[Any, ToolEnv], Awaitable[ToolResult]]


def in_six_words(run: Run) -> Run:
    """A runner whose refusals and notes name the six, not the classic tools it reuses."""

    async def six_run(args: Any, env: ToolEnv) -> ToolResult:
        try:
            result = await run(args, env)
        except ToolError as e:
            raise ToolError(six_words(str(e))) from e
        return replace(result, data=six_notes(result.data))

    return six_run


class MethodArgs(CompactArgs, GetMethodArgs):
    pass


class StoryArgs(CompactArgs, DraftStoryArgs):
    pass


SIX: dict[str, Tool] = {
    t.name: replace(t, run=in_six_words(t.run))
    for t in (
        Tool(
            ToolSpec(
                "get_items",
                "Lit des objets par leurs clés, 1 à 8, types mêlés : demande REQ-<n>, retour FB-<n>, thème "
                "TH-<n>, story US-<n>, backlog Plane CAD-<n>, compte ACC-<n>, section wiki:<n> ou doc:<n>, "
                "module:gantt. Pour « d'où vient le score de REQ-<n> ? », « que demande FB-<n> au juste ? », "
                "« où en est US-<n> ? ». Chaque objet vient entier : un retour avec ses besoins (pour "
                "chacun, le verdict de la doc et sa demande), une demande avec ses totaux et ses comptes, un "
                "thème avec ses demandes. Passé une certaine taille, les suivants sont résumés "
                "(resume_seulement) : relis une clé seule pour l'avoir entière. expand : les objets liés, "
                "résumés. Une clé vient d'un outil, de la PO ou de l'écran ; missing : les clés sans objet. "
                "taille dit un total et ce qui en est montré : n'écris que les clés montrées.",
                GetItemsArgs,
            ),
            get_items,
            customer_text=True,
            returns="items",
        ),
        Tool(
            ToolSpec(
                "list_items",
                "Liste les objets d'un type, filtrés et triés par le code, avec leur vrai total : request "
                "(sort=rank : le classement RICE et MoSCoW, lens possible ; kind=bug sans status : le "
                "tri des bugs, par sévérité), theme (sort=trend : ce qui monte), feedback (les plus "
                "récents), need (les besoins d'une demande : request=REQ-<n>), story (status=draft : en "
                "attente de validation par la PO, pas encore dans Plane), backlog (by_rene=true : les "
                "éléments que René a poussés dans Plane), account, module. Pour « quoi faire en premier ce "
                "trimestre ? », « quels comptes sont en rouge ? », « les derniers tickets des PME ? ». "
                "next_cursor lit la suite.",
                ListItemsArgs,
            ),
            list_items,
            customer_text=True,
            returns="items",
        ),
        Tool(
            ToolSpec(
                "count_items",
                "Compte les objets d'un type avec les filtres de list_items ; group_by répartit le total. "
                "Pour les retours, le compte de la page Flux et les comptes clients distincts ; sujet : "
                "ceux dont le texte contient ce mot, avec les thèmes et demandes où ils sont. days "
                "seulement si la question nomme une période, sinon rien (tout l'historique ; periode dit "
                "sur quoi porte le total). Le tri des bugs : type=request, kind=bug, sans status. Garde le "
                "filtre d'une question précédente seulement si la question la prolonge ; la PO voit les "
                "filtres utilisés. Pour "
                "« combien de tickets ces 10 derniers jours ? », « combien de demandes sont déjà au "
                "backlog ? ». Tout nombre de la réponse vient d'ici ou d'un total, jamais d'un comptage à "
                "la main.",
                CountItemsArgs,
            ),
            count_items,
        ),
        Tool(
            ToolSpec(
                "search",
                "Cherche un sujet dans un corpus (scope) : feedback (ce que disent les clients, par le "
                "sens : un extrait, pas un total), request et theme (par les mots du titre), backlog (Plane, "
                "par mots ou CAD-<n> ; by_rene=true : ce que René y a poussé), wiki (le wiki interne de "
                "Cadenza, l'entreprise : son produit, ses modules et leurs limites, offres, OKR, notes de "
                "version, FAQ ; il décrit, il ne compte rien), docs (la documentation de René, donc la "
                "tienne : comment marchent son application et sa console, écrans, boutons, actions, "
                "réglages ; ses pages de méthode, le pourquoi en prose). Pour « des "
                "clients parlent-ils de raccourcis clavier ? », « le wiki dit-il quelque chose de la "
                "signature électronique ? ». Une section se lit en entier avec get_items.",
                SearchArgs,
            ),
            search,
            customer_text=True,
            returns="items",
        ),
        Tool(
            ToolSpec(
                "get_method",
                "La méthode de René telle que le code l'applique : règle, formule, seuils et paramètres "
                "exacts, exemple calculé. Sujets : RICE, MoSCoW et capacité, lentilles, tri des bugs (S1 à "
                "S3), thèmes, pics, demandes, backlog, estimation, INVEST, retours signalés, validation "
                "avant Plane ; sans sujet, la liste. Pour un seuil ou une formule, cet outil avant "
                "search(scope=docs) ; deux sujets, deux appels. Comment René analyse et classe, jamais "
                "comment marchent l'application ou la console (écrans, boutons, actions : "
                "search(scope=docs)).",
                MethodArgs,
            ),
            get_method,
        ),
        ACTIVITY,
        Tool(
            ToolSpec(
                "draft_story",
                "Rédige la user story d'une demande (ou rend le brouillon qui attend déjà) : elle attend la "
                "validation de la PO. Seulement si la PO demande une story dans son message, pour une "
                "demande nommée ou sélectionnée par elle, ou trouvée par list_items(type=request, "
                "sort=rank) avant toute recherche.",
                StoryArgs,
            ),
            draft_story,
            returns="story",
        ),
    )
}
