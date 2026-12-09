"""Builds the v1 tool set: thirteen named read tools, thin wrappers over the code the screens use (ADR-045,
ADR-054).

| Tool                  | Wraps                                                                      |
|-----------------------|----------------------------------------------------------------------------|
| `search_feedback`     | the feedback search by meaning (`readers/feedback.py`, pgvector cosine)     |
| `count_feedback`      | Flux's counts (`readers/counts.py`)                                         |
| `get_themes`          | `screens.catalog.build_themes` (`readers/catalog.py`)                        |
| `get_ranking`         | the plan, `prioritization.ranking.plan_view` (`readers/catalog.py`)        |
| `get_object`          | one fetcher per type (`readers/objects.py`): a request with its rank and    |
|                       | RICE factors, a theme, a feedback, a story, a backlog item, a wiki or docs  |
|                       | section, an account, a module                                               |
| `search_backlog`      | the backlog snapshot and `BacklogIndex` (`readers/backlog.py`)              |
| `search_wiki`         | the knowledge index, Cadenza's wiki (`readers/knowledge.py`)                |
| `search_docs`         | the knowledge index, René's docs site (`readers/knowledge.py`)              |
| `get_product_modules` | the canon's modules (`readers/canon.py`)                                    |
| `list_accounts`       | René's accounts with the canon's health, counted as Flux (`readers/canon.py`) |
| `get_bug_triage`      | `screens.triage.build_triage` (`readers/catalog.py`)                         |
| `get_method`          | the rules and numbers the code applies (`readers/method.py`)               |
| `get_activity`        | the activity feed (`readers/activity.py`, ADR-064)                          |
| `draft_story`         | the stories graph, or its waiting draft (`writes/story.py`): a draft        |

`get_object(ref)` takes one reference of René's grammar (`refs.py`, ADR-060): a typed key, a section
(`wiki:<n>`, `doc:<n>`) or a module (`module:gantt`). The other tools take a theme or a request by its key
too, and every row they return carries `ref`, `type` and `label`.
"""

from app.assistant.tools.readers.activity import SPEC as GET_ACTIVITY
from app.assistant.tools.readers.activity import get_activity
from app.assistant.tools.readers.backlog import SearchBacklogArgs, search_backlog
from app.assistant.tools.readers.canon import (
    GetProductModulesArgs,
    ListAccountsArgs,
    get_product_modules,
    list_accounts,
)
from app.assistant.tools.readers.catalog import (
    GetBugTriageArgs,
    GetRankingArgs,
    GetThemesArgs,
    get_bug_triage,
    get_ranking,
    get_themes,
)
from app.assistant.tools.readers.counts import CountFeedbackArgs, count_feedback
from app.assistant.tools.readers.feedback import SearchFeedbackArgs, search_feedback
from app.assistant.tools.readers.knowledge import SearchKnowledgeArgs, search_docs, search_wiki
from app.assistant.tools.readers.method import GetMethodArgs, get_method
from app.assistant.tools.readers.objects import GetObjectArgs, get_object
from app.assistant.tools.sets.toolset import RENE_GISTS, ToolSet
from app.assistant.tools.tool import Tool
from app.assistant.tools.writes.story import DraftStoryArgs, draft_story
from app.core.llm import ToolSpec

V1_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "search_feedback",
                "Ce que disent les clients sur un sujet (« quels retours sur le Gantt ? ») : cherche des "
                "retours par le sens d'une phrase écrite avec les mots du sujet, en français ; filtres "
                "facultatifs thème et segment. Rend les retours les plus proches avec leur citation clé : un "
                "extrait, pas un total.",
                SearchFeedbackArgs,
            ),
            search_feedback,
            customer_text=True,
            returns="feedback",
        ),
        Tool(
            ToolSpec(
                "count_feedback",
                "Combien de retours (« combien d'e-mails sur 30 jours ? », « combien de bugs "
                "enterprise ? ») : le code compte, comme la page Flux, total et comptes distincts ; filtres "
                "facultatifs thème, canal, type, segment, compte (nom ou ACC-<n>), N derniers jours, sujet "
                "(les retours dont le texte contient ce mot, avec les thèmes et demandes où ils sont) ; "
                "group_by répartit par canal, type ou segment. Garde le filtre d'une question précédente "
                "seulement si la question la prolonge (« et pour les PME ? ») ; la PO voit les filtres "
                "utilisés. Tout nombre de retours vient d'ici, jamais d'un comptage à la main.",
                CountFeedbackArgs,
            ),
            count_feedback,
        ),
        Tool(
            ToolSpec(
                "get_themes",
                "Les grands sujets des retours, les plus gros d'abord (« qu'est-ce qui monte ? » : "
                "spikes_only) : taille, comptes, tendance (14 derniers jours contre les 14 d'avant, pic), "
                "demandes liées, retours cités, retours signalés.",
                GetThemesArgs,
            ),
            get_themes,
            customer_text=True,
            returns="theme",
        ),
        Tool(
            ToolSpec(
                "get_ranking",
                "Le classement RICE actuel des demandes (calculé par le code), avec MoSCoW, et les bugs "
                "mis de côté. Facultatif : une lentille stratégique.",
                GetRankingArgs,
            ),
            get_ranking,
            returns="request",
        ),
        Tool(
            ToolSpec(
                "get_object",
                "Lit un objet par sa clé : une demande (REQ-<n> : rang, score RICE et ses facteurs, MoSCoW, "
                "explication, retours cités, thème, backlog, stories ; pour un bug, son triage), un retour "
                "(FB-<n>), un thème (TH-<n>), une story (US-<n>), un élément du backlog Plane "
                "(CAD-<n> : état, demandes et retours derrière lui), une section du wiki (wiki:<n>) ou de la "
                "documentation (doc:<n>) en entier, un compte client (ACC-<n> : offre, sièges, MRR, santé, "
                "retours, thèmes et demandes), un module du produit (module:gantt : statut, fonctionnalités, "
                "limites). L'outil de « pourquoi ce rang ? » et « où en est REQ-<n> ? » ; une clé vient d'un "
                "outil, de la PO ou de l'écran, sinon trouve-la d'abord (get_ranking, get_themes).",
                GetObjectArgs,
            ),
            get_object,
            customer_text=True,
            returns="argument",
        ),
        Tool(
            ToolSpec(
                "search_backlog",
                "Cherche dans le backlog Plane par mots (« a-t-on déjà un élément sur l'export ? ») ou par "
                "référence (CAD-<n>) : état, créé par René ou non, demandes liées, nombre de "
                "retours derrière chaque élément ; rend aussi les stories rédigées par René en attente de "
                "validation par la PO (pas encore dans Plane), avec leur total. Un élément précis (CAD-<n>, "
                "BL-<n>) se lit avec get_object et sa clé CAD-<n>, jamais US- ni REQ-.",
                SearchBacklogArgs,
            ),
            search_backlog,
            customer_text=True,  # an intake ticket is a customer's text
            returns="backlog",
        ),
        Tool(
            ToolSpec(
                "search_wiki",
                "Ce que dit le wiki produit de Cadenza (« le Gantt exporte-t-il en PDF ? », « qu'est-ce "
                "qui est sorti dans la 4.12 ? ») : vision et OKR, modules et leurs limites, PRD, notes de "
                "version, "
                "offres et SLA, FAQ ; les sections les plus proches, avec leur texte, à lire en entier avec "
                "get_object et wiki:<n>. Il décrit, il ne compte rien ; ce n'est pas le backlog (CAD-… : "
                "search_backlog).",
                SearchKnowledgeArgs,
            ),
            search_wiki,
            customer_text=True,  # text the model reads, not code's figures
            returns="wiki",
        ),
        Tool(
            ToolSpec(
                "search_docs",
                "La documentation de René : comment marchent son application et sa console (écrans, "
                "boutons, actions, réglages), et le pourquoi de sa méthode (RICE, MoSCoW, sévérité des bugs, "
                "thèmes, tendances, retours signalés) : les sections les plus proches, à lire en entier avec "
                "get_object et doc:<n>. Pour une règle ou un chiffre exact de la méthode, get_method "
                "d'abord.",
                SearchKnowledgeArgs,
            ),
            search_docs,
            customer_text=True,
            returns="doc",
        ),
        Tool(
            ToolSpec(
                "get_product_modules",
                "Les modules du produit Cadenza tels que le catalogue les décrit : statut (disponible, "
                "partiel, absent) et limites connues (« quels modules sont partiels ? ») ; avec module (clé "
                "gantt ou nom), un seul module et ses fonctionnalités. Les retours ne sont pas rattachés aux "
                "modules : pour les compter, passe par un thème.",
                GetProductModulesArgs,
            ),
            get_product_modules,
        ),
        Tool(
            ToolSpec(
                "list_accounts",
                "Liste les comptes clients (des entreprises, jamais des personnes) : segment, offre, sièges, "
                "MRR, santé, retours au total et sur les N derniers jours (comptés par le code) ; filtres "
                "segment, offre, santé, nom ; tri par retours, recents, sieges ou mrr. Un compte précis "
                "se lit avec get_object et sa clé ACC-<n>.",
                ListAccountsArgs,
            ),
            list_accounts,  # company names and counts: no customer words
            returns="account",
        ),
        Tool(
            ToolSpec(
                "get_bug_triage",
                "Les bugs triés par sévérité (S1 à S3) : comptes bloqués, comptes touchés, rapports, "
                "tendance.",
                GetBugTriageArgs,
            ),
            get_bug_triage,
            returns="request",
        ),
        Tool(
            ToolSpec(
                "get_method",
                "La méthode de René telle que le code l'applique : règle, formule, seuils et paramètres "
                "exacts (lus dans le code), exemple calculé. Sujets : RICE et ses facteurs, MoSCoW et "
                "capacité, lentilles, tri des bugs (S1 à S3), thèmes, pics, demandes, backlog, estimation, "
                "INVEST, retours signalés, validation avant Plane. Sans sujet : la liste. Ses règles et ses "
                "chiffres font foi : pour un seuil, une formule ou un barème, cet outil avant search_docs "
                "(qui en donne la prose) ; deux sujets, deux appels. Comment René analyse et classe, jamais "
                "comment marchent l'application ou la console (écrans, boutons, actions : search_docs).",
                GetMethodArgs,
            ),
            get_method,
        ),
        Tool(GET_ACTIVITY, get_activity),  # what happened, who did it (ADR-064): no object of its own
        Tool(
            ToolSpec(
                "draft_story",
                "Rédige la user story d'une demande (ou rend le brouillon qui attend déjà) : elle attend la "
                "validation de la PO. Seulement si la PO demande une story dans son message, pour une "
                "demande nommée ou sélectionnée par elle, ou trouvée par get_ranking avant toute recherche.",
                DraftStoryArgs,
            ),
            draft_story,
            returns="story",
        ),
    )
}


# Revisions (`stats.toolset_revision`): v1.0, the thirteen tools as the v1/v2 comparison measured them
# (ADR-068, ADR-082).
V1_REVISION = "v1.0"
V1 = ToolSet(
    "v1",
    V1_REVISION,
    V1_TOOLS,
    reader="get_object",
    read_args=lambda ref: {"ref": str(ref)},
    prompt_slots={
        "lecture": "get_object",
        "argument_lecture": "ref",
        "forme_cle": "une clé",
        "recherche_docs": "search_docs",
    },
    gists={
        "search_feedback": "les retours clients sur un sujet (un extrait, pas un total)",
        "count_feedback": (
            "un nombre de retours, compté par le code (une période seulement si la question en nomme une)"
        ),
        "get_themes": "les thèmes des retours et ce qui monte",
        "get_ranking": "le classement RICE et MoSCoW des demandes",
        "get_object": "un objet précis par sa clé (donnée par un outil, la PO ou l'écran)",
        "search_backlog": (
            "le backlog Plane, par mots ou par clé `CAD-<n>` (`by_rene` : les éléments que René y a poussés)"
        ),
        "search_wiki": (
            "le wiki interne de Cadenza : son produit, ses offres, ses OKR, ses modules, ses notes de version"
        ),
        "search_docs": (
            "la documentation de René, la tienne : comment marchent l'application et la console (écrans, "
            "boutons, actions, réglages), et le pourquoi de sa méthode"
        ),
        "get_product_modules": "les modules du produit : statut et limites connues",
        "list_accounts": "les comptes clients",
        "get_bug_triage": "le tri des bugs, par sévérité",
        **RENE_GISTS,
    },
)
