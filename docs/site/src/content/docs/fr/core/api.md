---
title: "API"
description: "La page OpenAPI de l'API et les routes de chaque package."
sidebar:
  order: 170
---

Cette page dit où trouver la liste complète des routes de l'API et comment elles sont groupées dans le code. Elle s'adresse aux développeurs. L'API est une application FastAPI qui sert l'application web, la console développeur et l'assistant. La liste des routes est générée à partir du code : elle fait référence pour les paramètres et la forme des réponses ; cette page ne fait que cartographier les groupes.

## La page OpenAPI

FastAPI publie la description de l'API à `/openapi.json` et une page interactive à `/docs`. Dans la stack, l'API se trouve derrière le préfixe `/api` de l'hôte web, que le reverse proxy retire avant que la requête atteigne l'application : la page est donc à `/api/docs` et la description à `/api/openapi.json`. La page liste chaque route avec ses paramètres, son modèle de réponse et un formulaire d'essai ; les modèles sont des classes Pydantic, si bien que les mêmes définitions valident les requêtes, façonnent les réponses et génèrent cette description.

Chaque requête nomme sa personne : l'en-tête `Remote-User` que pose la porte, ou `local` quand la porte est levée. Le fil d'activité y puise qui a fait quoi. `GET /me` renvoie cette personne telle que le menu du compte la montre : `username`, `name`, `email`, `groups`, `gated` et `can_act` (si elle peut agir dans la console). Les en-têtes de la porte sont lus dans la requête brute et ne figurent pas dans la description OpenAPI ; un en-tête envoyé deux fois est refusé (400). Le proxy inverse supprime tout en-tête de ce nom envoyé par un client avant que la porte pose les siens. Voir [Connexion, sessions et rôles](/fr/core/sign-in/).

Deux gardes s'appliquent à toute l'application. La **garde des écritures** refuse une écriture (POST, PUT, PATCH, DELETE) sans personne connectée (403 `session_required`) ou qui ne vient pas des pages de René (403 `origin`). La **garde de la console** (`require_admin_to_write`) laisse toute personne connectée lire les routes de la console mais ne laisse écrire qu'un administrateur ; les lancements de runs (`POST /analysis/run`, `POST /ingest/run`), `PUT /storage/active` et `POST /simulate/inject` sont aussi réservés aux administrateurs.

## Routes par package

Chaque groupe de routes vit dans son package de domaine sous `api/app/`. Le routeur est déclaré à côté du code qui le sert, et `main.py` se contente de les inclure.

| Préfixe | Package | Lit ou écrit |
|---|---|---|
| `/health`, `/health/live`, `/health/llm`, `/health/storage`, `/system/overview`, `/system/links` | `platform` | Lectures ; `GET /health/live` dit seulement que le processus répond ; `PUT /storage/active` change le backend de stockage (administrateurs) |
| `/auth/*`, `/me` | `auth`, `activity` | La porte : `POST /auth/sign-in`, `POST /auth/sign-out`, `GET /auth/session`, `GET /auth/forward` ; la personne connectée |
| `/live/work`, `/live/stream` | `live` | René en direct : l'instantané du journal de travail et son flux d'évènements (voir [René en direct](/fr/core/live/)) |
| `/feedback`, `/feedback/{id}`, `/feed`, `/feed/counts`, `/feed/seen`, `/insights/summary`, `/home/since`, `/triage`, `/themes`, `/themes/{id}`, `/requests`, `/requests/{id}`, `/requests/{id}/evidence` | `screens` | Lectures, construites par le code pour les écrans de l'application web ; `PUT /feed/seen` enregistre ce que la PO a ouvert ; `POST /digest/send` envoie le digest hebdomadaire |
| `/flux/sample/*` | `seedgen` | Le retour client de test de Flux : `GET /flux/sample/options`, `/draw`, `/preview`, `GET`, `POST` et `DELETE /flux/sample`, `POST /flux/sample/write` et `/send` |
| `/strategy`, `/prioritize`, `/prioritize/preview`, `/prioritize/run`, `/prioritize/explain/{id}` | `prioritization` | Le plan et le scénario « et si » sont du code ; le run et l'explication démarrent un graphe |
| `/backlog`, `/webhooks/plane`, `/debug/webhooks` | `backlog` | Lit la vue du backlog Plane ; reçoit les webhooks signés de Plane et montre les derniers |
| `/ingest/run` | `ingest` | `POST` démarre le graphe d'ingestion, `GET` lit son état |
| `/analysis/run`, `/analysis/guided/*`, `/runs/{id}/trace` | `analysis` | `GET` et `POST /analysis/run` ; l'analyse guidée (`GET /analysis/guided`, `POST` sur `start`, `resume` et `decision`) ; la carte des routes du panneau (`GET /analysis/routes/{feedback_id}` : la route du code pour chaque besoin d'un retour, sans appel au modèle, rien d'écrit) ; la trace d'un run |
| `/stories`, `/stories/draft`, `/stories/{id}`, `/stories/{id}/resume`, `/stories/{id}/push`, `/stories/{id}/restore`, `/stories/batch`, `/stories/batch/{run_id}` | `stories` | Rédige (avec `another: true` pour un brouillon de plus), liste, reprend (la décision de la PO : approuver, laisser de côté, reprendre, régénérer, modifier), envoie, supprime en douceur (`DELETE`) et restaure les stories ; le lot de brouillons |
| `/bugs/sheets/*` | `bugs` | Fiches de bug : voir [Fiches de bug](/fr/core/bugs/) |
| `/changes`, `/changes/preview`, `/changes/{id}/undo`, `/changes/fate`, `/proposals/{id}`, `/proposals/{id}/decision` | `changes` | Les opérations de la PO, avec aperçu et annulation, et les décisions sur les propositions de René. Un renommage est une opération : `POST /changes` avec `{operation: "rename", …}` |
| `/assistant/*` | `assistant`, `screens` | Fils (listés, renommés, supprimés, par personne), messages, flux d'évènements d'un tour, `DELETE …/turn`, le sujet du fil (`GET` et `PUT …/focus`), la skill chargée (`POST` et `DELETE …/skill`), `GET /assistant/skills`, références (`GET /assistant/refs`) et le sélecteur `@` |
| `/knowledge/chunks/{id}` | `retrieval` | Lit une section indexée pour une pastille de citation |
| `/simulate`, `/simulate/inject` | `simulator` | Ajoute des retours simulés aux sources, pour les démos (injection : administrateurs) |
| `/activity/stream` | `activity` | Le flux en direct de qui fait quoi, et de ce qu'entend le chat ouvert |
| `/console/llm/*`, `/console/providers`, `/console/models` | `console`, `kit` | Fournisseurs (liste, ajout, modification, retrait, clé, test de connexion), le catalogue de modèles (ajout, modification, vérification), `GET /console/llm/needs`, `/quirks`, `/model-file` ; le modèle par graphe |
| `/console/*` | `console` and the developer packages | La console développeur : graphes, runs, prompts, prompts système, évaluations, sessions et résultats du banc d'essai, jeux de questions, génération, connaissances, contrôles, données de départ et réinitialisation |

Les routes de la console forment le plus grand groupe. Elles s'adressent aux opérateurs et aux développeurs, pas aux écrans du produit, et sont documentées dans les pages console de ce site.

Deux conventions valent pour tous les groupes. Une route qui démarre un graphe répond avec l'identifiant du run et l'état du graphe, et le run peut être suivi dans la trace. Une route qui modifie les données de la PO passe par le service de changements : elle peut donc être prévisualisée et annulée (voir [Changements](/fr/core/changes/)).

## À lire aussi

- [Graphes](/fr/core/graphs/) : les runs que ces routes démarrent et comment un run est enregistré.
- [Changements](/fr/core/changes/) : le chemin d'écriture des modifications de la PO.
- [L'assistant](/fr/core/assistant/) : les fils et le flux d'événements derrière `/assistant/*`.
- [Stack](/fr/core/stack/) : le proxy et les services autour de l'API.
