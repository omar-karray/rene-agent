---
title: Stack et infrastructure
description: Une seule stack docker compose, un seul point d'entrée HTTP, une commande pour tout installer.
---

Toute la démonstration tourne sur un ordinateur portable, dans **une seule stack docker compose, sans profils** :
le produit (PO Copilot) et l'entreprise simulée (Plane, Mailpit, stockage) démarrent ensemble. Le modèle de langage
local tourne à côté, sur un Mac mini dédié du réseau local.

## Vue d'ensemble

```
                       navigateur
                           │  http://*.localhost
                           ▼
                 ┌───────────────────┐
                 │      Traefik      │  seul point d'entrée HTTP
                 └─────────┬─────────┘
       ┌──────────────┬────┴─────────┬───────────────┬────────────────┐
       ▼              ▼              ▼               ▼                ▼
  copilot-web    copilot-api      Plane          Mailpit        console silo
   (Next.js)    (FastAPI +      (backlog,      (e-mails)       (stockage S3)
                 LangGraph)      Intake)
                     │
     ┌───────────────┼──────────────────┬───────────────────┐
     ▼               ▼                  ▼                   ▼
  Postgres       silo (S3)        modèle local         API Mistral
 + pgvector    partagé avec      (Mac mini, serveur     (cloud, derrière
               Plane             compatible OpenAI)     pseudonymisation)
```

## Les services

| Service | Rôle | Pourquoi ce choix |
|---|---|---|
| **Traefik** v3 | Seul point d'entrée HTTP, adresses lisibles en `*.localhost` | Pas de jonglage de ports entre sept interfaces ; l'interface et l'API partagent la même origine (pas de CORS) ; chaque route est déclarée à côté de son service |
| **Postgres 16 + pgvector** | Données du produit, embeddings, état des graphes LangGraph | Une seule base pour tout : le volume de données est petit, une base vectorielle dédiée serait disproportionnée |
| **copilot-api** | FastAPI (Python 3.12) + LangGraph : graphes de l'agent, connecteurs, calculs | Des graphes explicites donnent des étapes inspectables, la pause humaine persistée et le streaming |
| **copilot-web** | Next.js, TypeScript, Tailwind, shadcn/ui | L'interface du PO, en français |
| **Plane** v1.5.1 | L'outil de gestion de projet de Cadenza : backlog, file *Intake*, commentaires, webhooks | Un vrai outil open source avec une API : les stories atterrissent dans un vrai backlog. Il garde sa propre base Postgres 15 pour que ses migrations ne touchent jamais la nôtre |
| **Mailpit** | Le canal e-mail : serveur SMTP de test avec une API de lecture | Un vrai protocole, aucun compte externe |
| **silo** | Stockage compatible S3, partagé par Plane et PO Copilot | Voir [Stockage](/fondations/stockage/) |

Chaque image est épinglée à une version précise et chaque service a un contrôle de santé.

## Les adresses locales

| Adresse | Service |
|---|---|
| `http://copilot.localhost` | PO Copilot (interface ; `/api/*` mène à l'API) |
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

## Mesures

- Les cinq premiers services du cœur de la stack tiennent dans environ 140 Mo de mémoire ; Plane est le plus lourd,
  d'où une recommandation de 16 Go alloués à Docker.
- Le streaming (Server-Sent Events) traverse Traefik sans mise en tampon : un événement par seconde reçu à
  +0,00 / 0,98 / 1,98 / 2,99 / 3,99 s.
- `make setup` sur une stack déjà chaude : 15 s.
