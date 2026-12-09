---
title: Index de connaissances
description: Ce que contient l'index de connaissances, comment voir s'il est à jour et le reconstruire depuis la console, et comment le contrôler avec make.
sidebar:
  order: 50
---

"Knowledge index" (`/console/pipeline/knowledge`) est la deuxième entrée du pipeline de René : ce qui est écrit, par opposition à ce que les clients écrivent. L'index de connaissances est une table de sections découpées dans deux sites publics, chaque section étant stockée avec un vecteur et une entrée en texte intégral, pour que René puisse les chercher. L'analyse le lit pour ancrer un besoin dans la documentation Cadenza, et le chat de René le lit pour répondre aux questions de méthode et de produit. La page a une seule action, "Rebuild", et suit la mise en page de toute page d'étape ([Les étapes du pipeline](/fr/console/pipeline/)) avec un seul onglet, "Runs".

Le titre de la page est "Knowledge index" et sa ligne dit "René's second input: what is written down, the Cadenza wiki and the docs site."

## Ce que contient l'index de connaissances

Exactement deux dossiers sont indexés, tous deux publiés sur un site public :

| Source | Dossier | Langue |
|---|---|---|
| Le wiki Cadenza | `seed/docs` | Français |
| Le site de documentation | `docs/site/src/content/docs` | Anglais à la racine, français sous `fr/` |

Rien d'autre n'est indexé : aucun document de pilotage interne, aucun fichier du jeu de données, aucun prompt. Chaque page est découpée en sections à ses titres. Une section est identifiée par sa source, sa langue, sa page et son ancre, et elle n'est recalculée que si le hash de son contenu change. L'embedder est celui qui est configuré (EmbeddingGemma sur le serveur de modèles auto-hébergé, ou dans le processus de l'API) ; une API cloud ne calcule jamais un embedding.

La cellule porte le numéro "03", le bouton "Rebuild", et la ligne "no LLM · EmbeddingGemma, in process" là où les autres cellules montrent un modèle. Sa description dit "The Cadenza wiki and the docs site, cut into sections; only new or changed ones are embedded, in process. Also refreshed at API start-up."

## Lire l'état de l'index

Au-dessus de sa dernière exécution, la cellule montre une ligne d'état avec un point coloré. La page lit `GET /console/knowledge/status` à son ouverture, toutes les 30 secondes et à la fin de chaque exécution. L'appel compare les hashes des sources avec la table et ne charge aucun modèle.

| Ligne | Point | Signification |
|---|---|---|
| "up to date · `<n>` sections from `<p>` pages" | vert | Chaque section des sources a sa ligne, aucune n'est modifiée ni en trop. |
| "`<a>` stale, `<b>` missing, `<c>` orphan · rebuild · embeds `<n>`" | ambre | Une section stale a changé ou a seulement bougé ; une section missing n'a pas encore de ligne ; une ligne orphan n'a aucune section dans les sources. "embeds `<n>`" est le nombre de vecteurs qu'une reconstruction calcule. Pendant une reconstruction, "rebuild" devient "rebuilding". |
| "unavailable · `<raison>`" | rouge | Les sources ne sont pas montées, la table n'est pas migrée ou la base est arrêtée. |
| "status: checking…" | gris pulsant | La première réponse est attendue. |
| "status unknown: the API did not answer" | gris pulsant | L'appel d'état a échoué. |

Sous l'état, la ligne de dernière exécution montre son point, sa clé, son âge et sa durée, et un résumé tel que "`<n>` sections, +`<ajoutées>`, ~`<mises à jour>`, −`<supprimées>`, `<n>` embedded". L'appel d'état renvoie aussi la dernière reconstruction, qui qu'en soit l'auteur : la console, `make` ou le démarrage.

## Rebuild : reconstruire l'index

"Rebuild" relit les deux dossiers et met l'index en accord avec eux.

- Bouton : "Rebuild" (une icône et le mot ; "Running" avec un indicateur pendant l'exécution, "Starting" pendant l'envoi de la requête). Il démarre aussitôt, sans confirmation.
- Écrit : les sections et leurs vecteurs dans l'index de connaissances. Seules les sections nouvelles ou modifiées sont embeddées ; une section qui a seulement bougé est réécrite et garde son vecteur ; une section disparue des sources est supprimée ; le reste n'est pas touché. Aucun modèle de chat n'est appelé.
- Endpoint : `POST /console/knowledge/run` répond HTTP 202 avec l'identifiant de l'exécution, `GET /console/knowledge/run` dit si la dernière reconstruction tourne encore.
- Refus : HTTP 409 "a `<graphe>` run is going on: rebuild once it is done" tant qu'une autre action du pipeline tourne, car la reconstruction partage l'embedder avec l'analyse.

La vue en direct montre trois étapes : `read_sections` (les pages lues et découpées), `embed_sections` (les sections nouvelles et modifiées embeddées) et `save_sections` (une transaction écrit le résultat). Tous les vecteurs sont calculés avant l'unique écriture : quand l'embedder échoue, par exemple serveur de modèles arrêté, l'étape `embed_sections` échoue, l'exécution se ferme avec son erreur et l'index reste tel qu'il était.

La ligne de résultat dit "`<chunks>` sections from `<pages>` pages in `<s>` s, `<n>` embedded." suivie de "added +`<n>`", "updated ~`<n>`" (sections modifiées et déplacées), "removed −`<n>`" et "unchanged `<n>`".

L'index se rafraîchit aussi de lui-même au démarrage de l'API, si le réglage `KNOWLEDGE_REFRESH_ON_START` est actif (il l'est dans la stack) : une tâche de fond lit l'état et, seulement quand une section est stale, missing ou orphan, lance la même reconstruction, qui apparaît alors sur cette page comme n'importe quelle exécution. Une table absente ou des sources absentes sont journalisées et ignorées.

## Contrôler l'index de connaissances

Un contrôle lit l'index face aux pages telles qu'elles sont, ne change rien, et échoue à la moindre ligne stale, missing ou orphan. Il existe sous deux formes :

| Forme | Comment |
|---|---|
| Console | Le contrôle "Knowledge index" de "Utilities" ([Utilitaires](/fr/console/utilities/)). |
| Make | `make knowledge-check` le lance dans le conteneur de l'API et sort avec un statut non nul quand l'index est périmé. |

Deux autres cibles appartiennent à l'index. `make knowledge-index` lance la même reconstruction que le bouton et l'enregistre comme une exécution, donc la console la montre comme dernière reconstruction. `make knowledge-eval` mesure le rappel à 5 sur un jeu de requêtes de référence, avec le cosinus seul, le texte intégral seul et les deux ensemble ; il ne fait que lire et n'appelle aucun modèle.

Source : `web/app/console/pipeline/knowledge/page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/knowledge.py`, `api/app/retrieval/knowledge.py`, `Makefile`, endpoints `POST /console/knowledge/run`, `GET /console/knowledge/run`, `GET /console/knowledge/status`
