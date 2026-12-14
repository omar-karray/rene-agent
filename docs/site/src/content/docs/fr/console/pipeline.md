---
title: Les étapes du pipeline
description: Comment est organisée une page d'étape du pipeline dans la console, comment suivre une exécution en direct et comment comparer deux exécutions.
sidebar:
  order: 30
---

Le menu "Pipeline" de la console contient une page par étape du pipeline de René : "Ingest", "Knowledge index", "Analysis" et "Prioritize". Les quatre pages partagent une même mise en page, décrite ici. Une étape est un pas du pipeline que l'opérateur lance depuis un bouton ; ses actions sont des exécutions en arrière-plan, et une exécution (un « run ») est un passage enregistré d'un graphe (un programme LangGraph de René).

<img src="/screens/console/light/pipeline.png" alt="La page d'étape Analysis de la console : le lanceur, puis la comparaison avec l'exécution précédente." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/console/dark/pipeline.png" alt="La page d'étape Analysis de la console : le lanceur, puis la comparaison avec l'exécution précédente." class="light:sl-hidden" loading="lazy" />

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Du bouton Run à l'exécution enregistrée
  accDescr: L'opérateur appuie sur Run. L'API démarre une exécution en arrière-plan et répond avec son identifiant. La page suit l'exécution en direct, l'exécution est enregistrée, et l'onglet Runs et la comparaison la lisent.
  button[Bouton Run]
  start[Démarrer l'exécution]
  follow[Suivre l'exécution en direct]
  record[Enregistrer l'exécution]
  tabs[Onglet Runs et comparaison]
  button --> start --> follow --> record --> tabs
  class button po
  class start,follow,record step
  class tabs src
```

<figcaption>Une exécution démarre aussitôt en arrière-plan ; la page la suit, et l'exécution enregistrée alimente les onglets et la comparaison.</figcaption>
</figure>

## Anatomie d'une page d'étape

De haut en bas, une page d'étape contient un titre, l'exécuteur (« runner »), la comparaison (deux étapes) et les onglets.

| Partie | Ce qu'elle contient |
|---|---|
| Titre et description | Le nom de l'étape en titre h1, et une ligne qui dit ce que fait l'étape. Sur les étapes qui appellent un modèle, la ligne ajoute "Violet marks what the model wrote; counts are computed by code." |
| "Runner" | Les actions de l'étape, chacune avec un bouton Run, puis la vue en direct de l'exécution en cours. |
| "Compared with the previous run" | La dernière exécution face à la précédente. Sur "Analysis" et "Prioritize" seulement. |
| Onglets | "Runs" sur chaque étape ; "Graph" quand l'étape lance un graphe ; "Data" sur "Analysis" seulement. |

Les étapes diffèrent par leurs actions et leurs onglets :

| Étape | Adresse | Actions dans l'exécuteur | Onglets | Comparaison |
|---|---|---|---|---|
| "Ingest" | `/console/pipeline/ingest` | Seed, Ingest | Runs, Graph (`ingest`) | non |
| "Knowledge index" | `/console/pipeline/knowledge` | Knowledge index | Runs | non |
| "Analysis" | `/console/pipeline/analysis` | Reset analysis, Analysis | Runs, Graph (`analyze`), Data | oui |
| "Prioritize" | `/console/pipeline/prioritize` | Prioritize | Runs, Graph (`prioritize`) | oui |

L'onglet ouvert est conservé dans l'adresse sous la forme `?tab=` : le premier onglet n'a pas de paramètre, donc un lien tel que `/console/pipeline/analysis?tab=data` ouvre l'onglet Data. À droite de la barre d'onglets, une petite icône et une heure montrent le dernier rafraîchissement de la liste des exécutions, relue toutes les 10 secondes.

## L'exécuteur d'une étape

"Runner" est un bloc bordé dont la ligne d'en-tête dit "One action at a time across the whole pipeline." Sur une étape qui appelle un modèle, elle ajoute que chaque graphe tourne sur son propre modèle, choisi sur sa cellule ou sa carte (le même choix se fait dans "Assignments", voir [Affectations](/fr/console/assignments/)), et montre "environment default" avec une pastille qui nomme le fournisseur et le modèle par défaut.

Chaque action est une cellule. Les cellules d'une page sont côte à côte quand l'étape a deux actions.

| Partie d'une cellule | Ce qu'elle montre |
|---|---|
| Numéro et nom | Sa position dans le pipeline (01 Seed, 02 Ingest, 03 Knowledge index, 04 Reset analysis, 05 Analysis, 06 Prioritize) et son nom. |
| Bouton | "Run" sur la plupart des actions, "Rebuild" sur l'index de connaissances. Pendant que l'action tourne, le bouton affiche "Running" avec un indicateur, et "Starting" pendant l'envoi de la requête. |
| Description | Une ligne qui dit ce que fait l'action. |
| Ligne d'état | Sur l'index de connaissances seulement : voir [Index de connaissances](/fr/console/knowledge-index/). |
| Modèle | Pour les actions à modèle, la pastille du modèle avec une liste déroulante pour choisir le fournisseur et le modèle de la prochaine exécution. Pour les autres, le texte "no model", ou "no LLM · EmbeddingGemma, in process" pour l'index de connaissances. Le menu liste tous les fournisseurs du catalogue avec leurs modèles ; un modèle que le graphe ne peut pas prendre (jamais vérifié, échec à un contrôle qu'il exige, ou désactivé) est grisé, non choisissable, et dit pourquoi sous son nom. Un chat qui partage le serveur auto-hébergé avec une exécution attend son tour. |
| Refus | "Refused here: `<raison>`" en rouge quand le modèle ne peut pas tourner : aucun modèle configuré, un fournisseur verrouillé car modèle cloud sans masqueur de données personnelles, ou un fournisseur injoignable, mal configuré ou dont le modèle manque. Le bouton est désactivé. L'API refuse les mêmes cas, ainsi qu'un modèle que le catalogue marque comme non vérifié pour les besoins du graphe. |
| Dernière exécution | Un point d'état (done, failed, running), la clé de l'exécution, son âge ("just now", "3 min ago"), sa durée et une ligne de ce qu'elle a fait ; "no end recorded yet" pour une exécution sans fin ; "Never run." quand il n'y en a aucune. |

Seed affiche "Never loaded from here (make seed keeps no run row)." quand aucune exécution de seed n'est enregistrée.

Deux actions demandent d'abord une confirmation, dans une boîte avec un bouton "Cancel" : Seed ("Load the seed dataset?", confirmé par "Load seed") et Reset analysis ("Reset René's analysis?"). Les autres actions démarrent aussitôt.

Une seule action tourne à la fois dans tout le pipeline. Tant qu'une exécution est en cours, chaque bouton "Run" est désactivé. Cela vaut pour une exécution lancée depuis n'importe quelle page d'étape, depuis un écran du produit ou par un autre client de l'API, et l'API refuse aussi un chevauchement par un HTTP 409. Quand l'exécution d'une autre étape retient les boutons, l'exécuteur dit "`<action>` RUN-`<n>` is running: one action at a time, so the buttons here wait for it." avec un lien "Follow it on the `<étape>` page". Un démarrage refusé affiche "`<action>` refused. HTTP 409: `<raison>`".

Sous les cellules, l'exécuteur montre l'une de trois choses : la vue en direct de l'exécution suivie (section suivante), le message de retenue ci-dessus, ou la ligne d'attente "A run started here or on a product screen is followed live, node by node. Runs from `make` targets or Studio appear in the runs below when they end."

## La vue en direct d'une exécution

La vue en direct suit l'exécution en cours, nœud par nœud, à partir de sa trace. L'API diffuse la trace en événements serveur (server-sent events) à `GET /runs/{id}/trace` ; elle ne contient que des noms et des nombres. Elle existe pour les exécutions que ce processus de l'API a démarrées. Une exécution lancée par `make` tourne dans son propre processus, a une exécution enregistrée et un journal d'appels, mais pas de trace en direct.

La vue a cinq parties :

| Partie | Ce qu'elle montre |
|---|---|
| En-tête | Une ligne "René · `<modèle>` · `<activité>`" (activités : seeding, ingesting, resetting, analysing, prioritizing, indexing knowledge, puis "finished" ou "stopped on an error"), avec un badge "running", "done" ou "failed", et un lien "steps and calls in Runs". |
| Compteurs | "elapsed", puis une fois le modèle appelé : appels, jetons en entrée et en sortie, secondes par appel, reprises (en ambre au-dessus de 0) et erreurs (en rouge au-dessus de 0). |
| Graphe | Le graphe de l'exécution dessiné en direct : chaque étape est une sphère avec son nom de code ; le violet marque les étapes qui appellent le modèle, le gris les étapes de code seul. Une étape terminée porte son temps, celle en cours est allumée, les arêtes empruntées sont plus foncées, une boucle montre son avancement, et chaque appel au modèle envoie une impulsion. Sans dessin prévu, une ligne par étape en liste l'état. |
| Journal | Une ligne par début d'étape, fin d'étape et appel au modèle, la plus récente en bas, dans une zone défilante nommée "Run log". Un bouton "follow" apparaît après un défilement vers le haut et revient à la fin. |
| Panneau d'appel | Cliquer sur une ligne d'appel au modèle ouvre "Call `#<seq>` of RUN-`<n>`, as sent and as answered", avec un bouton "Close". |

L'état d'une étape se lit waiting, running, done, failed ou "not reached". Les étapes qui traitent des éléments montrent une barre de progression et une ligne comme "reading 75 / 486" avec un rythme par minute et le temps restant. Dans le graphe, un clic sur une étape filtre le journal sur ses lignes : la ligne "log · all lines · click a step of the graph to see its lines only" devient le nom de l'étape avec son nombre de lignes et un bouton "all" pour lever le filtre.

À la fin, la vue montre le rapport de l'exécution : pour Ingest, "`<n>` new, `<n>` already there, `<s>` s" et une liste "canal +n" (une erreur par canal en rouge) ; pour Seed, "`<n>` created, `<n>` already there" et les comptes par cible ; pour Reset analysis, la portée, si les décisions de la PO ont été oubliées et ce qui a été effacé ; pour l'index de connaissances, les sections, les pages, le nombre de vecteurs calculés et les ajoutées, mises à jour, supprimées, inchangées. Une erreur termine la vue par une ligne "Error: `<détail>`". Quand la trace en direct a disparu (l'API a redémarré, ou l'exécution est trop ancienne), la vue dit "The live trace of RUN-`<n>` is gone (the API restarted, or the run is too old): see it in Runs."

## Les onglets d'une page d'étape

Les onglets se trouvent sous l'exécuteur et la comparaison.

| Onglet | Ce qu'il contient |
|---|---|
| "Runs" | Les exécutions des graphes de l'étape, la plus récente d'abord, choisies parmi les 200 dernières exécutions que renvoie l'API. Une ligne dit quels graphes sont listés et renvoie vers "Runs" pour tous. Un tableau liste, par exécution : un chevron, la clé de l'exécution, le graphe avec un point d'état, la pastille du modèle (ou "no model"), l'heure de début, la durée et une ligne de ce qu'elle a fait. "No run yet." s'affiche quand la liste est vide. |
| "Graph" | La carte du graphe de l'étape : son nom, un badge "`<n>` nodes", un résumé d'une ligne, le sélecteur de modèle pour les graphes dont le modèle se choisit dans la console, le diagramme, les prompts de chaque nœud à modèle sous forme de liens, et "Last run RUN-`<n>`: `<ce qu'elle a fait>`." ou "Never run yet." Le texte "Dashed arrows: decided at run time." explique le diagramme. Une ligne dit que le diagramme est dessiné à partir du graphe compilé. Quand l'API ne liste aucun graphe de ce nom : "The API lists no graph named `<nom>`." |
| "Data" | Sur "Analysis" seulement : ce que le pipeline a produit jusqu'ici. Voir [Analyse](/fr/console/analysis/). |

Un clic sur une ligne d'exécution ouvre ses étapes : un tableau aux colonnes node, runs, time (avec une barre), model calls et errors, et un repli "raw stats". Cliquer sur un nombre d'appels au modèle ouvre les appels de ce nœud tels qu'envoyés et tels que répondus. Un lien de la forme `/console/runs?run=<id>&node=<node>` ouvre une exécution à un nœud donné ; "`<clé>` is not among the last `<n>` runs the console lists." s'affiche quand l'exécution est plus ancienne que la liste.

## Comparer deux exécutions

"Compared with the previous run" met la dernière exécution d'un graphe en face de la précédente. Il existe sur "Analysis" et "Prioritize". Le code calcule chaque nombre et chaque différence à partir du résultat que chaque exécution garde en se terminant (`GET /console/runs/comparison`, relu toutes les 30 secondes) ; la page ne fait que les mettre en forme.

La ligne du bloc dit "The latest `<Analysis ou Prioritize>` against the run before, from what each kept when it ended. Computed by code." Son en-tête relie les deux exécutions par leur clé. Son corps prend l'une de ces formes :

| État | Ce que la page montre |
|---|---|
| Chargement | "Loading…" |
| Erreur | "The comparison could not be read: `<message>`". |
| Aucune exécution terminée | "No finished run yet." |
| Une seule exécution | "One run only: nothing to compare yet." |
| Pas de résumé | "No summary for RUN-`<n>` and RUN-`<m>` (older than this view, failed, or stopped before ranking): nothing to compare." |
| Comparé | Un tableau aux colonnes count, before, after et change. Un changement se lit comme un nombre signé, "=" quand c'est égal, "new" ou "gone". |

Pour "Analysis", les comptes sont les thèmes, les demandes (par genre), les bugs (par gravité), les retours lus, les retours dans aucun thème, et le coût de l'exécution : appels au modèle, reprises, éléments en échec et secondes. Pour "Prioritize", les comptes sont les candidats, les classés, les non scorés, les écartés et les mêmes lignes de coût. "Prioritize" ajoute le top dix tel que l'exécution l'a classé : pour chaque demande, son rang (et le rang précédent entre parenthèses), son titre, son score RICE (avant et après quand il a changé) et un marqueur : "entered", "left", "↑`<n>`", "↓`<n>`" ou "=". Les demandes sont appariées par le texte du titre parce que les identifiants changent d'une réinitialisation à l'autre : un titre écrit autrement se lit comme une demande qui sort et une autre qui entre. Quand les deux exécutions ont classé sous des lentilles différentes, le bloc dit "The two runs ranked under different lenses."

Source : `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/_components/model-picker.tsx`, `web/app/console/runs/live-run-view.tsx`, `web/app/console/runs/live-run.ts`, `web/app/console/runs/live-graph-view.tsx`, `web/app/console/runs/comparison.tsx`, `web/app/console/runs/page-tabs.tsx`, `web/app/console/runs/runs-tab.tsx`, `web/app/console/runs/data-tab.tsx`, `web/app/console/runs/actions.ts`, endpoints `GET /runs/{id}/trace`, `GET /console/runs`, `GET /console/runs/comparison`
