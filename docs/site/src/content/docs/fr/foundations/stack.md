---
title: Stack et infrastructure
description: Une seule stack docker compose, un seul point d'entrée HTTP, une commande pour tout installer.
---

Toute la démonstration tourne sur un ordinateur portable, dans **une seule stack docker compose, sans profils** :
le produit (René) et l'entreprise simulée (Plane, Mailpit, stockage) démarrent ensemble. Le modèle de langage
local tourne à côté, sur un Mac mini dédié du réseau local.

## Vue d'ensemble

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: La stack en un coup d'œil
  accDescr: Le navigateur atteint chaque service par Traefik, seul point d'entrée HTTP, aux adresses http://*.localhost. Derrière lui : copilot-web (Next.js), copilot-api (FastAPI et LangGraph), Plane (backlog et Intake), Mailpit (e-mails) et la console silo (stockage S3). copilot-api utilise Postgres avec pgvector, le stockage S3 silo partagé avec Plane, le modèle local sur le Mac mini (un serveur compatible OpenAI) et l'API Mistral dans le cloud, derrière une pseudonymisation.
  browser[Navigateur<br/>http://*.localhost]
  traefik[Traefik<br/>seul point<br/>d'entrée HTTP]
  web[copilot-web<br/>Next.js]
  api[copilot-api<br/>FastAPI<br/>+ LangGraph]
  plane[Plane<br/>backlog, Intake]
  mailpit[Mailpit<br/>e-mails]
  console[Console silo<br/>stockage S3]
  postgres[Postgres<br/>+ pgvector]
  silo[silo S3<br/>partagé avec Plane]
  local[Modèle local<br/>Mac mini, serveur<br/>compatible OpenAI]
  mistral[API Mistral<br/>cloud, derrière<br/>pseudonymisation]
  browser --> traefik
  traefik --> web & api & plane & mailpit & console
  api --> postgres & silo & local & mistral
  class browser,traefik,postgres,silo,console src
  class web,api step
  class plane,mailpit,local,mistral ext
```

<figcaption>Une stack compose derrière un seul point d'entrée ; seul copilot-api parle aux données et aux modèles.</figcaption>
</figure>

## Les services

| Service | Rôle | Pourquoi ce choix |
|---|---|---|
| **Traefik** v3 | Seul point d'entrée HTTP, adresses lisibles en `*.localhost` | Pas de jonglage de ports entre sept interfaces ; l'interface et l'API partagent la même origine (pas de CORS) ; chaque route est déclarée à côté de son service |
| **Postgres 16 + pgvector** | Données du produit, embeddings, état des graphes LangGraph | Une seule base pour tout : le volume de données est petit, une base vectorielle dédiée serait disproportionnée |
| **copilot-api** | FastAPI (Python 3.12) + LangGraph : graphes de l'agent, connecteurs, calculs | Des graphes explicites donnent des étapes inspectables, la pause humaine persistée et le streaming |
| **copilot-web** | Next.js, TypeScript, Tailwind, shadcn/ui | L'interface du PO, en français |
| **Plane** v1.5.1 | L'outil de gestion de projet de Cadenza : backlog, file *Intake*, commentaires, webhooks | Un vrai outil open source avec une API : les stories atterrissent dans un vrai backlog. Il garde sa propre base Postgres 15 pour que ses migrations ne touchent jamais la nôtre |
| **Mailpit** | Le canal e-mail : serveur SMTP de test avec une API de lecture | Un vrai protocole, aucun compte externe |
| **silo** | Stockage compatible S3, partagé par Plane et René | Voir [Stockage](/fr/foundations/storage/) |

Chaque image est épinglée à une version précise et chaque service a un contrôle de santé.

## Les adresses locales

| Adresse | Service |
|---|---|
| `http://copilot.localhost` | René (interface ; `/api/*` mène à l'API) |
| `http://plane.localhost` | Plane |
| `http://mail.localhost` | Mailpit |
| `http://storage.localhost` | Console du stockage |
| `http://traefik.localhost` | Tableau de bord de Traefik |

Les navigateurs récents résolvent `*.localhost` vers la machine locale : aucune modification de fichier `hosts`.
Entre services, les appels passent par le réseau interne de Docker, jamais par Traefik.

## Une commande pour un relecteur

```bash
git clone <le dépôt> && cd thiga-po-copilot
make setup
```

`make setup` vérifie les prérequis (Docker, mémoire, port 80 libre), crée le fichier de configuration avec des
secrets générés, construit et démarre la stack, attend que chaque service soit sain, puis **configure Plane sans un
clic** : compte administrateur, espace de travail `cadenza`, clé d'API, webhook vers notre API, envoi des e-mails de
Plane vers Mailpit. La commande est idempotente : on peut la relancer à tout moment, elle ne duplique rien. Premier
lancement : une dizaine de minutes, surtout du téléchargement d'images.

D'autres commandes : `make status` (état de chaque service, sans jamais afficher un secret), `make test`,
`make lint`, `make down` (arrête en gardant les données).

## Intégration continue

À chaque push, GitHub Actions lance en parallèle **les mêmes cibles `make` qu'en local**, sans secret, sans base de
données ni modèle de langage : `make lint-api` et `make test` (ruff, mypy, tests unitaires et de graphes, hors
ligne), `make lint-web` (eslint, TypeScript), `make docs-lint` et `make cadenza-build` (les deux sites construits
puis passés au filtre de publication). Les évaluations appellent les vrais modèles : elles restent une porte de fin
de phase lancée en local (voir [Évaluations](/fr/foundations/evaluations/)).

## Santé du système

L'API distingue deux questions, avec deux adresses :

- **`/api/health/live`** : « le processus répond-il ? ». Réponse immédiate, aucune dépendance interrogée. C'est le
  contrôle de santé du conteneur : un Plane lent ou un Mac mini éteint ne doit jamais faire redémarrer l'API ni
  bloquer le démarrage de l'interface.
- **`/api/health`** : « le produit peut-il servir ? ». Sept vérifications lancées en parallèle, chacune coupée à
  3,5 s : base de données, stockage actif, Mailpit, Plane, modèle local, Mistral, rejeu. Chaque vérification
  donne un état (`ok`, `degraded`, `down` ou `disabled`), sa latence et un court détail en français, jamais un
  secret.

Trois dépendances sont **indispensables** : la base de données, le stockage actif et le fournisseur de modèle actif.
Si l'une d'elles est en panne, l'état global est `down` et l'API répond 503 (avec le même rapport détaillé). Mailpit,
Plane et les fournisseurs inactifs ne le sont pas : sans eux l'ingestion ou l'envoi vers Plane se dégradent, mais
l'application sert encore, d'où un état `degraded` et une réponse 200. Mistral apparaît `disabled` tant que la
pseudonymisation n'existe pas : c'est un choix, pas une panne, et il ne compte pas dans l'état global. Les mêmes
sondes alimentent la console développeur : un seul code pour les deux écrans.

## Mesures

- Les cinq premiers services du cœur de la stack tiennent dans environ 140 Mo de mémoire ; Plane est le plus lourd,
  d'où une recommandation de 16 Go alloués à Docker.
- Le streaming (Server-Sent Events) traverse Traefik sans mise en tampon : un événement par seconde reçu à
  +0,00 / 0,98 / 1,98 / 2,99 / 3,99 s.
- `make setup` sur une stack déjà chaude : 15 s.
- `/api/health` : 0,5 s quand tout répond ; 3,5 s avec le modèle local, le stockage et Mailpit rendus
  injoignables en même temps (adresses sans réponse).
