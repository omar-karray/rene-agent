---
title: Architecture
description: Ce que montre la page Architecture de la console, comment lire l'état de chaque service et où les graphes sont dessinés.
sidebar:
  order: 20
---

"Architecture" est la page d'accueil de la console, à l'adresse `/console`. Elle liste chaque service de la stack sous forme de carte avec un statut en direct : l'opérateur voit d'un coup d'œil si la stack est en bonne santé et quel modèle est le défaut de l'environnement. Elle ne fait que lire : aucun bouton n'y écrit de donnée.

<!-- screen: console-architecture.png -->

## Ce que montre la page Architecture

La page appelle `GET /system/overview` au chargement, puis toutes les 10 secondes. L'API sonde tous les composants en même temps, chacun avec une limite de 4 secondes, si bien qu'un service lent ne bloque jamais la page.

| Élément | Ce qu'il montre |
|---|---|
| Titre "Architecture" | La page, avec la ligne "Browser → Traefik → copilot-web / copilot-api → Postgres · silo · Mailpit · Plane · LLM. Live, every 10 s." |
| Compteurs de statut | Un compteur par statut : ok, degraded, down, planned (un point coloré, le nombre, le mot). |
| Horloge de rafraîchissement | Une icône qui tourne pendant la relecture, puis l'heure du dernier rafraîchissement. |
| Lien "Environment default: `<fournisseur>` · models in Settings" | Nomme le fournisseur utilisé par les graphes qui n'ont pas de choix propre ; ouvre "Assignments" ([Affectations](/fr/console/assignments/)). |
| Boutons "Fold all" et "Open all" | Replient ou ouvrent tous les blocs en dessous. |
| Blocs | Six blocs repliables de cartes de services (section suivante). |

Pendant l'attente de la première réponse, huit emplacements gris tiennent la place des cartes. Quand l'API ne répond pas, la page affiche la ligne rouge "Could not load: `<message d'erreur>`".

Chaque bloc retient s'il est replié dans le navigateur (stockage local, clé `po-copilot.console.arch.v1`), navigateur par navigateur. Un bloc replié montre son titre et une ligne de comptes, par exemple "4 components · 3 ok · 1 down" ; un bloc ouvert montre son titre et une courte description. Un bloc sans composant n'est pas dessiné.

## Services et leur état

Les six blocs et les cartes qu'ils contiennent :

| Bloc | Ligne de description | Cartes |
|---|---|---|
| "Edge" | Comment les requêtes entrent | Traefik, le seul point d'entrée HTTP. |
| "Published sites" | Ce qui est publié à l'extérieur, sur Cloudflare : le site de documentation et le wiki Cadenza | Le site de documentation, le wiki Cadenza. |
| "Applications" | Nos deux services | copilot-web (l'interface Next.js, écrans du produit et cette console), copilot-api (FastAPI et LangGraph), et Prefect (flux planifiés), listé avec le statut `planned`. |
| "Data" | Stockage relationnel et vectoriel, stockage d'objets | Postgres + pgvector, silo (stockage S3 partagé avec Plane), le client de stockage (les backends `s3` et `local`). |
| "Integrations" | Les vrais outils de la PO : boîte de réception et backlog | Mailpit, Plane, et BookStack (wiki produit), listé avec le statut `planned`. |
| "AI" | Modèles de chat (un par graphe, choisi dans Settings → Assignments), embeddings | Embeddings, le modèle auto-hébergé, l'API Mistral. |

Une carte montre un point de statut et le nom du composant, un badge de version facultatif, le rôle en une ligne, puis ses faits et un lien vers le service quand il a une adresse.

Les valeurs de statut :

| Statut | Signification |
|---|---|
| `ok` | La sonde a réussi. |
| `degraded` | Le service répond mais quelque chose cloche : Traefik signale des erreurs ou des avertissements de routeurs, pgvector manque dans Postgres, la clé Plane est refusée ou l'installation est inachevée, un site publié répond avec un code HTTP inattendu, un fournisseur de modèle est mal configuré ou son modèle manque. |
| `down` | La sonde a échoué ou dépassé sa limite. La carte montre une ligne `error` en rouge avec l'exception. |
| `planned` | Le composant figure sur la carte mais n'est pas déployé dans la stack. Sa carte est atténuée et ne montre aucun résultat de sonde. |

Les faits d'une carte dépendent du service :

| Carte | Faits affichés |
|---|---|
| Traefik | Version, nombre de routeurs HTTP, compte d'erreurs et d'avertissements. |
| Postgres + pgvector | Latence, version, état de pgvector. |
| silo (S3) | Version, les deux buckets : uploads (Plane) et le nôtre. |
| Mailpit | Version, messages, non lus, messages étiquetés pour Plane. |
| Plane | Version, workspace, validité de la clé d'API, nombre de projets, dernier webhook reçu depuis le démarrage de l'API. |
| Client de stockage | Le backend actif et la santé de chaque backend. |
| Embeddings | Backend (serveur de modèles ou dans le processus), modèle, dimension des vecteurs ; pour le backend dans le processus, les fichiers du modèle dans le volume et l'état chargé ou non. |
| Modèle auto-hébergé | Un nom formé de l'endroit où il tourne suivi de "self-hosted", le modèle, sa santé, et "active: yes" quand c'est le défaut de l'environnement. |
| API Mistral | Le modèle, sa santé, "active: yes" quand c'est le défaut. Les appels à ce fournisseur cloud sont masqués. |
| Sites publiés | Lien vers le site et son accès : "public", "Cloudflare Access (login)" ou "HTTP `<code>`". |

Le modèle auto-hébergé est un serveur de modèles auto-hébergé compatible OpenAI (LM Studio sur un Mac mini dans la démo).

## Où les graphes sont dessinés

La page Architecture ne dessine aucun graphe. Un graphe (un programme LangGraph de René) est dessiné sur deux autres pages, toutes deux à partir du graphe compilé lui-même, si bien que le dessin ne peut pas différer du code :

- l'onglet Graph de chaque page d'étape du pipeline ([Les étapes du pipeline](/fr/console/pipeline/)), pour le graphe que cette étape lance ;
- l'onglet Graphs de "Runs" ([Exécutions](/fr/console/runs/)), pour tous les graphes, y compris stories, les fiches de bug (`bug_sheet`), l'analyse guidée (`guided_analysis`), assistant, changes et les deux outils de la console.

Le bloc "AI" relie la carte aux graphes : la ligne "Environment default" nomme le fournisseur qu'un graphe utilise quand aucun modèle n'est choisi pour lui, et le choix propre à chaque graphe se fait dans "Assignments".

Source : `web/app/console/page.tsx`, `web/app/console/_components/system-overview.tsx`, `web/app/console/_components/published-sites.tsx`, `web/app/console/_components/status.tsx`, `web/app/console/_components/fold.tsx`, `api/app/platform/system.py` (endpoint `GET /system/overview`)
