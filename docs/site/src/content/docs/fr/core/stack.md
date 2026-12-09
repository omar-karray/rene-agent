---
title: "Stack"
description: "Les services sur lesquels tourne René, leurs images et adresses, et pourquoi chacun est là."
sidebar:
  order: 20
---

Cette page liste chaque service de la stack docker compose, le code que René y ajoute, et les deux éléments qui tournent en dehors : le serveur de modèles et l'API Mistral. Elle s'adresse aux développeurs qui exploitent ou étendent la stack. Tout tourne sur une seule machine, dans une seule stack compose sans profils : `make up` démarre René, Plane et chaque service de support ensemble, et chaque tag d'image est épinglé.

## Services

| Service | Image et version | Rôle | Adresse |
|---|---|---|---|
| `traefik` | Traefik 3.8 | Le seul point d'entrée HTTP ; les routes sont déclarées en labels sur chaque service | `http://traefik.localhost` (tableau de bord) |
| `postgres` | `pgvector/pgvector` 0.8.7 sur Postgres 16 | Les lignes de René, les vecteurs et les fils de graphes en pause, dans une seule base | port 5433 de la boucle locale pour les outils de développement |
| `mailpit` | Mailpit 1.34 | La boîte de support : un serveur SMTP avec une API de lecture ; reçoit aussi le courrier propre de Plane | `http://mail.localhost`, SMTP sur le port 1025 de la boucle locale |
| `silo`, `silo-init` | `pgsty/silo` (API S3) | Stockage objet partagé avec Plane ; `silo-init`, à exécution unique, crée le bucket de René | `http://storage.localhost` (console seulement) |
| `copilot-api` | construit depuis `api/` (Python 3.12) | FastAPI et LangGraph : les graphes, les connecteurs, tous les calculs | `http://copilot.localhost/api/` |
| `copilot-web` | construit depuis `web/` (Next.js) | Les écrans de la PO et la console développeur | `http://copilot.localhost` |
| `plane-*` | Plane 1.5.1 | L'outil de backlog de Cadenza : work items, Intake, commentaires, webhooks | `http://plane.localhost` |
| `plane-db`, `plane-redis`, `plane-mq` | Postgres 15, Valkey 7.2, RabbitMQ 3.13 | La base, le cache et la file de tâches propres à Plane | réseau interne seulement |

Plusieurs services forment Plane : `plane-web`, `plane-space`, `plane-admin`, `plane-live`, `plane-api`, `plane-worker`, `plane-beat`, `plane-migrator` (à exécution unique) et `plane-proxy`, vers lequel Traefik route `plane.localhost`.

Traefik n'écoute que sur le port 80 de l'interface de boucle locale. L'API S3 de silo reste sur le réseau interne ; seule sa console est routée. Chaque service de longue durée a un contrôle de santé, et `copilot-api` attend Postgres, Mailpit et le bucket avant de démarrer.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Qui parle à qui
  accDescr: Le navigateur atteint copilot-web, copilot-api, Plane et Mailpit à travers Traefik. Seul copilot-api parle à Postgres avec pgvector, au stockage S3 silo partagé avec Plane, à Plane et Mailpit, au serveur de modèles auto-hébergé et à l'API cloud Mistral.
  browser[Navigateur]
  traefik[Traefik<br/>point d'entrée unique]
  web[copilot-web]
  api[copilot-api]
  db[Postgres + pgvector]
  silo[silo S3<br/>partagé avec Plane]
  plane[Plane]
  mailpit[Mailpit]
  server[Serveur de modèles<br/>auto-hébergé]
  mistral[API Mistral]
  browser --> traefik
  traefik --> web
  traefik --> api
  traefik --> plane
  traefik --> mailpit
  api --> db
  api --> silo
  api --> plane
  api --> mailpit
  api -.-> server
  api -.-> mistral
  class browser,traefik,db,silo src
  class web,api step
  class plane,mailpit,server,mistral ext
```

<figcaption>Un seul point d'entrée pour le navigateur ; seul copilot-api parle aux données, aux outils et aux modèles.</figcaption>
</figure>

Les écrans et l'API partagent une seule origine (`copilot.localhost`, avec `/api` envoyé vers l'API et le préfixe retiré) : aucune configuration CORS n'existe. Entre services, les appels passent par le réseau interne de Docker et jamais par Traefik. Les événements envoyés par le serveur (traces d'exécution en direct, discussion) traversent Traefik sans mise en tampon.

## Pourquoi chacun

- **Traefik** est la porte d'entrée unique. Un service s'y inscrit par des labels : en ajouter un ne modifie donc jamais un fichier central de proxy, et chaque nom d'hôte est un nom `*.localhost` qui n'a pas besoin de DNS.
- **Postgres avec pgvector** contient les lignes, les vecteurs et l'état des graphes dans une seule base. À quelques milliers de lignes, une base vectorielle séparée ajouterait un service sans ajouter de capacité, et une seule transaction peut écrire une demande, sa preuve et son vecteur ensemble.
- **Mailpit** est le canal e-mail : il reçoit les mails des clients et le digest hebdomadaire, et les expose par une API HTTP, si bien que la stack n'a aucune dépendance externe de messagerie.
- **silo** fournit une API S3 dont Plane a de toute façon besoin. René utilise le même service à travers une interface `Storage` avec un backend `s3` et un backend `local` : un autre point d'accès S3 est un changement de configuration.
- **Plane** est le backlog que la PO utilise déjà. Ses migrations et ses files restent dans ses propres Postgres 15, Valkey et RabbitMQ, et ne touchent donc jamais la base de René.
- **copilot-api** et **copilot-web** sont séparés pour que l'API puisse exécuter des graphes et de longs appels de modèle indépendamment du rendu des pages.

## Notre code

| Partie | Construite avec |
|---|---|
| `api/` | Python 3.12 avec `uv` ; FastAPI ; LangGraph avec son checkpointer Postgres ; LangChain core avec `langchain-openai` (le serveur auto-hébergé) et `langchain-mistralai` ; SQLAlchemy 2 avec Alembic et psycopg 3 ; pgvector ; `httpx` pour Plane, Mailpit et le serveur de modèles ; `boto3` pour S3 ; `fastembed` pour les embeddings en processus ; pytest, respx, ruff et mypy en mode strict |
| `web/` | Next.js 16 (App Router), React 19, TypeScript, Tailwind 4, shadcn/ui, TanStack Query 5, Recharts 3 ; pnpm |
| `docs/site/` | Astro Starlight, bilingue, construit en fichiers statiques et servi par un Worker Cloudflare ; voir [Ce site](/fr/core/docs-site/) |
| `seed/site/` | Le wiki de Cadenza : un site Astro Starlight construit depuis `seed/docs/` ; voir [Le monde de démo](/fr/core/demo-world/) |

L'API répond à deux questions de santé. `GET /health/live` dit si le processus répond et ne vérifie rien d'externe : un Plane lent ou un serveur de modèles injoignable ne rend donc jamais le conteneur non sain. `GET /health` dit si le produit peut servir : un contrôle par dépendance, exécuté en parallèle, chacun borné dans le temps. La base de données, le backend de stockage actif et le fournisseur de modèle actif sont obligatoires (un échec répond 503) ; Mailpit, Plane et les fournisseurs inactifs ne font que dégrader la réponse (200 avec un statut `degraded`). Les détails sont de courts textes, jamais un secret ni un nom d'hôte.

Faire tourner la stack demande Docker avec au moins 12 Go de mémoire (16 Go recommandés, Plane étant la partie lourde), `uv`, `openssl` et un port 80 libre. `make setup` vérifie ces points, puis construit, démarre et configure la stack ; voir [Commandes](/fr/core/commands/).

## Hors de la stack

Deux systèmes répondent aux appels de modèles de langage et ne font pas partie de la stack compose :

- **Le serveur de modèles** est un serveur auto-hébergé compatible OpenAI : LM Studio sur un Mac mini dans la démo. Il sert le modèle de discussion et, par défaut, le modèle d'embeddings. Le changer revient à changer une URL et un identifiant de modèle dans les réglages.
- **L'API Mistral** est le fournisseur cloud. Elle ne reçoit que du texte masqué ; voir [Confidentialité](/fr/core/privacy/).

Voir [Modèles et fournisseurs](/fr/core/models/) pour la façon dont un graphe choisit entre eux.

## À lire aussi

- [Commandes](/fr/core/commands/) : les cibles `make` qui démarrent, vérifient et réinitialisent la stack.
- [Connecteurs](/fr/core/connectors/) : les clients typés pour Plane, Mailpit et le stockage.
- [Données](/fr/core/data/) : ce que contiennent Postgres et le bucket.
