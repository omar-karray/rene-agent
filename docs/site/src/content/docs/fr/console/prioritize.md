---
title: Prioriser
description: Comment lancer l'étape Prioritize de la console, ce qu'elle écrit et comment ses étapes sont nommées.
sidebar:
  order: 80
---

La page Prioritize (`/console/pipeline/prioritize`) lance le graphe `prioritize` : il juge chaque demande, la score, propose une catégorie MoSCoW, classe le plan et explique le rang. Son texte d'introduction dit : "What René derives from the requests, disposable and re-runnable: Impact, RICE by code, MoSCoW, the rank." Une **demande** est une fonctionnalité ou un bug que un ou plusieurs besoins clients réclament ; le **RICE** est le score fait de la Portée (Reach), de l'Impact, de la Confiance (Confidence) et de l'Effort ; le **MoSCoW** est la catégorie Must, Should, Could, Won't d'une fonctionnalité. Cette page s'adresse à la personne qui pilote la console et veut rafraîchir le plan.

## Lancer la priorisation

La page a un titre et un texte d'introduction, puis un bloc Runner, un bloc de comparaison et deux onglets. Une ligne sous l'introduction dit "Violet marks what the model wrote; counts are computed by code."

| Élément | Ce qu'il montre ou fait |
|---|---|
| Bloc "Runner", cellule "Prioritize" | Une cellule avec l'action de l'étape. Le bouton affiche "Run" ("Starting" pendant l'envoi de la requête, "Running" pendant l'exécution). |
| Puce du modèle avec sa liste déroulante | Le fournisseur et le modèle que la prochaine exécution utilise. La liste les choisit pour ce graphe ; "environment default" dans l'en-tête du bloc montre la valeur par défaut. |
| Description dans la cellule | "Assess each request's Impact, score RICE in code, propose MoSCoW and explain the rank (about 3 calls each)." |
| Ligne de dernière exécution | Un point d'état (done, failed, running), la clé de l'exécution, son âge, sa durée et un résultat d'une ligne. "Never run." s'il n'y en a pas. |
| Exécution suivie | Pendant une exécution de cette étape, sa vue en direct s'affiche sous les cellules ; voir [Exécutions et graphes](/fr/console/runs/#vivacité-dune-exécution). |
| "Compared with the previous run" | La dernière exécution Prioritize face à la précédente, calculée par le code (voir plus bas). |
| Onglet "Runs" | L'historique des seules exécutions `prioritize`. |
| Onglet "Graph" | Le schéma du graphe `prioritize`, ses prompts par nœud et son modèle. |

Écrit : lance la priorisation sur le modèle choisi pour le graphe (le défaut de l'environnement, ou le choix fait sur la cellule, la carte ou dans "Assignments", voir [Affectations](/fr/console/assignments/)) ; écrit une ligne de score par demande jugée ou expliquée, et un événement `ranking.updated`.

### Quand le bouton attend ou refuse

- Le bouton est désactivé tant qu'une autre exécution est en cours (le pipeline fait une action à la fois). Une exécution d'une autre étape affiche "<action> RUN-<n> is running: one action at a time, so the buttons here wait for it." avec un lien vers sa page.
- Le bouton est désactivé quand le modèle du graphe ne peut pas répondre. La cellule affiche alors "Refused here: ..." avec la raison, par exemple "No <provider> model is configured." ou "The <provider> model is <status>: ...". Un fournisseur verrouillé affiche "<provider> is locked: a cloud model without its PII masker."
- L'API refuse un lancement avec HTTP 409 tant qu'une exécution prioritize, une analyse, une réinitialisation ou un lot de stories tourne. La page affiche "Prioritize refused. HTTP 409: ..." avec la raison, par exemple "an analysis is running: prioritize once it is done".

### Comparer avec l'exécution précédente

Le bloc "Compared with the previous run" lit `GET /console/runs/comparison`. Il montre les nombres que chaque exécution a gardés, jamais recalculés dans le navigateur.

| État | Message |
|---|---|
| Aucune exécution terminée | "No finished run yet." |
| Une seule exécution | "One run only: nothing to compare yet." |
| Pas de résumé | "No summary for RUN-<n> and RUN-<n> (older than this view, failed, or stopped before ranking): nothing to compare." |
| Deux exécutions | Un tableau "count / before / after / change", puis le top dix du plan avec rang, titre, RICE et mouvement ("entered", "left", une flèche avec le rang gagné ou perdu). |

Le classement est celui de René, avant toute surcharge de la PO. Les demandes sont appariées par le texte du titre : un titre que René écrit autrement se lit comme une demande qui sort et une autre qui entre. Quand les deux exécutions ont classé sous des lentilles différentes, le bloc dit "The two runs ranked under different lenses."

## Ce que prioritize écrit

Une exécution écrit seulement dans la base de données, jamais dans Plane.

| Quoi | Où | Quand |
|---|---|---|
| Une ligne de score par demande jugée dans l'exécution | La table `score`, source "agent" : Reach, Impact, Confidence, Effort, la valeur RICE, la catégorie MoSCoW, la justification, le fournisseur, le modèle, l'identifiant d'exécution, le jugement avec ses preuves, une empreinte et les faits sur lesquels repose le rang. | À la dernière étape, pour chaque demande jugée ou dont la justification a été écrite. |
| Un événement `ranking.updated` | Le flux d'activité, acteur "pipeline", avec la clé de l'exécution et le nombre de demandes jugées. | Dans la même transaction, quand quelque chose a été enregistré. |
| La ligne d'exécution | L'historique des exécutions, graphe `prioritize`, avec les comptes (jugées, réutilisées, en échec, arrêt, fonctionnalités par catégorie MoSCoW, bugs par gravité, capacité, points engagés, non classées), les positions du plan enregistré et les étapes. | À la fin de l'exécution. |

Une exécution est incrémentale. Seules les demandes dont le jugement manque, a changé ou est incomplet sont jugées ; les autres gardent leur jugement enregistré. L'API accepte `POST /prioritize/run?rejudge_all=true` pour juger de nouveau toutes les demandes ; le bouton de la console ne l'envoie pas.

Une exécution qui perd son fournisseur de modèle cesse d'interroger le modèle, score et classe quand même par le code, et enregistre ce qu'elle a jugé avant la perte. La ligne de l'exécution se termine alors par "stopped: model unreachable".

La ligne de résultat d'une exécution dans l'historique affiche "`<n>` judged, `<n>` reused", puis ", `<n>` failed" si certaines ont échoué, ", `<n>` not ranked" si des demandes n'ont pas pu être notées, et ", stopped: model unreachable" quand le modèle a été perdu.

### Lancement enchaîné après une analyse

Quand une exécution d'analyse se termine après avoir créé ou modifié des demandes, le code lance de lui-même une exécution prioritize, sur le modèle choisi pour le graphe `prioritize`. C'est une ligne d'exécution distincte. Le lancement est refusé tant qu'une autre exécution prioritize ou une réinitialisation tourne.

Points d'accès : `POST /prioritize/run` (202 et l'identifiant d'exécution), `GET /prioritize/run` (la dernière exécution de ce processus de l'API et si elle tourne), `GET /runs/{id}/trace` (la trace en direct), `GET /console/runs/comparison`, `GET /console/graphs`. Aucune cible make ne lance prioritize seule ; `make analysis` la lance après l'analyse quand des demandes ont changé.

## Les étapes du graphe prioritize et leurs noms

Le graphe a huit étapes, nommées verbe plus objet, identiques dans la vue en direct, l'historique, l'onglet Graph et le journal des appels. Trois appellent le modèle.

| Étape | Nature | Ce qu'elle fait |
|---|---|---|
| `load_requests` | code | Lit chaque demande avec ses besoins, les jugements enregistrés et les surcharges de la PO ; choisit les demandes à juger. |
| `select_evidence` | code | Choisit les besoins montrés au modèle pour chaque fonctionnalité ; un bug ne montre rien (il est trié, pas scoré par RICE) ; une fonctionnalité sans rien de scorable reste non classée. |
| `assess_impact` | modèle | Un appel par demande à juger : le niveau d'Impact, l'objectif servi, la taille d'effort. |
| `score_rice` | code | Score chaque fonctionnalité avec Reach, Impact, Confidence et Effort. |
| `propose_moscow` | modèle | Un appel par demande jugée : le plafond MoSCoW, plafonné par le code quand le signal est faible. |
| `rank_requests` | code | Remplit l'horizon selon la capacité, classe les fonctionnalités et garde les faits de chacune. |
| `explain_ranks` | modèle | Écrit la justification de chaque fonctionnalité du plan dont la justification manque ou est périmée. |
| `save_judgments` | code | Enregistre ce qui a été jugé et les justifications, avec empreinte et faits. |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Étapes du graphe prioritize
  accDescr: Le graphe prioritize charge les demandes, choisit les preuves, évalue l'impact avec le modèle, calcule le RICE par le code, propose le MoSCoW avec le modèle, classe les demandes par le code, explique les rangs avec le modèle, puis enregistre les jugements.
  load[load_requests] --> select[select_evidence] --> assess[assess_impact<br/>modèle]
  assess --> score[score_rice] --> propose[propose_moscow<br/>modèle]
  propose --> rank[rank_requests] --> explain[explain_ranks<br/>modèle]
  explain --> save[save_judgments]
  class load,select,assess,score,propose,rank,explain,save step
```

<figcaption>Le code calcule le score et le rang ; le modèle juge l'Impact, propose le plafond et écrit la justification.</figcaption>
</figure>

Dans l'onglet Graph, les étapes qui appellent le modèle sont en violet et celles de code en gris. La vue en direct allume l'étape en cours et affiche les éléments traités, par exemple "assessing 12 / 40", avec une cadence et le temps restant.

Source : `web/app/console/pipeline/prioritize/page.tsx`, `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/comparison.tsx`, `api/app/prioritization/graphs/prioritize.py`, `api/app/prioritization/graphs/runner.py`, `api/app/prioritization/routes.py`
