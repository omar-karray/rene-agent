---
title: Prompts
description: Quels fichiers de prompt René envoie au modèle, quelles étapes les utilisent, et comment lire un prompt, ses versions, ses instructions rendues et son usage dans la console.
sidebar:
  order: 130
---

La page Prompts de la console (`/console/prompts`) est un catalogue en lecture seule de chaque fichier de prompt que René envoie à un modèle. Un fichier de prompt est un fichier Markdown de `api/app/prompts/` : un en-tête de version, des notes par version, une partie système (les instructions) et une partie utilisateur (les données). Les prompts sont écrits en français, parce que ce que René écrit pour la PO est en français.

<!-- screen: console-prompts.png -->

Lecture seule : la page n'a aucun bouton qui écrit. Un prompt change dans git, puis `make eval` mesure le changement. La page lit l'API avec `GET /console/prompts` (la liste) et `GET /console/prompts/{name}` (un prompt).

## La liste des prompts

La page s'ouvre sur le titre "Prompts" et le texte "Every prompt file, the graph and nodes that send it, the schema its answer fills, and its use from the call log. Click one for its text, its customer-text slots and its last calls." Une ligne dessous indique "Read-only: a prompt changes in git (`api/app/prompts/`), then `make eval` (rule 6)."

La liste est découpée en groupes, un tableau par groupe. Un groupe est un graphe (un pipeline LangGraph) Les groupes se suivent dans l'ordre ci-dessous : les graphes du pipeline d'abord, puis les deux groupes de prompts qui n'appartiennent à aucun graphe, puis les groupes des deux graphes que la PO conduit pas à pas.

| Groupe | Ce qu'il contient |
|---|---|
| `analyze` | Les prompts de l'analyse : lecture des retours, jugement des besoins, rédaction des demandes, rapprochement avec le backlog, nommage des thèmes. |
| `prioritize` | Les prompts qui évaluent l'impact, proposent le MoSCoW et expliquent les rangs. |
| `story` | Les prompts qui rédigent, critiquent, révisent et estiment une user story. |
| `assistant` | Les prompts du chat de René : `read_intent` (le routeur qui lit le message de la PO quand les règles du code ne suffisent pas), le prompt système, la relance (nudge) et le prompt de réponse. |
| `seedgen` | Les deux prompts du générateur de jeu de données (entreprises, brouillons de retours). |
| `questiongen` | Les deux prompts du générateur de jeux de questions (une question, un titre de jeu). |
| `shared` | "Sent by the LLM client itself, in any node: the one retry of a structured call." (l'unique nouvel essai d'un appel structuré, envoyé par le client LLM lui-même, dans n'importe quel nœud) |
| `eval` | "Not used by the product: the free-agent baseline that make eval-baseline measures." (le point de comparaison « agent libre » que mesure `make eval-baseline`, absent du produit) |
| `guided_analysis` | `explain_routes` : la phrase de René par besoin sur une carte de routes de l'analyse guidée, qui dit pourquoi le code a choisi cette route. Le code vérifie que chaque besoin est couvert une fois et qu'aucun chiffre n'est inventé, et ne laisse jamais la phrase changer une route. |
| `bug_sheet` | `draft_bug_sheet` : la fiche d'un bug rédigée à partir de ses besoins (titre, impact, étapes avec chacune les mots exacts d'un signalement, attendu, constaté, module). Le code vérifie les citations mot pour mot et écrit la gravité, les comptes et les preuves. |

Chaque tableau a six colonnes.

| Colonne | Signification |
|---|---|
| "prompt" | Le nom du fichier sans `.md`, avec une note d'une ligne sur ce que le modèle répond. Un clic ouvre le prompt. |
| "version" | `v` suivi du numéro de version de l'en-tête du fichier. "unversioned" (en ambre) signale un fichier sans en-tête : le prompt de nouvel essai, envoyé tel quel. |
| "nodes" | Les nœuds du graphe qui envoient le prompt. "any node" pour le nouvel essai partagé, "—" pour la baseline d'évaluation. "as a message" s'ajoute quand le prompt est envoyé comme message supplémentaire dans un autre appel. |
| "output schema" | Le nom de la classe Pydantic contre laquelle la réponse est validée, ou "—" quand le prompt n'a pas de schéma. |
| "calls" | Le nombre d'appels au modèle journalisés qui ont utilisé le prompt, toutes versions du fichier confondues. "—" signifie que le prompt tourne hors des graphes, donc hors du journal d'appels. |
| "last used" | Le run et l'heure du dernier appel, sous la forme `RUN-<n> · date`, avec un lien vers l'onglet Runs sur ce run et ce nœud. "never" quand aucun appel n'est journalisé. |

Pendant le chargement, un gabarit gris est affiché. Si l'API échoue, la page affiche "Could not load: " suivi du message d'erreur.

Une note sous les tableaux dit comment les appels sont comptés : "Calls count every version of a file since the call log exists: matched by the run's graph and node, or, for a prompt sent as an extra message, by that message's opening. The eval baseline runs outside it."

Les autres pages de la console renvoient ici : un appel dans l'onglet Runs et un nœud dans l'onglet Graphs affichent une pastille avec le nom du prompt (titre "Open the prompt `<name>`"), qui ouvre `/console/prompts?name=<name>`.

## Les versions d'un prompt

Les versions d'un prompt vivent dans le fichier lui-même. La première ligne est un en-tête tel que `<!-- version: 6 -->`. Les commentaires qui suivent portent les notes de chaque version : ce qui a changé et l'écart d'évaluation mesuré par `make eval`. Les notes ne sont jamais envoyées au modèle.

Un clic sur une ligne ouvre un panneau latéral, et l'adresse devient `/console/prompts?name=<name>` : le panneau peut donc être partagé par lien. L'en-tête du panneau montre le nom du fichier, une pastille de version (`v6`, ou "unversioned") et le texte "`api/app/prompts/<name>.md` · read-only: it changes in git, then `make eval`."

La section "History" du panneau liste chaque note du fichier, une par ligne : l'étiquette de version en police mono, puis la note. Le texte à côté du titre indique "v6, from the file's notes". Quand le fichier n'a ni en-tête ni notes, la section affiche "No version header and no notes: this file is sent as is."

## Le panneau de détail d'un prompt

Le panneau s'ouvre sur un résumé de quatre lignes, puis les sections. Chaque prompt les affiche toutes.

| Partie | Contenu |
|---|---|
| used by | Le graphe (lien vers sa page dans Runs) et les nœuds qui envoient le prompt. "any node with a structured call" pour le nouvel essai ; "the eval baseline, outside the product" pour la baseline. |
| sent as | "instructions (system part), then the user message", ou "an extra human message inside another prompt's call". |
| answer | Le nom du schéma de sortie et la note sur ce que le modèle répond. |
| calls | Le nombre d'appels et la règle de rapprochement : "matched by the run's graph and node, every version", ou "matched by the opening of the message it is sent as, every version". "outside the call log" quand rien n'est journalisé. |
| "Instructions · system part" | Le texte système tel qu'écrit, chaque slot `{name}` marqué. "None: the whole file is one message, sent as is." quand le fichier n'a pas de partie instructions. Quand le prompt est envoyé comme message, la partie est estompée avec "not sent: only the user part goes out". |
| "User template" | La partie utilisateur telle qu'écrite. À côté : "amber: customer text, untrusted data (rule 11)". |
| "Slots" | Un tableau aux colonnes "slot", "part", "carries" et "delimited by". "No slot: the text is sent as written." quand il est vide. |
| "History" | Les notes de version, comme décrit ci-dessus. |
| "Output schema" | Un pli nommé `<schéma> · JSON schema` qui ouvre le schéma JSON. Sans schéma, la note sur la réponse est affichée à la place. |
| "Last calls" | Jusqu'à dix appels journalisés, du plus récent au plus ancien, chacun une ligne avec le run, le graphe, le nœud, `call <n>` et l'heure ; un clic ouvre le run et le nœud dans Runs. "None in the call log." ou "Not logged: it runs outside the graphs." quand c'est vide. |

### Slots et texte client

Un slot est un espace réservé `{name}` que le code remplit quand il construit le prompt. Dans la partie système, un slot porte du contexte de confiance rempli par le code (la colonne "carries" indique "trusted context, filled by code"). Dans la partie utilisateur, un slot porte des données, jamais des instructions. Le texte client, et le texte écrit à partir du texte client, n'est pas fiable : il est affiché en ambre, avec un marqueur "untrusted", et la colonne "delimited by" nomme la balise qui l'entoure (par exemple `<retour_client>`), ou "its own message" quand le slot est un message entier. Quand le fichier n'écrit pas la balise lui-même, le gabarit affiche "each in `<tag>`, written by code". Survoler un slot affiche la même explication.

La page répond 404 avec le message "unknown prompt" pour un nom absent de la liste.

## Les instructions rendues

Le texte que reçoit un modèle n'est pas le fichier : le code remplit les slots, ajoute les modules, le texte de persona et les notes de page. Le prompt système rendu de chaque appel journalisé est stocké une seule fois par texte distinct, sous son empreinte SHA-256.

Dans l'onglet Runs, ouvrir un appel affiche un bouton "Show instructions (system prompt) · `<10 premiers caractères du sha>`" (il devient "Hide" une fois ouvert). Le premier clic récupère le texte avec `GET /console/system-prompts/{sha}` et l'affiche dans un bloc intitulé "instructions · `<n>` chars". Une empreinte inconnue répond 404 "unknown prompt". Le même appel montre aussi les messages envoyés ("sent · human") et la réponse ("answer · written by the model"). Un appel qui a demandé une seconde tentative porte un badge "retry" ; son second message vient du prompt de nouvel essai partagé.

La page Prompts montre le gabarit ; le journal d'appels de Runs montre ce qui a réellement été envoyé. Le journal rattache un appel à un prompt par graphe et nœud plutôt que par ce texte : modifier un prompt ne détache donc pas les appels antérieurs.

## L'usage d'un prompt

L'usage de chaque prompt est déclaré une seule fois, dans le code, et lu par cette page et par le journal d'appels. Un appel est rattaché à son prompt par l'une de deux règles :

- Instructions (partie système, puis gabarit utilisateur) : par le graphe et le nœud du run. Chaque appel au modèle est étiqueté de son nœud, et un nœud envoie les instructions d'un seul prompt.
- Message (la relance et le prompt de nouvel essai) : par un message humain qui commence par l'ouverture fixe du prompt, c'est-à-dire le texte du fichier avant son premier slot.

Les comptes sont calculés par la base de données, pas par le modèle. La baseline d'évaluation tourne hors des graphes : son compte est "—".

Pages de console liées : [Runs](/fr/console/runs/) pour le journal d'appels, [Utilities](/fr/console/utilities/) pour les évaluations d'étapes.

Source: `web/app/console/prompts/page.tsx`, `web/app/console/prompts/prompts-page.tsx`, `web/app/console/prompts/prompt-detail.tsx`, `web/app/console/_components/prompt-link.tsx`, `web/app/console/runs/calls-panel.tsx`, `api/app/console/prompts.py`, `api/app/console/prompt_usage.py`, `api/app/prompts/*.md` (dont `read_intent.md`, `explain_routes.md`, `draft_bug_sheet.md`)
