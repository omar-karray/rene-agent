---
title: Affectations
description: Comment choisir le modèle que chaque graphe appelle dans la page Assignments de la console, ce qu'un graphe attend d'un modèle, quels modèles sont refusés et pourquoi, et quand un changement s'applique.
sidebar:
  order: 180
---

La page Assignments de la console (`/console/settings/assignments`) choisit le modèle que chaque graphe appelle. Un graphe est l'un des pipelines de René (un run LangGraph). La page s'ouvre depuis le menu Settings : "Settings" dans le menu du compte et `/console/settings` y mènent. Le catalogue des modèles est sur [Modèles](/fr/console/models/) ; où tourne chaque fournisseur, sa clé et un test de connexion sont sur [Fournisseurs](/fr/console/providers/).

Son texte indique "Which model each graph calls. A change applies to the graph's next run; a run in progress keeps its model. A model is offered once its verification passed what the graph needs (Models). Embeddings are not chosen here: they stay on the self-hosted server or in process." La page lit `GET /console/models` (les graphes, rafraîchi quand un choix est enregistré), `GET /health/llm` (toutes les 30 secondes) et `GET /console/runs` pour le dernier run de chaque graphe.

## Le bloc du haut

Le bloc au-dessus du tableau lit "Environment default: <libellé du fournisseur> · <modèle> (LLM_PROVIDER)" : le fournisseur que suit chaque graphe quand aucun modèle n'est choisi ici, et son modèle par défaut. En dessous, une ligne par fournisseur : un point d'état, son libellé, les modèles qu'il propose (ou "no model"), sa santé ("ok", "unreachable", "misconfigured" ou "model missing", avec la latence en millisecondes) et, sur une deuxième ligne, pourquoi il ne peut pas tourner maintenant quand c'est le cas (par exemple un fournisseur cloud sans sa clé).

## Le tableau

Le tableau a une ligne par graphe, avec les colonnes "Graph", "Needs", "Model", "Last run" et "Actions".

| Ligne | Id du graphe | Ce que fait le graphe |
|---|---|---|
| "Analysis" | `analyze` | Lit chaque retour, regroupe les thèmes et écrit les demandes de fonctionnalité. |
| "Prioritization" | `prioritize` | Évalue l'impact de chaque demande ; le code la note et la classe. |
| "Stories" | `stories` | Rédige une user story avec ses critères d'acceptation, puis l'estime. |
| "Chat" | `assistant` | Les réponses de René dans l'application : le défaut, que le choix propre de la PO remplace. |
| "Dataset generator" | `seedgen` | Écrit les retours fictifs : les lots de la console et « Recevoir un retour client » de Flux. Mistral seulement. |
| "Question generator" | `questiongen` | Formule les jeux de questions qui évaluent le chat de René (le code choisit les faits). Mistral seulement. |

Deux graphes n'ont pas de ligne propre. Les fiches de bug (le graphe `bug_sheet`) tournent sur le modèle choisi pour "Stories". L'analyse guidée (le graphe `guided_analysis`) tourne sur le modèle choisi pour "Analysis". Le graphe d'ingestion ne fait aucun appel au modèle.

- **"Needs"** montre ce que la vérification d'un modèle doit avoir réussi pour le graphe : "tools" (un appel d'outil et la boucle d'outils en deux tours) et "JSON" (une réponse au schéma JSON). Chaque graphe a besoin de "JSON" ; "Chat" a besoin de "tools" et "JSON" et fait aussi tenir chaque appel dans la fenêtre de son modèle. Une ligne "<n> models greyed for it" compte les modèles que le graphe ne peut pas prendre.
- **"Model"** montre le modèle sur lequel le graphe tourne, écrit `<libellé du fournisseur> · <modèle>`, et une petite note "environment default" (aucun modèle choisi ici) ou "set here". En dessous, les derniers scores d'évaluation du graphe par fournisseur et modèle (par exemple "not measured" quand il n'y en a pas). Les scores sont lus dans les évaluations gardées ; la page n'en calcule aucun. Une ligne "Chat" dont le modèle a une fenêtre inconnue montre un avertissement "Window unknown: René assumes 8,192 and may refuse every turn. Set it or test the provider." et un lien "Open the model".
- **"Last run"** montre la clé du dernier run du graphe (`RUN-<n>`), son fournisseur et son modèle quand ce run fait partie des 50 derniers ; "—" sinon.

## Changer un modèle

"Change" sur une ligne ouvre "Model of <nom du graphe>". La boîte contient une recherche ("Search models") et une liste de modèles :

- "Environment default" d'abord : le graphe suit le fournisseur par défaut de l'environnement et son modèle par défaut. Non proposé aux deux générateurs, qui tournent sur Mistral seulement.
- Une ligne par modèle du catalogue que le graphe peut prendre : son fournisseur, s'il le sert maintenant, et "current" sur celui qui est utilisé.
- Les modèles que le graphe ne peut pas prendre, grisés avec la raison : un modèle jamais vérifié, qui n'a pas réussi une étape dont le graphe a besoin, qui est désactivé, ou qui n'est pas dans le catalogue. La raison nomme l'étape manquante, par exemple "did not pass the two-round tool loop at its last verification (needs tools and JSON)". Un modèle d'un fournisseur déclaré dans `.env` jamais vérifié est accepté jusqu'à sa première vérification ; une vérification échouée le refuse comme tout autre.

Un clic sélectionne une ligne ; "Use this model" enregistre le choix. "It runs on this model now" s'affiche tant que le modèle actuel est sélectionné.

Les deux générateurs, "Dataset generator" et "Question generator", ne prennent qu'un modèle Mistral, parmi les modèles produit et les modèles de labo du fournisseur Mistral (un modèle de labo peut coûter moins cher). Sans choix, ils utilisent le modèle Mistral par défaut ; un modèle choisi qui sort du catalogue retombe sur lui. Chaque appel Mistral passe par le masquage des données personnelles.

Les graphes produit ("Analysis", "Prioritization", "Stories", "Chat") refusent un modèle de labo, et le message dit pourquoi : "<modèle> is a lab model: the generators and the bench may use it, not René's chat nor the analysis, prioritization and story graphs."

## Ce que fait un changement

- Le choix est enregistré comme l'affectation de modèle du graphe (`PUT /console/models/{graph}`) et consigné comme l'événement `model.assigned` dans le fil d'activité.
- L'API répond 409 avec la raison quand le modèle est refusé : un modèle dont la dernière vérification n'a pas réussi ce que le graphe demande, un fournisseur qui ne peut pas tourner maintenant, un modèle qui ne fait pas partie des modèles permis du fournisseur, un modèle donné sans son fournisseur, ou un fournisseur autre que Mistral pour un générateur. Elle répond 503 quand le catalogue ne peut pas être lu : le changement est refusé plutôt que deviné.
- Un changement s'applique au prochain run du graphe. Un run en cours garde son modèle. Chaque run enregistre son fournisseur et son modèle, que "Last run" et la page Runs montrent. Aucun redémarrage n'est nécessaire.
- L'ordre de priorité est : le choix de modèle propre à la PO dans le chat de l'application (pour le chat de René seulement), puis le modèle affecté ici au graphe, puis le défaut de l'environnement (`LLM_PROVIDER`).
- Seul un administrateur change le modèle d'un graphe ; un relecteur voit "Change" grisé ("Admins only: this account is read-only"). Voir [Comptes en lecture seule](/fr/console/#comptes-en-lecture-seule).

Les embeddings ne se choisissent jamais ici : ils sont calculés en processus ou sur le serveur auto-hébergé, jamais par une API cloud.

Source : `web/app/console/settings/assignments/assignments-settings.tsx`, `web/components/kit/console/assignments.tsx`, `web/components/kit/console/words.ts` (`ASSIGNMENTS`), `web/app/console/settings/rene.ts`, `api/app/console/models.py`, `api/app/console/catalog.py`, `api/app/kit/llm/needs.py`
