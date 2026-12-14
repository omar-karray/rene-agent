---
title: Exécutions et graphes
description: Comment lire l'historique des exécutions, les nœuds et les appels au modèle d'une exécution, la vue en direct d'une exécution en cours et le schéma de chaque graphe.
sidebar:
  order: 90
---

La page Runs (`/console/runs`) liste toutes les exécutions de tous les graphes, de toutes les origines, et dessine chaque graphe tel que le framework d'agent le décrit. Une **exécution** (« run ») est une exécution enregistrée d'un graphe (une ingestion, une analyse, une priorisation, un tour de chat). Un **graphe** est la suite fixe de **nœuds** (étapes) que traverse une exécution. Un **appel au modèle** est une requête faite au modèle par un nœud. La page est en lecture seule : les actions qui lancent des exécutions se trouvent sur les pages d'étape sous Pipeline.

<img src="/screens/console/light/runs.png" alt="La page Runs de la console : l'historique des exécutions, avec la trace des nœuds d'une exécution dépliée." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/runs.png" alt="La page Runs de la console : l'historique des exécutions, avec la trace des nœuds d'une exécution dépliée." class="light:sl-hidden" loading="lazy" />

La page a un titre et une phrase d'introduction ("Every run of every graph, from every source: the one going on followed live, then what each did node by node, and the graphs as LangGraph describes them. The actions are on the Pipeline pages."), un bloc "Live run", puis deux onglets : "Runs" et "Graphs". L'onglet ouvert est dans l'adresse (`?tab=graphs`), donc une vue peut être partagée par lien. La page rafraîchit la liste des exécutions toutes les 10 secondes ; l'heure du dernier rafraîchissement s'affiche à droite des onglets.

Deux anciennes adresses redirigent : `/console/graphs` ouvre l'onglet "Graphs", et `/console/runs?tab=data` ouvre l'onglet Data de la page Analysis.

## Historique des exécutions dans l'onglet Runs

L'onglet "Runs" liste les 30 exécutions les plus récentes, la plus récente d'abord, venant des pages d'étape, des écrans du produit, des cibles `make` et de LangGraph Studio. Il lit `GET /console/runs?limit=30`. Une exécution ouverte par un lien peut être plus ancienne : la liste remonte alors aussi loin que l'API le permet (200).

| Colonne | Contenu |
|---|---|
| (chevron) | Cliquer la ligne pour ouvrir ou fermer l'exécution. |
| "#" | La clé de l'exécution, `RUN-<n>`. |
| "run" | Un point d'état (done, failed, running) et le nom du graphe : `ingest`, `analyze`, `prioritize`, `stories`, `draft_stories`, `bug_sheet`, `guided_analysis`, `assistant`, `changes`, `seed`, `reset`, `knowledge`, etc. |
| "model" | Le fournisseur et le modèle de l'exécution sous forme de puce violette, ou "no model". |
| "started" | L'heure de début, dans la langue du navigateur. |
| "duration" | Des secondes, ou des minutes et secondes. "running?" quand l'exécution n'a pas d'heure de fin. |
| "what it did" | Une ligne tirée des comptes enregistrés, par exemple "N created, N already there" pour seed, "N new, N already stored, N failed" pour ingest, "from grouping, N themes, N requests, N Plane items cleared" pour reset. Une exécution en échec affiche "failed: " et l'erreur en rouge. |

États : une exécution est "running" tant qu'elle n'a pas d'heure de fin, "failed" quand ses statistiques contiennent une erreur (ou qu'un seed a manqué une cible), "done" sinon.

| Message | Quand |
|---|---|
| "No run yet." | La liste est vide. |
| "RUN-<n> is not among the last N runs the console lists." | Une exécution liée est plus ancienne que la liste. |
| Un bloc d'erreur | L'API n'a pas répondu. |

Écrit : rien. La page ne fait que lire.

## Les nœuds d'une exécution

Cliquer une ligne ouvre le **tableau des étapes** de l'exécution, une ligne par nœud. Le lien a la forme `/console/runs?run=<id>&node=<node>` : il ouvre l'exécution, défile jusqu'à elle, surligne la ligne et ouvre les appels de ce nœud.

| Colonne | Contenu |
|---|---|
| "node" | Le nom du nœud, en forme verbe plus objet (`read_feedback`, `assess_impact`, `save_themes`). |
| "runs" | Combien de fois le nœud s'est exécuté (un nœud dans une boucle s'exécute une fois par lot). |
| "time" | Le temps total du nœud, avec une barre montrant sa part de l'exécution. |
| "model calls" | Le nombre d'appels au modèle faits par le nœud. Un nombre supérieur à zéro est un bouton violet (info-bulle "Show these calls as sent and as answered") qui ouvre le journal des appels du nœud. |
| "errors" | Les erreurs enregistrées pour le nœud, en rouge au-dessus de zéro. |

Sous le tableau, un volet "raw stats" montre les statistiques enregistrées de l'exécution en JSON. Une exécution sans temps par nœud n'affiche que ses totaux.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'une exécution à ses appels au modèle
  accDescr: Une exécution est une ligne de l'historique. Elle s'ouvre sur un tableau de nœuds. Un nœud qui appelle le modèle liste ses appels. Chaque appel montre les instructions, les messages envoyés et la réponse.
  run[Exécution<br/>ligne de l'historique]
  node[Nœud<br/>ligne du tableau des étapes]
  call[Appel au modèle<br/>numéro, durée, tokens]
  text[Instructions, messages envoyés,<br/>réponse]
  run --> node --> call --> text
  class run src
  class node,call step
  class text src
```

<figcaption>Le nombre d'appels dans la ligne d'un nœud ouvre les appels de ce nœud.</figcaption>
</figure>

## Le journal des appels d'une étape du modèle

Le journal des appels liste chaque appel au modèle fait par un nœud, dans l'ordre des appels, tel que le fournisseur l'a reçu et tel qu'il a répondu. Le journal contient le texte client tel qu'envoyé : il reste donc dans la console.

<!-- screen: console-run-calls.png -->

L'en-tête du panneau affiche "Model calls of <node>" et une plage comme "1–20 of N, as the provider received them". Il pagine par 20 avec les boutons "Previous" et "Next". Quand le nœud n'a aucun appel conservé, la plage affiche "none kept" avec une note.

Chaque appel est une ligne :

| Partie de la ligne | Ce qu'elle montre |
|---|---|
| `#<seq>` | Le numéro de l'appel dans l'exécution, le même que dans le journal en direct. |
| Durée | Des secondes, avec deux décimales. |
| Tokens | "entrée → sortie tokens", quand le fournisseur les a rapportés. |
| Pastille "error" | L'appel a échoué (réseau, délai dépassé, erreur HTTP). |
| Pastille "retry" | L'appel est la nouvelle tentative d'une réponse qui n'a pas passé la validation ; l'erreur est renvoyée au modèle. |
| Puce du modèle | Le modèle qui a répondu. |
| Liens de prompt | Un lien par fichier de prompt utilisé par l'appel, qui ouvre la page de ce prompt ; voir [Prompts](/fr/console/prompts/). |

Cliquer la ligne l'ouvre :

| Bloc | Contenu |
|---|---|
| Bouton "Show instructions (system prompt)" suivi de dix caractères de son empreinte | Charge à la demande les instructions rendues ("instructions · N chars") ; le bouton affiche "Hide instructions (system prompt)" quand elles sont ouvertes. Les instructions sont stockées une fois par version. |
| "sent · <role>" | Chaque message envoyé, étiqueté de son rôle. |
| "answer · written by the model" | La réponse structurée, indentée quand c'est du JSON, en violet. |
| "error" | Le texte d'erreur d'un appel en échec, en rouge, à la place de la réponse. |

Points d'accès : `GET /console/runs/{id}/calls?node=&offset=&limit=` (pages d'au plus 100), `GET /console/runs/{id}/calls?seq=<n>` (un appel par son numéro), `GET /console/system-prompts/{sha}` (le texte des instructions).

## Vivacité d'une exécution

Le bloc "Live run" en haut de la page suit l'exécution en cours, où qu'elle ait été lancée. Son en-tête dit "The pipeline's run going on, wherever it was started, followed node by node." et renvoie vers la page de son étape. Quand rien ne tourne, il dit "No run going on. Start one from its stage page under Pipeline; one started on a product screen shows here too."

La vue en direct d'une exécution a quatre parties.

| Partie | Ce qu'elle montre |
|---|---|
| Ligne d'en-tête | "René", le nom court du modèle et ce qu'il fait ("analysing", "prioritizing", "resetting", "ingesting", "seeding", "indexing knowledge", puis "finished" ou "stopped on an error"). Dessous : le temps écoulé, le nombre d'appels, les tokens en entrée et en sortie, les secondes par appel, les nouvelles tentatives et les erreurs, comptés par le code à partir de la trace. |
| Le graphe | Chaque étape est une sphère : violette quand elle appelle le modèle, grise quand c'est du code. Les étapes terminées portent leur durée, l'étape en cours est allumée, les arêtes prises sont plus foncées, une boucle montre les éléments faits sur le total, sa cadence et le temps restant. Chaque appel au modèle envoie une impulsion depuis son étape, ambre pour une nouvelle tentative, rouge pour un échec. |
| Lignes d'étapes | Un graphe sans disposition dessinée (seed, reset, stories et autres) affiche une ligne par étape avec son état : "waiting", "running", "done", "failed", "not reached". |
| Le journal | Une ligne par début d'exécution, début d'étape, fin d'étape (avec ses comptes) et appel au modèle, la plus récente en bas. Un bouton "follow" revient à la fin après un défilement vers le haut. |

Cliquer une étape du graphe filtre le journal sur ses lignes ; la ligne "log · all lines · click a step of the graph to see its lines only" devient le nom de l'étape avec un nombre de lignes et un bouton "all". Cliquer une ligne d'appel au modèle ("Open this call as sent and as answered") ouvre la section "Call #<n> of RUN-<n>, as sent and as answered" avec l'appel, et un bouton "Close".

La trace en direct ne porte que des noms et des nombres, jamais de texte client ni de prompt. Ceux-ci restent dans le journal des appels. Une exécution en échec affiche "Error: " avec le détail sous le journal.

Comment la page sait qu'une exécution est vivante :

- L'API diffuse la trace de chaque exécution (`GET /runs/{id}/trace`, événements serveur). Un onglet ouvert en retard reçoit tous les événements depuis le premier. L'API garde les traces des 20 dernières exécutions.
- Une exécution lancée par `make analysis` ou LangGraph Studio tourne dans un autre processus : elle n'a pas de trace en direct et apparaît dans l'historique quand elle se termine.
- Une exécution est vivante tant qu'elle tient un verrou de base de données. Si son processus meurt (redémarrage, plantage), le verrou tombe et l'exécution est morte aussitôt ; l'API ferme les exécutions mortes comme interrompues au démarrage et enregistre un événement `run.interrupted`, si bien que l'historique n'affiche jamais une exécution morte comme en cours.
- Quand une trace n'est plus disponible, la page dit "The live trace of RUN-<n> is gone (the API restarted, or the run is too old): see it in Runs."

Une seule exécution du pipeline tourne à la fois. Une exécution d'une autre page d'étape bloque les boutons ici avec la ligne "<action> RUN-<n> is running: one action at a time, so the buttons here wait for it."

## L'onglet Graphs

L'onglet "Graphs" dessine chaque graphe connu de la console, à partir du graphe compilé lui-même : "Drawn from the compiled graphs (`get_graph().draw_mermaid()`): the picture cannot drift from the code." Il lit `GET /console/graphs`, deux cartes par ligne sur un grand écran.

| Graphe | À quoi il sert |
|---|---|
| `ingest` | Collecte les retours des quatre canaux dans la table des retours. Aucun appel au modèle. |
| `analyze` | Lit les besoins de chaque nouveau retour, les ancre dans le wiki, les écrit en demandes rapprochées du backlog, puis regroupe les demandes en thèmes que le modèle nomme. |
| `prioritize` | Juge l'Impact de chaque fonctionnalité nouvelle ou modifiée, calcule le RICE par le code, propose un plafond MoSCoW, classe selon la capacité par le code, explique les fonctionnalités de l'horizon. Voir [Prioritize](/fr/console/prioritize/). |
| `stories` | Rédige une user story, attend la relecture de la PO, ne pousse vers Plane qu'une fois approuvée. |
| `draft_stories` | Rédige les premières fonctionnalités du plan, un fil `stories` chacune, en attente de la PO. Aucun appel au modèle propre. |
| `assistant` | Le chat : choisit des outils de lecture par tour, puis diffuse une réponse vérifiée par le code. |
| `changes` | Un changement que René a proposé dans le chat : en pause pour la décision de la PO, appliqué par le code. Aucun appel au modèle. |
| `seedgen` | Outil de développement hors de René : des retours fictifs de Cadenza rédigés sur le modèle cloud. |
| `questiongen` | Outil de la console : des questions pour évaluer René, avec les faits attendus choisis par le code. |
| `bug_sheet` | Rédige la fiche d'un bug à partir des mots exacts de ceux qui l'ont signalé, attend la relecture de la PO, ne l'envoie dans Plane qu'au clic de la PO. |
| `guided_analysis` | L'analyse guidée de la PO : chaque retour lu et ancré, ses besoins réglés, puis une route pour chaque besoin choisie par le code et expliquée par René, chaque étape attendant la PO. |

Chaque carte contient :

| Élément | Ce qu'il montre |
|---|---|
| Titre | Le nom du graphe et une pastille "N nodes". |
| Résumé | Une phrase sur le graphe. |
| Puce du modèle avec liste déroulante | Pour les graphes dont la console choisit le modèle (`analyze`, `prioritize`, `stories`, `assistant`) : le fournisseur et le modèle de la prochaine exécution, et les derniers scores d'évaluation. Une fiche de bug tourne sur le modèle de "Stories" et l'analyse guidée sur celui d'"Analysis" : ces deux cartes n'ont pas de puce propre. Les deux générateurs (`seedgen`, `questiongen`) portent une puce ambre qui ne liste que des modèles Mistral. Un modèle que le graphe ne peut pas prendre est grisé avec sa raison. Voir [Affectations](/fr/console/assignments/). |
| Schéma | Le graphe sous forme d'image Mermaid. Les flèches en pointillés sont décidées à l'exécution. |
| "Prompts by node" | Pour chaque nœud qui appelle le modèle, les liens vers les fichiers de prompt qu'il envoie. |
| Pied de carte | "Last run RUN-<n>: <ce qu'elle a fait>." ou "Never run yet." |

Pendant le chargement de la liste, des emplacements gris s'affichent. Une lecture en échec affiche un bloc d'erreur. Sur une page d'étape, l'onglet "Graph" montre la seule carte de son graphe ; si l'API ne liste aucun graphe de ce nom, il dit "The API lists no graph named <name>."

Source : `web/app/console/runs/runs-page.tsx`, `web/app/console/runs/runs-tab.tsx`, `web/app/console/runs/calls-panel.tsx`, `web/app/console/runs/graphs-tab.tsx`, `web/app/console/runs/live-run-view.tsx`, `web/app/console/runs/live-graph-view.tsx`, `web/app/console/runs/run-format.ts`, `web/app/console/runs/graph-layouts.ts`, `web/app/console/runs/page-tabs.tsx`, `web/app/console/graphs/page.tsx`, `api/app/console/graphs.py`, `api/app/runtime/trace.py`, `api/app/runtime/graph_runs.py`, `api/app/db/runs.py`
