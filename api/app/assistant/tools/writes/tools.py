"""René's proposal tools as the graph binds them (ADR-063, ADR-112, ADR-117): each a thin wrapper over one
operation of `changes/ops/`, written through the one proposal path (`writes/proposal.py`), bound only when
`ASSISTANT_WRITES` is on (D7).

- `WRITE_TOOLS`, the base proposals: bound outside a skill **and in every skill** (plan rule 4: a skill adds
  tools and a method, it never takes the base actions away): a rename, a priority, a need placed or set
  aside, a new request from a need, a feedback taken out of the analysis or brought back (rev 2 layer 5,
  owner 2026-12-11: excluding a spam is not the analysis's own job).
- Both on a turn the router reads as a change, or does not read surely; a question binds neither
  (`graph/binding.py`, ADR-112 amended).
- `SKILL_TOOLS`, the proposals a skill adds (its `tools` list, `skills/*/SKILL.md`), never bound outside one:
  merge, move and delete (requests and themes), a new theme, a need corrected, a bug's status, severity or
  kind (« Organiser les demandes »); a need corrected (« Analyser les retours »); a story edited, set aside
  or deleted (« Rédiger les stories », `writes/story_cards.py`, rev 2 layer 4b).

Descriptions are French, short, and say when to use the tool; their examples are invented.
"""

from app.assistant.tools.tool import Tool
from app.assistant.tools.writes.bug_sheet import DraftBugSheetArgs, draft_bug_sheet
from app.assistant.tools.writes.bugs import ProposeBugChangeArgs, propose_bug_change
from app.assistant.tools.writes.create import ProposeCreateArgs, propose_create
from app.assistant.tools.writes.feedback import ProposeFeedbackChangeArgs, propose_feedback_change
from app.assistant.tools.writes.needs import ProposeNeedChangeArgs, propose_need_change
from app.assistant.tools.writes.organise import (
    ProposeDeleteArgs,
    ProposeMergeArgs,
    ProposeMoveArgs,
    ProposeThemeArgs,
    propose_delete,
    propose_merge,
    propose_move,
    propose_theme,
)
from app.assistant.tools.writes.place import ProposePlaceArgs, propose_place
from app.assistant.tools.writes.priority import ProposePriorityArgs, propose_priority
from app.assistant.tools.writes.rename import ProposeRenameArgs, propose_rename
from app.assistant.tools.writes.story_cards import (
    ProposeStoryEditArgs,
    StoryArgs,
    propose_story_delete,
    propose_story_edit,
    propose_story_set_aside,
)
from app.core.llm import ToolSpec

DECIDES = "Rien ne change sans la décision de la PO, sur sa carte."

WRITE_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "propose_rename",
                "Propose à la PO de renommer une demande (REQ-<n>) ou un thème (TH-<n>) : la carte "
                f"s'affiche avec Appliquer, Modifier, Ignorer. {DECIDES} Quand la PO veut un autre titre : "
                "le sien, ou, si elle te demande d'en proposer un sans l'écrire, le tien, écrit d'après les "
                "données de l'objet. Appelle-le dans ce message : la carte est la confirmation, ne demande "
                "pas avant.",
                ProposeRenameArgs,
            ),
            propose_rename,
            returns="target",  # the request or theme the proposal renames
        ),
        Tool(
            ToolSpec(
                "propose_priority",
                "Propose à la PO de changer la priorité d'une demande REQ-<n> : un autre niveau d'Impact, un "
                "autre Effort en points, un autre plafond MoSCoW, ou une épingle sur le prochain sprint "
                "(sprint), avec la raison (note). Le code calcule ce que le changement déplacerait dans le "
                f"plan. {DECIDES} Quand la PO veut changer une priorité (« passe REQ-<n> en Should »), "
                "jamais pour un bug ; pour « et si … ? », simulate_ranking.",
                ProposePriorityArgs,
            ),
            propose_priority,
            returns=None,  # acted on, by keys other than `ref`: the focus does not move
        ),
        Tool(
            ToolSpec(
                "propose_place",
                "Propose à la PO de ranger le besoin d'un retour FB-<n> : dans une demande existante "
                "(into=REQ-<n>, qu'il soit libre ou déjà dans une autre), ou de le sortir de sa demande "
                "(into=sortir : la PO choisit sur la carte « Plus tard » ou « Sans suite »). "
                f"{DECIDES} Quand la PO dit où va un besoin (« mets le besoin de FB-<n> dans REQ-<m> », "
                "« ça n'a rien à faire là »). Un retour à plusieurs besoins : besoin=son numero.",
                ProposePlaceArgs,
            ),
            propose_place,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_create",
                "Propose à la PO une nouvelle demande à partir du besoin d'un retour FB-<n> : tu donnes "
                "seulement le titre, le code remplit le reste (le besoin, son type, la description). "
                f"{DECIDES} Quand le besoin ne va dans aucune demande existante et que la PO veut une "
                "nouvelle demande.",
                ProposeCreateArgs,
            ),
            propose_create,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_feedback_change",
                "Propose à la PO de sortir un retour FB-<n> de l'analyse (exclude : hors analyse, aucune "
                "analyse ne le relit ; ses besoins déjà rangés restent où ils sont) ou de l'y remettre "
                "(include). Un retour n'est jamais "
                f"modifié ni supprimé. {DECIDES} Quand la PO dit « sors FB-<n> », « remets FB-<n> ».",
                ProposeFeedbackChangeArgs,
            ),
            propose_feedback_change,
            returns=None,
        ),
    )
}

SKILL_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "propose_merge",
                "Propose à la PO de fusionner deux demandes (REQ-<n> dans REQ-<m> : les besoins de la "
                "première rejoignent la seconde) ou deux thèmes (TH-<n> dans TH-<m> : ses demandes le "
                f"rejoignent). {DECIDES} Une demande qui porte une story ou une priorité fixée par la PO ne "
                "disparaît jamais.",
                ProposeMergeArgs,
            ),
            propose_merge,
            returns=None,  # acted on: the focus does not move
        ),
        Tool(
            ToolSpec(
                "propose_move",
                f"Propose à la PO de déplacer une demande REQ-<n> vers un autre thème TH-<m>. {DECIDES}",
                ProposeMoveArgs,
            ),
            propose_move,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_delete",
                "Propose à la PO de retirer une demande REQ-<n> qui n'en est pas une (« Pas une demande ») : "
                "ses besoins ne demandent rien (besoins=sans_suite) ou reviennent à ranger (plus_tard) ; "
                "ou de "
                f"supprimer un thème TH-<n> vide. {DECIDES} Un thème qui a des demandes : propose la fusion.",
                ProposeDeleteArgs,
            ),
            propose_delete,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_theme",
                "Propose à la PO un nouveau thème qui regroupe des demandes REQ-<n> qu'elle a nommées : tu "
                f"donnes le nom (et au plus une phrase), le code remplit le reste. {DECIDES}",
                ProposeThemeArgs,
            ),
            propose_theme,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_need_change",
                "Propose à la PO de corriger ce que René a lu dans un retour FB-<n> : reformuler un besoin "
                "ou "
                "changer son type (edit), le scinder en deux (split), fusionner deux besoins du retour "
                "(merge), ajouter un besoin oublié (add), supprimer un besoin qui n'existe pas (delete). Les "
                f"citations sont recopiées mot pour mot du retour. {DECIDES} Quand la PO dit « pas "
                "exactement », « il y a deux besoins là-dedans », « tu as oublié … ».",
                ProposeNeedChangeArgs,
            ),
            propose_need_change,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_bug_change",
                "Propose à la PO une décision sur un bug REQ-<n> : son statut (status : à trier, à corriger, "
                "ne sera pas corrigé, avec sa raison), sa sévérité à elle à côté de celle du code "
                "(severity), "
                f"ou « ce n'est pas un bug » (reclassify, kind=feature ; ou l'inverse). {DECIDES}",
                ProposeBugChangeArgs,
            ),
            propose_bug_change,
            returns=None,
        ),
        # ── « Rédiger les stories » (rev 2 layer 4b, plan L5.3, L5.4): René's cards on a story ──────────────
        Tool(
            ToolSpec(
                "propose_story_edit",
                "Propose à la PO de modifier une story qui attend sa validation (US-<n>) : donne seulement "
                "ce qui change (titre, en_tant_que, je_veux, afin_que, criteres complets, hors_perimetre, "
                "dependances, questions) ; la persona et les preuves restent celles du code. La carte montre "
                f"l'avant et l'après. {DECIDES} Quand la PO dit « change le titre », « réduis à trois "
                "critères », « ajoute un critère sur … ».",
                ProposeStoryEditArgs,
            ),
            propose_story_edit,
            returns=None,  # acted on: the focus does not move
        ),
        Tool(
            ToolSpec(
                "propose_story_set_aside",
                "Propose à la PO de laisser de côté une story qui attend sa validation (US-<n>) : rien ne "
                "part dans Plane, la story est gardée et reste modifiable. "
                f"{DECIDES} Quand la PO ne retient pas cette story pour l'instant (« garde-la de côté »).",
                StoryArgs,
            ),
            propose_story_set_aside,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_story_delete",
                "Propose à la PO de supprimer un brouillon ou une story laissée de côté (US-<n>) ; "
                f"« Annuler » la remet. Jamais une story envoyée dans Plane. {DECIDES} Quand la PO veut se "
                "débarrasser d'un brouillon (« supprime-le », « c'est un doublon »).",
                StoryArgs,
            ),
            propose_story_delete,
            returns=None,
        ),
        # Rev 2 layer 4b, lane B (LB.2): a bug's sheet, drafted for the PO's card; the send is the PO's click.
        Tool(
            ToolSpec(
                "draft_bug_sheet",
                "Rédige la fiche d'un bug REQ-<n> (ou rend celle qui attend déjà) : titre, impact, "
                "étapes pour reproduire tirées des mots exacts des clients, attendu et constaté ; la "
                "gravité et les comptes sont ceux du code. Elle attend la validation de la PO : rien ne "
                "part dans Plane sans son clic sur la fiche. Quand la PO demande la fiche d'un bug ; "
                "jamais pour une fonctionnalité (draft_story).",
                DraftBugSheetArgs,
            ),
            draft_bug_sheet,
            returns=None,  # its card is the sheet; the focus stays on the bug
        ),
    )
}
