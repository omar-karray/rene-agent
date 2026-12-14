---
title: "Commandes"
description: "Les cibles make du dépôt, regroupées selon leur rôle."
sidebar:
  order: 30
---

Cette page liste les cibles `make` qu'un développeur utilise, regroupées par usage. `make help` affiche la même liste avec ses propres titres de section. Les cibles qui indiquent « dans `copilot-api` » s'exécutent dans le conteneur de l'API, donc la stack doit être démarrée.

## Installation

| Cible | Ce qu'elle fait |
|---|---|
| `make setup` | Exécute tout en une fois, de façon idempotente : prérequis, `.env`, la stack, l'attente de santé, les migrations, le modèle d'embeddings, la configuration de Plane et un rapport d'état |
| `make prereqs` | Vérifie Docker, `uv`, `openssl`, la mémoire de Docker et le port 80 |
| `make env` | Crée `.env` à partir de `.env.example` et génère les secrets ; il n'écrase jamais une valeur |
| `make bootstrap` | Configure la stack démarrée : administrateur Plane, workspace, clé d'API, webhook et SMTP |
| `make wait` | Bloque jusqu'à ce que chaque service soit sain (`WAIT_TIMEOUT`, 900 secondes par défaut) |
| `make status` | Affiche la santé de chaque service, les URL et les clés de `.env` renseignées, jamais leurs valeurs ; `make doctor` en est un alias |
| `make console` | Ouvre la console développeur |

## Connexion et clés

| Cible | Ce qu'elle fait |
|---|---|
| `make user-add ACCOUNT=<username> GROUP=admins\|reviewers [NAME="…"] [EMAIL=…]` | Crée un compte de connexion |
| `make user-passwd ACCOUNT=<username>` | Fixe un nouveau mot de passe, demandé deux fois ; les sessions du compte se terminent |
| `make user-unlock ACCOUNT=<username>` | Lève le verrou de connexion d'un compte en effaçant ses échecs récents |
| `make users` | Liste les comptes de connexion, sans mot de passe ni hachage |
| `make secrets-rotate` | Crée une nouvelle `SECRETS_KEY`, re-scelle chaque clé de fournisseur de la console, écrit `.env` et redémarre l'API |

Voir [Connexion, sessions et rôles](/fr/core/sign-in/).

## Stack

| Cible | Ce qu'elle fait |
|---|---|
| `make up` | Construit et démarre toute la stack (`docker compose up -d --build`) |
| `make down` | Arrête la stack et garde ses données |
| `make restart S=copilot-api` | Redémarre un service, ou tous sans `S` |
| `make ps` | Affiche l'état de compose |
| `make logs S=copilot-api` | Suit les logs d'un service |
| `make build` | Construit les images de René |
| `make plane-password` | Définit de façon interactive le mot de passe administrateur de Plane |

## Données

| Cible | Ce qu'elle fait |
|---|---|
| `make migrate` | Applique les migrations Alembic et les tables de points de contrôle de LangGraph, puis crée les deux comptes de connexion nommés dans `.env` quand ils manquent ; idempotent, à lancer après chaque pull |
| `make seed` | Charge le jeu de données Cadenza dans la table des comptes, le stockage, Mailpit et Plane ; idempotent (`make seed T=plane` charge une seule cible) |
| `make ingest` | Exécute le graphe d'ingestion : les quatre canaux vers la table `feedback` |
| `make analysis` | Exécute le graphe `analyze` en entier ; `LIMIT=20`, `IDS=…` et `AGAIN=1` le restreignent ou le répètent |
| `make analysis-read` | Exécute seule l'étape de lecture, avec les mêmes options |
| `make analysis-ground` | Exécute seule l'étape d'ancrage, avec les mêmes options |
| `make reanalyze` | Efface ce que René a dérivé (thèmes, demandes, scores, stories et ses items Plane) et garde les retours clients ; `SCOPE=grouping` ou `reading` |
| `make embeddings-pull` | Télécharge une fois le modèle d'embeddings en processus dans le volume `copilot-models` |
| `make embeddings-reembed` | Recalcule chaque vecteur avec l'embedder configuré, dans une exécution enregistrée |
| `make embeddings-parity` | Compare les deux moteurs d'embeddings sur un échantillon fixe |
| `make knowledge-index` | Indexe le wiki et les sections du site de docs pour la recherche de René |
| `make knowledge-check` | Compare l'index aux pages : lignes périmées, manquantes et orphelines (code de sortie non nul si périmées) |
| `make studio` | Ouvre LangGraph Studio sur les graphes actifs, en local, avec le traçage désactivé |

## Tests et lint

| Cible | Ce qu'elle fait |
|---|---|
| `make test` | Exécute les tests unitaires et de graphes, hors ligne (`pytest -n auto` dans `api/` : un worker par cœur) |
| `make lint` | Exécute `lint-api`, `lint-web`, le lint des docs et la construction du wiki Cadenza |
| `make lint-api` | Exécute ruff (contrôle et format) et mypy en mode strict sur l'API et les exécuteurs d'évaluation |
| `make lint-web` | Exécute eslint et la vérification TypeScript |
| `make db-check` | Vérifie que le schéma est à la tête et synchronisé, une insertion de vecteur et une requête de plus proche voisin, et un aller-retour de point de contrôle |
| `make llm-check` | Vérifie chaque fournisseur et fait un vrai appel structuré sur le fournisseur actif |
| `make storage-check` | Vérifie les deux backends de stockage par un aller-retour put, get, list et delete |
| `make connectors-check` | Exécute une passe en lecture seule des clients Plane et Mailpit |
| `make pii-check` | Analyse chaque appel Mistral du registre des appels pour y chercher noms, e-mails, numéros de téléphone et URL (0 attendu) |
| `make e2e STAGE=prepare\|run\|check\|restore` | Exécute toute la chaîne depuis un état amorcé et jamais analysé, et la vérifie par rapport aux étiquettes |

## Évaluations

| Cible | Ce qu'elle fait |
|---|---|
| `make eval PROVIDER=local\|mistral` | Note l'étape de lecture sur le jeu de référence ; `CASES=1` note les cas à plusieurs besoins, lus puis ancrés |
| `make eval-grounding` | Note la recherche d'ancrage sur des paires de référence, avec les seuls embeddings |
| `make eval-analysis` | Note les thèmes enregistrés par rapport aux familles de référence, sans appel au modèle |
| `make sweep-themes` | Balaie `THEME_DISTANCE` sur les centroïdes de demandes stockés, sans appel au modèle |
| `make eval-match VARIANT=shortlist\|v1\|v2` | Note l'appariement au backlog sur les données vivantes : la présélection par le code (sans appel), ou le juge modèle |
| `make eval-intent PROVIDER=local\|mistral [REPEAT=3] [LIMIT=n]` | Note la lecture d'intention de René, le routeur, sur ses messages étiquetés |
| `make eval-phrasing PROVIDER=local\|mistral [REPEAT=3] [LIMIT=n]` | Note la même lecture sur le style de saisie de la PO |
| `make eval-import` | Charge dans l'historique de la console les exécutions d'évaluation d'étapes gardées auparavant, une seule fois ; idempotent, et liste ce qu'il ne sait pas faire correspondre |
| `make eval-prioritization PROVIDER=… KIND=assess\|moscow\|explain` | Note les étapes modèle de la priorisation |
| `make eval-stories PROVIDER=… KIND=draft\|critic\|estimate` | Note les étapes modèle des stories |
| `make eval-assistant SET=… MODELS=local,mistral` | Pose un jeu de questions à René, une session par modèle, et note les réponses par couche ; `LIMIT`, `REPEAT`, `MODE`, `WRITES=1` et `STRICT=1` restreignent ou changent l'exécution |
| `make eval-assistant SESSION=<id> ONLY=not_pass` | Repose, dans une session existante, les tours choisis (un préréglage ou `"q01 q05"`) |
| `make bench-resolve [SOURCE=golden\|golden:ranking\|questions\|focus\|writes]` | Résout les jeux de questions rédigés par la responsable sur les données du jour, sans appel au modèle |
| `make eval-baseline` | Donne à un agent libre le même travail qu'au workflow, pour comparer |
| `make knowledge-eval` | Mesure le rappel de la recherche dans la connaissance sur des requêtes de référence, sans appel au modèle |

Voir [Qualité et évaluations](/fr/core/quality/) pour ce que mesure chaque évaluation.

## Livraison et serveur

| Cible | Ce qu'elle fait |
|---|---|
| `make release RENE_REGISTRY=<registre> HOST=<alias-ssh> [STEP=images\|ship\|all\|load\|offline]` | Construit les images de René (linux/arm64), les pousse et déploie le commit courant sur un serveur |
| `make auth-activity HOST=<alias-ssh> [DAYS=7] [WHO=<user>] [LIMIT=50]` | Montre qui s'est connecté à un serveur, quand, et les échecs, lus en SSH dans `auth_attempt` ; en lecture seule |
| `make auth-activity-help` | Dit ce que montre `auth-activity`, ses options et des exemples |
| `make help` | Liste les cibles par section |

## État de démonstration

| Cible | Ce qu'elle fait |
|---|---|
| `make demo-bake` | Prend un instantané de la stack démarrée comme état de démo de référence : les deux bases, Mailpit, le stockage et `DEMO_NOW` |
| `make demo-reset` | Restaure l'état de référence en moins de trois minutes, puis affiche l'heure et un résumé de santé ; `FORCE=1` ne saute que la vérification d'une exécution en cours |
| `make clean` | Supprime les caches et les sorties de build ; garde l'environnement, `.env` et toutes les données |
| `make nuke` | Arrête la stack et supprime tous les volumes de données, après une confirmation saisie |

## Documentation

| Cible | Ce qu'elle fait |
|---|---|
| `make docs` | Lance le serveur de développement du site de docs sur le port 4321 |
| `make docs-build` | Construit le site statique dans `docs/site/dist`, puis exécute le lint des docs |
| `make docs-lint` | Construit à neuf et analyse les sources et la sortie à la recherche de secrets, d'adresses privées, de vrais e-mails et du style des diagrammes |
| `make docs-deploy` | Construit, vérifie et déploie le site depuis la machine locale |
| `make method-docs` | Écrit la page de référence de méthode générée, dans les deux langues, à partir des règles du code |
| `make cadenza`, `make cadenza-build`, `make cadenza-deploy` | Servent, construisent et publient le wiki Cadenza |

## À lire aussi

- [Stack](/fr/core/stack/) : les services que ces cibles démarrent et vérifient.
- [Le monde de démo](/fr/core/demo-world/) : ce que gèrent `seed`, `demo-bake` et `demo-reset`.
- [Ce site](/fr/core/docs-site/) : ce que font les cibles de documentation.
