---
title: Analyse
description: Comment lancer l'analyse de René depuis la console, ce que compte l'onglet Data et les noms des étapes de l'analyse.
sidebar:
  order: 60
---

"Analysis" (`/console/pipeline/analysis`) est l'étape qui dérive de la structure à partir des retours : ce que demande chaque retour (ses besoins), ce que la documentation couvre déjà pour chaque besoin (l'ancrage), les demandes que ces besoins forment, et les thèmes qui regroupent les demandes. Ce que René dérive est jetable et relançable : les retours sont une entrée fixe, et l'analyse peut être réinitialisée puis relancée. La page suit la mise en page de toute page d'étape ([Les étapes du pipeline](/fr/console/pipeline/)) et a trois onglets, "Runs", "Graph" et "Data", ainsi que le bloc "Compared with the previous run".

Le titre de la page est "Analysis" et sa ligne dit "What René derives from the feedback, disposable and re-runnable: readings, requests and themes." La ligne se termine par "Violet marks what the model wrote; counts are computed by code."

## Lancer l'analyse

L'exécuteur contient deux cellules.

| Cellule | Description dans la cellule | Bouton | Écrit |
|---|---|---|---|
| 04 Reset analysis | "Clear what René derived (themes, requests, scores, stories, his Plane items), keep the feedback, like make reanalyze." | "Run", puis une boîte de dialogue | Supprime ce que René a dérivé et ses propres work items dans Plane ; garde les retours. Voir [Réinitialiser l'analyse](/fr/console/reset-analysis/). |
| 05 Analysis | "Read each new feedback (one call each), embed it, group what no theme holds and name the new groups." | "Run" | Lance l'analyse sur le fournisseur de modèle ; écrit les besoins et leurs vecteurs, les ancrages, les demandes et les thèmes. |

La cellule Analysis montre la pastille de modèle du graphe `analyze` avec une liste déroulante : le fournisseur et le modèle de la prochaine exécution, soit le défaut de l'environnement, soit un modèle d'un fournisseur du catalogue (auto-hébergé ou cloud), avec les derniers scores d'évaluation en dessous. Un modèle qui a échoué à un contrôle exigé par le graphe, ou jamais vérifié, est grisé avec sa raison. Quand le modèle ne peut pas tourner, le bouton est désactivé et la cellule dit "Refused here: `<raison>`".

Détails de l'analyse :

- Bouton : "Run". Il démarre aussitôt, sans confirmation.
- Endpoint : `POST /analysis/run` répond HTTP 202 avec l'identifiant de l'exécution ; `GET /analysis/run` dit si la dernière analyse tourne encore.
- Refus (HTTP 409) : "an analysis is already running", "a prioritize run is running: analyze once it is done", "a reset is running: analyze once it is done", "a story batch is drafting: analyze once it is done".
- Le fournisseur est le modèle du graphe `analyze`, choisi sur la cellule ou dans "Assignments" ([Affectations](/fr/console/assignments/)) ; le choix vaut pour la prochaine exécution.
- Un besoin que le PO a mis de côté avec "Sans suite" ou "Plus tard" n'est placé dans aucune demande par l'exécution. Une exécution ne lit que les retours qu'elle n'a pas encore lus. Une relance sans rien de nouveau ne regroupe rien et n'appelle aucun modèle.
- Quand une exécution a créé ou modifié des demandes, le code lance une priorisation derrière elle, comme une exécution à part, de sorte que le plan ne lit jamais des demandes périmées. Cette exécution apparaît sur la page "Prioritize" ([Priorisation](/fr/console/prioritize/)).
- Une exécution s'arrête, son travail enregistré, quand le fournisseur de modèle ou le serveur de modèles est injoignable ; rien n'est regroupé sur un ensemble partiel de demandes.

La vue en direct suit l'exécution étape par étape (voir [Les étapes du pipeline](/fr/console/pipeline/)). Le bloc "Compared with the previous run" montre les thèmes, les demandes par genre, les bugs par gravité, les retours lus, les retours dans aucun thème et le coût de l'exécution.

Équivalents make, lancés depuis le dépôt sur la machine hôte :

| Cible | Ce qu'elle fait |
|---|---|
| `make analysis` | Tout le graphe `analyze`. Options `LIMIT=20` (un échantillon stratifié), `IDS=806,844` (ces retours seulement), `AGAIN=1` (relire les identifiants donnés). Sans trace en direct dans la console, mais enregistrée comme une exécution. |
| `make analysis-read` | L'étape de lecture seule, avec les mêmes options. |
| `make analysis-ground` | L'étape d'ancrage seule, avec les mêmes options. Elle a besoin de l'index de connaissances : lancer d'abord `make knowledge-index`. |
| `make reanalyze` | La même réinitialisation que la cellule Reset analysis : `SCOPE=grouping` ou `SCOPE=reading`, et `FORCE=1` saute la confirmation tapée. |

## L'onglet Data

L'onglet "Data" (`?tab=data`) montre ce que le pipeline a produit jusqu'ici. Il lit `GET /console/data` et se rafraîchit toutes les 10 secondes. Les comptes viennent de Postgres ; seuls les libellés et les résumés des thèmes viennent du modèle. Pendant l'attente de la réponse il montre un emplacement gris, et en cas d'échec la ligne rouge "Could not load: `<message>`".

| Tuile | Signification |
|---|---|
| "feedback" | Tous les retours collectés par l'ingestion. |
| "read by the model" | Les retours que l'étape de lecture a lus (leur date de traitement est renseignée). |
| "embedded" | Les retours qui ont un vecteur. |
| "in a theme" | Les retours distincts reliés à un thème, avec le nombre de thèmes en dessous. |
| "flagged" | Les retours dont le texte s'adresse à une IA (le drapeau d'instruction suspecte). |

Sous les tuiles viennent deux répartitions, chacune une rangée de badges `nom compte` triés par compte, ou "nothing yet" quand elle est vide :

| Répartition | Ce qu'elle compte |
|---|---|
| "By channel" | Les retours par canal : email, intake, comment, inapp. |
| "By kind, as the model read them" | Les retours lus par genre ; un retour qui porte plusieurs genres compte sous chacun. |

La carte "Themes" porte une pastille violette "named by the model" et la ligne "Grouped by code, named and summarised by the model (in French, like the feedback). Size: feedback linked to the theme, counted by Postgres." Son tableau a les colonnes size, label et summary (la colonne summary se masque sur les écrans étroits), triées par taille décroissante. Les libellés et les résumés sont en français, comme le contenu généré du produit. Quand il n'y en a aucun, la carte dit "No theme yet: run Analyze above." L'onglet ne montre aucun contrôle d'écriture.

## Les étapes et leurs noms

Le graphe `analyze` est une exécution dont les quatre phases sont des graphes compilés à part entière. Leurs étapes portent des noms en mots du produit, verbe puis objet, et le même nom apparaît dans l'onglet Graph, la vue en direct, le tableau des étapes d'une exécution, le journal d'appels et les pages de prompts. Le nœud de phase est `read_new_feedback`, qui diffère de l'étape à modèle `read_feedback` qu'il contient : un journal d'appels nomme donc toujours l'étape.

| Phase | Étape | Genre | Ce qu'elle fait |
|---|---|---|---|
| `read_new_feedback` | `load_unread_feedback` | code | Charge les retours jamais lus, chaque commentaire avec le titre de son work item parent. |
| `read_new_feedback` | `read_feedback` | modèle de chat | Lit le lot suivant, un appel par retour, avec une reprise qui porte les problèmes du contrôle. |
| `read_new_feedback` | `check_readings` | code | Vérifie que les citations sont ancrées et fusionne les besoins en double. |
| `read_new_feedback` | `embed_needs` | embedder | Calcule un vecteur par besoin et par retour. |
| `read_new_feedback` | `save_readings` | code | Enregistre les besoins, les colonnes du retour et les vecteurs en une transaction, puis boucle sur le lot suivant. |
| `ground_needs` | `load_ungrounded_needs` | code | Charge les retours lus dont les besoins ne sont pas ancrés. |
| `ground_needs` | `retrieve_sections` | code | Trouve, pour chaque besoin, les sections les plus proches du wiki Cadenza. |
| `ground_needs` | `judge_needs` | modèle de chat | Un appel par retour : chaque besoin face à ses sections ; les besoins sous le seuil sont décidés par le code. |
| `ground_needs` | `save_groundings` | code | Enregistre la résolution et l'ancrage de chaque besoin. |
| `plan_requests` | `load_open_needs` | code | Charge les besoins ancrés qui demandent quelque chose et les demandes enregistrées. |
| `plan_requests` | `attach_to_requests` | code | Rattache un besoin à la demande enregistrée à laquelle il appartient. |
| `plan_requests` | `group_new_needs` | code | Regroupe les besoins restants par genre. |
| `plan_requests` | `write_requests` | modèle de chat | Un appel par groupe : écrit sa demande, ou découpe un groupe lâche en une à quatre. |
| `plan_requests` | `match_to_backlog` | code et modèle de chat | Présélectionne, puis juge, quel work item du backlog correspond à chaque nouvelle demande. |
| `plan_requests` | `save_requests` | code | Enregistre les demandes, les liens, les rapprochements au backlog et les centroïdes en une transaction. |
| `group_themes` | `load_unthemed_requests` | code | Charge les demandes sans thème. |
| `group_themes` | `assign_to_themes` | code | Rattache une demande au thème enregistré auquel elle appartient. |
| `group_themes` | `group_new_themes` | code | Regroupe les demandes restantes en nouveaux thèmes. |
| `group_themes` | `name_themes` | modèle de chat | Un appel par nouveau groupe : un libellé, un résumé et des problèmes utilisateurs, vérifiés par le code. |
| `group_themes` | `save_themes` | code | Enregistre les thèmes, les liens et les centroïdes en une transaction. |

Les phases s'enchaînent dans cet ordre : `read_new_feedback`, `ground_needs`, `plan_requests`, `group_themes`. Quand une phase s'arrête (le fournisseur, le serveur de modèles ou l'index du wiki est indisponible), l'exécution se termine là et rien n'est regroupé sur un ensemble partiel. L'onglet Graph du graphe dessine les vingt étapes ; les flèches en pointillés sont décidées à l'exécution.

Source : `web/app/console/pipeline/analysis/page.tsx`, `web/app/console/pipeline/_components/stage-page.tsx`, `web/app/console/runs/data-tab.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/reset-dialog.tsx`, `api/app/console/graphs.py`, `api/app/analysis/routes.py`, `api/app/analysis/graphs/pipeline.py`, `api/app/analysis/graphs/read_feedback.py`, `api/app/analysis/graphs/ground_needs.py`, `api/app/analysis/graphs/plan_requests.py`, `api/app/analysis/graphs/group_themes.py`, `Makefile`
