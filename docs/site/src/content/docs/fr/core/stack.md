---
title: "Stack"
description: "Les services sur lesquels tourne René, leurs images et adresses, et pourquoi chacun est là."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Services

<!-- to write: table: service, image and version, role, address -->

## Pourquoi chacun

<!-- to write: justification -->

## Notre code

<!-- to write: api, web, docs -->

## Hors de la stack

<!-- to write: model server, cloud API -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Tout tourne sur une seule machine, dans **une seule stack docker compose, sans profils** : René lui-même et
l'entreprise simulée pour laquelle il travaille (Plane, Mailpit, stockage objet) démarrent ensemble en une commande
([ADR-010](/fr/core/#lenvironnement-simulé)). Le modèle de langage est la seule pièce hors de la stack : il
tourne sur un serveur de modèles que nous hébergeons, ou derrière une API cloud (voir [Modèles](/fr/core/models/)).

#### Les services

| Service | Image (épinglée) | Rôle |
|---|---|---|
| `traefik` | Traefik v3.8 | Le seul point d'entrée HTTP : des noms `*.localhost`, des routes déclarées en labels sur chaque service ([ADR-013](/fr/core/#lenvironnement-simulé)) |
| `postgres` | pgvector 0.8.7 sur Postgres 16 | Les données de René, les vecteurs et les fils de graphe en pause, dans une seule base ([ADR-007](/fr/core/#les-données)) |
| `copilot-api` | construit depuis `api/` | FastAPI et LangGraph : les graphes, les connecteurs, les calculs |
| `copilot-web` | construit depuis `web/` | Next.js : les écrans du PO et la console développeur |
| `silo`, `silo-init` | `pgsty/silo` | Un stockage compatible S3, partagé avec Plane ; l'initialisation, lancée une fois, crée le bucket de René ([ADR-023](/fr/core/#le-stockage)) |
| `mailpit` | Mailpit v1.34 | Le canal e-mail : un serveur SMTP avec une API de lecture ([ADR-006](/fr/core/#lenvironnement-simulé)) |
| `plane-*` | Plane v1.5.1 | L'outil de backlog de Cadenza : work items, Intake, commentaires, webhooks ; avec son propre Postgres 15, Valkey et RabbitMQ, pour que ses migrations ne touchent jamais la base de René ([ADR-005](/fr/core/#lenvironnement-simulé)) |

Chaque image est épinglée sur une version précise et chaque service a un contrôle de santé. Traefik écoute sur le
port 80 de l'interface de bouclage seulement ; Postgres (5433) et SMTP (1025) sont publiés sur cette même interface
pour les outils de développement.

Le plan d'origine prévoyait aussi Prefect pour la planification et BookStack pour le wiki. Aucun des deux ne fait
partie de la stack aujourd'hui : le wiki de Cadenza est un site statique du dépôt, que René interroge par son
[index de connaissances](/fr/core/data/#lindex-de-connaissances).

#### Qui parle à qui

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Qui parle à qui
  accDescr: Le navigateur atteint chaque service par Traefik, aux adresses http://*.localhost : copilot-web, copilot-api, Plane et Mailpit. Seul copilot-api parle à Postgres avec pgvector, au stockage S3 silo partagé avec Plane, au serveur de modèles auto-hébergé pour la conversation et les embeddings, et à l'API cloud de Mistral, qui reste verrouillée tant que les données personnelles ne peuvent pas être pseudonymisées.
  browser[Navigateur<br/>http://*.localhost]
  traefik[Traefik<br/>point d'entrée unique]
  web[copilot-web<br/>Next.js]
  api[copilot-api<br/>FastAPI + LangGraph]
  plane[Plane<br/>backlog, Intake]
  mailpit[Mailpit<br/>e-mail]
  postgres[Postgres<br/>+ pgvector]
  silo[silo S3<br/>partagé avec Plane]
  server[Serveur de modèles<br/>auto-hébergé, conversation<br/>et embeddings]
  mistral[API Mistral<br/>cloud, verrouillée]
  browser --> traefik
  traefik --> web & api & plane & mailpit
  api --> postgres & silo & server & mistral
  api --> plane & mailpit
  class browser,traefik,postgres,silo src
  class web,api step
  class plane,mailpit,server,mistral ext
```

<figcaption>Un seul point d'entrée pour le navigateur ; seul copilot-api parle aux données, aux outils et aux modèles.</figcaption>
</figure>

| Adresse | Service |
|---|---|
| `http://copilot.localhost` | Les écrans de René ; `/api/*` mène à l'API, `/console` à la console développeur |
| `http://plane.localhost` | Plane |
| `http://mail.localhost` | Mailpit |
| `http://storage.localhost` | La console du stockage (l'API S3 reste interne) |
| `http://traefik.localhost` | Le tableau de bord de Traefik |

Les écrans et l'API partagent une même origine : aucun CORS à configurer. Entre services, les appels passent par le
réseau interne de Docker, jamais par Traefik. Les événements envoyés par le serveur (les traces des passages en
direct, la conversation) traversent Traefik sans mise en tampon.

#### Avec quoi René est construit

| Partie | Bibliothèques | Pourquoi |
|---|---|---|
| API | Python 3.12 avec `uv`, FastAPI, LangGraph avec son checkpointer Postgres, le cœur de LangChain avec `langchain-openai` et `langchain-mistralai` | Des graphes explicites donnent des étapes inspectables, une pause persistée pour le PO et le streaming ([ADR-001](/fr/core/#lagent)) |
| Données | SQLAlchemy 2, Alembic, psycopg 3, pgvector | Une seule base pour les lignes, les vecteurs et l'état des graphes |
| Clients | `httpx` (Plane, Mailpit, serveur de modèles), `boto3` (S3), `fastembed` (embeddings dans le processus, le repli) | Des clients minces et typés, voir [Connecteurs](/fr/core/connectors/) |
| Web | Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, shadcn/ui, TanStack Query 5, Recharts 3 ; pnpm | Les écrans du PO, en français par défaut, en anglais avec un sélecteur ([ADR-025](/fr/core/#la-confiance-et-la-démo)) |
| Qualité | pytest, respx, ruff, mypy (strict), eslint, tsc | Voir [Tests et évaluations](/fr/core/quality/) |
| Ce site | Astro Starlight, servi par Cloudflare | Bilingue, l'anglais fait référence ([ADR-036](/fr/core/#la-confiance-et-la-démo)) |

#### Le lancer

Prérequis : Docker avec au moins 12 Go de mémoire (16 Go recommandés : Plane est la partie lourde), `uv`, `openssl`,
et le port 80 libre. Puis, une fois après le clonage :

```bash
make setup
```

`make setup` vérifie les prérequis, crée `.env` avec des secrets générés (sans jamais écraser une valeur), construit et
démarre la stack, attend que chaque service soit en bonne santé, applique les migrations, télécharge le modèle
d'embeddings de repli, configure Plane sans un clic (administrateur, espace de travail, clé d'API, webhook, e-mails vers
Mailpit) et affiche l'état. La commande est idempotente : on peut la relancer à tout moment.

| Commande | Ce qu'elle fait |
|---|---|
| `make env` | Crée `.env` et génère ses secrets |
| `make up` / `make down` | Construit et démarre la stack / l'arrête, données conservées |
| `make status` | La santé de chaque service, les adresses, les clés de `.env` renseignées (jamais leurs valeurs) |
| `make migrate` | Les migrations Alembic, plus les tables de checkpoint de LangGraph |
| `make seed` | Charge le jeu de données fictif de Cadenza dans la table des comptes, le stockage, Mailpit et Plane |
| `make ingest` | Lance le graphe de collecte : les quatre canaux vers la table `feedback` |
| `make analysis` | Lance le graphe d'analyse (le même passage que l'action Analysis de la console) |
| `make test` | Les tests unitaires et de graphes, hors ligne |
| `make lint` | ruff, mypy, eslint, tsc et le contrôle de la documentation |
| `make studio` | LangGraph Studio sur les graphes réels, en local, traçage coupé ([ADR-033](/fr/core/#lagent)) |
| `make demo-bake` / `make demo-reset` | Fige l'état de démo de référence / le restaure |

`make help` liste toutes les cibles, par section. La console développeur lance la plupart d'entre elles depuis des
boutons : voir [Console](/fr/console/).

#### Santé

L'API répond à deux questions, à deux adresses. `/api/health/live` dit si le processus répond : il ne vérifie rien
d'extérieur, pour qu'un Plane lent ou un serveur de modèles injoignable ne marque jamais le conteneur comme malade.
`/api/health` dit si le produit peut servir : une vérification par dépendance, lancées en parallèle et bornées chacune
dans le temps. La base, le stockage actif et le fournisseur de modèle actif sont requis (503 si l'un tombe) ; Mailpit,
Plane et les fournisseurs inactifs ne font que dégrader la réponse (200, `degraded`). Les détails sont de courts textes
en français pour les écrans, jamais un secret ni un nom d'hôte.
