"""Builds the v2 tool set, René's only one (ADR-068, ADR-110): six general read tools over v1's readers.

- `get_items(refs, expand)`: objects by their keys (`readers/items.py`); one key reads the object v1's
  `get_object` reads, built by the same fetcher (ADR-084);
- `list_items(type, filters, sort, lens, limit, cursor)`, `count_items(type, filters, group_by)`: every type
  listed or counted by code (`readers/lists.py`);
- `search(query, scope, …)`: one search over feedback, requests, themes, backlog, wiki and docs
  (`readers/search.py`);
- `get_method(topic)` and `get_activity`: the v1 readers, with their own descriptions here;
- `simulate_ranking(changes, lens, horizon_sprints)`: a what-if over the plan, by code, never saved (TV.1,
  `readers/simulate.py`);
- `draft_story`, and `propose_rename` and `propose_priority` when `ASSISTANT_WRITES` is on, as in v1.

**One vocabulary per set.** The v2 tools reuse v1's readers, whose notes and refusals name v1 tools
(« trouve sa clé avec get_themes »): a model bound to v2 would call a tool it does not have. `in_v2_words`
rewrites those names in a refusal and in a result's notes (`note…` keys: code's own words, never a
customer's) through one table, `V2_NAMES`; the v1 readers stay as they are.

**Descriptions** say, in French, which questions each tool answers; their examples are invented (checked
absent from `evals/` and `seed/`). Arguments are `CompactArgs`.
"""

import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from typing import Any

from app.assistant.tools.args import CompactArgs
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.activity import SPEC as GET_ACTIVITY
from app.assistant.tools.readers.activity import get_activity
from app.assistant.tools.readers.items import GetItemsArgs, get_items
from app.assistant.tools.readers.lists import CountItemsArgs, ListItemsArgs, count_items, list_items
from app.assistant.tools.readers.method import GetMethodArgs, get_method
from app.assistant.tools.readers.search import SearchArgs, search
from app.assistant.tools.readers.simulate import SimulateRankingArgs, simulate_ranking
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.toolset import RENE_GISTS, ToolSet
from app.assistant.tools.tool import Tool
from app.assistant.tools.writes.story import DraftStoryArgs, NotAsked, draft_story
from app.core.llm import ToolSpec

# `get_activity` (ADR-064), the same tool as in v1.
ACTIVITY = Tool(GET_ACTIVITY, get_activity)

# The v1 tools a reused reader may name, and the v2 call that replaces each.
V2_NAMES: dict[str, str] = {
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
_V1_NAME = re.compile(r"\b(" + "|".join(V2_NAMES) + r")\b")


def v2_words(text: str) -> str:
    """A text of code's with every v1 tool name replaced by its v2 call."""
    return _V1_NAME.sub(lambda m: V2_NAMES[m.group(1)], text)


def v2_notes(value: Any) -> Any:
    """A result's data with its notes (every `note…` key, at any depth) in v2's words; the rest as is."""
    if isinstance(value, Mapping):
        return {k: _note(v) if k.startswith("note") else v2_notes(v) for k, v in value.items()}
    if isinstance(value, list):
        return [v2_notes(v) for v in value]
    return value


def _note(value: Any) -> Any:
    """One note in v2's words: a text, or each text of a list of them."""
    if isinstance(value, str):
        return v2_words(value)
    if isinstance(value, list):
        return [v2_words(v) if isinstance(v, str) else v for v in value]
    return value


# A tool's runner; its arguments are typed `Any` for the reason `Tool.run` gives.
Run = Callable[[Any, ToolEnv], Awaitable[ToolResult]]


def in_v2_words(run: Run) -> Run:
    """A runner whose refusals and notes name the v2 calls, not the v1 tools whose readers it reuses."""

    async def v2_run(args: Any, env: ToolEnv) -> ToolResult:
        try:
            result = await run(args, env)
        except NotAsked as e:  # keeps the request id: the tools node records it as René's offer
            raise NotAsked(v2_words(str(e)), e.request_id) from e
        except ToolError as e:
            raise ToolError(v2_words(str(e))) from e
        return replace(result, data=v2_notes(result.data))

    return v2_run


# v1's arguments with v2's compact schema. No docstring: it would become the schema's description.
class MethodArgs(CompactArgs, GetMethodArgs):
    pass


class StoryArgs(CompactArgs, DraftStoryArgs):
    pass


def titles_only(args: SearchArgs) -> bool:
    """A search over requests or themes shows René's own titles, no customer words (plan L2.5): what it finds
    may be written to this turn."""
    return args.scope in ("request", "theme")


V2_TOOLS: dict[str, Tool] = {
    t.name: replace(t, run=in_v2_words(t.run))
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
                "sur quoi porte le total). Les bugs à trier : type=request, kind=bug, status=new (un bug "
                "matched est déjà rapproché du backlog, donc trié) ; tous les bugs : sans status. Garde le "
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
                "réglages ; ses pages de méthode, le pourquoi en prose ; « ta doc », « comment tu as "
                "documenté »). Pour « des "
                "clients parlent-ils de raccourcis clavier ? », « le wiki dit-il quelque chose de la "
                "signature électronique ? ». Une section se lit en entier avec get_items.",
                SearchArgs,
            ),
            search,
            customer_text=True,
            words_free=titles_only,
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
                "simulate_ranking",
                "Simule un changement du plan sans rien enregistrer : changes (REQ-<n> avec un autre "
                "impact_level, effort_points ou moscow), une lentille ou un autre horizon en sprints. "
                "Le code "
                "rend la ligne de coupe avant et après et les seules demandes qui changent de place. Pour "
                "« et si REQ-<n> passait en Must ? », « si son effort tombait à <x> points, entrerait-elle "
                "dans le prochain sprint ? », « que changerait un horizon de 2 sprints ? ». Le seul outil "
                "d'une supposition : ni get_method, ni un calcul.",
                SimulateRankingArgs,
            ),
            simulate_ranking,
        ),
        Tool(
            ToolSpec(
                "draft_story",
                "Rédige la user story d'une demande (ou rend le brouillon qui attend déjà) : elle attend la "
                "validation de la PO, rien ne part dans Plane. Quand la PO demande une story, pour une "
                "demande nommée ou sélectionnée par elle, ou trouvée avant toute lecture de retours clients. "
                "Une story s'écrit avec cet outil, jamais en texte dans ta réponse.",
                StoryArgs,
            ),
            draft_story,
            returns="story",
        ),
    )
}


# Revisions (`stats.toolset_revision`): v2.0, the six tools of ADR-068; v2.1, the adjustments of ADR-082;
# v2.2, one object read by its key is v1's object and `detail` is gone (ADR-084); v2.3, the plan (TV.1:
# position, RICE rank, cut line, « Pas cet horizon »), `simulate_ranking`, a theme's every problem, a removed
# request's fate, `propose_priority` with writes, and the skills (ADR-091); v2.4, ADR-099's fixes: the cut
# line's neighbours, a feedback's path to its theme, the search's relevance note, `simulate_ranking`'s and
# `search`'s words for a supposition and for « ta doc »; v2.5, a what-if's first round offers
# `simulate_ranking` alone, and « les bugs à trier » are the new ones (`count_items`, owner 2026-12-08); v2.6,
# a tool on one request reads `ref` as `request`, and a refused call is told in French (ADR-100); v2.7, rev 2
# layer 3 (ADR-112): the base proposals `propose_place` and `propose_create`, the skills' new proposals, no
# wording gate, a need's number beside its feedback, and a search over requests or themes writable; v2.8,
# rev 2 layer 5: `propose_feedback_change` (exclude, include) joins the base proposals; v2.9, rev 2 layer 4b:
# `draft_story`'s `autre` (another story beside the waiting one) and the story skill's three cards; v2.10,
# René logic 1 (ADR-125): `propose_rename` says René writes the title when the PO gives none, in this message,
# and a refusal « already so » states the fact by key.
V2_REVISION = "v2.10"
V2 = ToolSet(
    "v2",
    V2_REVISION,
    V2_TOOLS,
    reader="get_items",
    read_args=lambda ref: {"refs": [str(ref)]},
    prompt_slots={
        "lecture": "get_items",
        "argument_lecture": "refs",
        "forme_cle": "une liste de clés",
        "recherche_docs": "search(scope=docs)",
    },
    gists={
        "get_items": "des objets précis par leurs clés (données par un outil, la PO ou l'écran)",
        "list_items": (
            "une liste d'un type, filtrée et triée par le code (`type=request, sort=rank` : le classement ; "
            "`type=request, kind=bug` : le tri des bugs ; `type=theme, sort=trend` : ce qui monte ; "
            "`type=backlog, by_rene=true` : ce que René a poussé dans Plane ; `type=module` : les modules)"
        ),
        "count_items": "un nombre, compté par le code (une période seulement si la question en nomme une)",
        "simulate_ranking": (
            "« et si … ? » sur le plan : ce qu'un changement déplacerait, calculé, jamais enregistré"
        ),
        "search": (
            "un sujet dans un corpus : `scope=feedback` les retours clients, `scope=wiki` le wiki interne "
            "de Cadenza (son produit, ses offres, ses OKR, ses modules), `scope=docs` la documentation de "
            "René, la tienne (l'application et la console : écrans, boutons, actions, réglages ; la "
            "méthode), `scope=backlog` le backlog Plane"
        ),
        **RENE_GISTS,
    },
)
