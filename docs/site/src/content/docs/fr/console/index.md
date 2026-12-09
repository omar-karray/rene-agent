---
title: La console développeur
description: Ce qu'est la console développeur, où se trouve chacune de ses pages et lesquels de ses boutons écrivent des données.
sidebar:
  order: 10
---

La console développeur est l'outil de l'opérateur pour René. Elle se tient à côté du produit, pas dedans : la Product Owner travaille dans les écrans de René, tandis que qui fait tourner la stack, relance le pipeline ou relit un appel au modèle travaille dans la console. Elle est servie par la même application web que le produit, à l'adresse `/console` (par exemple `http://copilot.localhost/console`), elle est uniquement en anglais, et elle lit et écrit par les routes `/console/*` de l'API et quelques routes du produit.

## Ce qu'est la console développeur

La console répond à trois questions à tout moment : que fait la stack, qu'a fait une exécution étape par étape, et quel modèle répond à quel graphe. Un graphe est un programme LangGraph de René (ingest, analyze, prioritize, stories, assistant et d'autres) ; une exécution (un « run ») est un passage enregistré d'un graphe.

La barre du haut porte, de gauche à droite :

- la marque "René / console" avec une étiquette en pointillés "dev · local" ;
- les sections de la console (section suivante) ;
- un lien "Open René" qui ouvre le produit dans un nouvel onglet ;
- le menu du thème et l'avatar du compte : connecté, les initiales de la personne ; son menu montre le nom, l'e-mail et le rôle ("Administrator", "Reviewer"), "Settings" (les réglages de la console : modèles et fournisseurs) et "Sign out". Sans connexion, il lit "Local session", sans déconnexion. Un relecteur voit aussi une pastille "Read-only" juste avant l'avatar.

Sous 1024 px, les sections se replient dans un seul menu (libellé du bouton "Console sections") qui reprend les mêmes groupes.

## La navigation

Chaque section est un lien ou un menu. Le premier groupe de "Pipeline" contient les quatre étapes dans l'ordre où les données circulent.

| Section | Entrée | Adresse | Ce que fait la page |
|---|---|---|---|
| (lien) | "Architecture" | `/console` | État en direct de chaque service. Voir [Architecture](/fr/console/architecture/). |
| "Pipeline" | "Ingest" | `/console/pipeline/ingest` | Charge le jeu de données de départ et collecte les retours des quatre canaux. Voir [Ingestion](/fr/console/ingest/). |
| "Pipeline" | "Knowledge index" | `/console/pipeline/knowledge` | Reconstruit l'index du wiki Cadenza et du site de documentation. Voir [Index de connaissances](/fr/console/knowledge-index/). |
| "Pipeline" | "Analysis" | `/console/pipeline/analysis` | Réinitialise et lance l'analyse, montre ce qu'elle a dérivé. Voir [Analyse](/fr/console/analysis/). |
| "Pipeline" | "Prioritize" | `/console/pipeline/prioritize` | Lance la priorisation des demandes. Voir [Priorisation](/fr/console/prioritize/). |
| "Pipeline" | "Runs" | `/console/runs` | Chaque exécution de chaque graphe, et l'onglet Graphs. Voir [Exécutions](/fr/console/runs/). |
| "Pipeline" | "Activity" | `/console/activity` | Le flux d'activité : qui a fait quoi, quand. Voir [Activité](/fr/console/activity/). |
| "Pipeline" | "Utilities" | `/console/pipeline/utilities` | Les contrôles de la stack, jumeaux des cibles `make *-check`. Voir [Utilitaires](/fr/console/utilities/). |
| "Agent" | "Assistant" | `/console/assistant` | Le chat de René dans la console. Voir [Assistant](/fr/console/assistant/). |
| "Agent" | "Prompts" | `/console/prompts` | Les fichiers de prompts que les graphes envoient. Voir [Prompts](/fr/console/prompts/). |
| "Playground" | "Dataset generator" | `/console/generate` | Rédige des retours fictifs à partir du canon Cadenza. Voir [Générateur de jeu de données](/fr/console/dataset-generator/). |
| "Playground" | "Assistant workbench" | `/console/questions` | Des jeux de questions posés au chat de René et notés. Voir [Établi de l'assistant](/fr/console/assistant-workbench/). |
| "Settings" | "Models" | `/console/settings/models` | Quel fournisseur et quel modèle chaque graphe appelle. Voir [Modèles](/fr/console/models/). |
| "Settings" | "Providers" | `/console/settings/providers` | La configuration de chaque fournisseur, en lecture seule. Voir [Fournisseurs](/fr/console/providers/). |
| (bouton, à droite) | "Open René" | `/` | Ouvre le produit dans un nouvel onglet. |

"Playground" porte une marque ambre, parce que ses pages sont des outils de développeur extérieurs aux graphes de René. Dans le menu "Pipeline", un séparateur sépare les quatre étapes de "Runs", "Activity" et "Utilities".

## Redirections à l'intérieur de la console

Certaines adresses renvoient vers la page qui contient leur contenu :

| Adresse | Renvoie vers |
|---|---|
| `/console/pipeline` | `/console/pipeline/ingest` (la première étape) |
| `/console/graphs` | `/console/runs?tab=graphs` (l'onglet Graphs de "Runs") |
| `/console/settings` | `/console/settings/models` |
| `/console/runs?tab=data` | `/console/pipeline/analysis?tab=data` (l'onglet Data de "Analysis") |

## Actions qui écrivent et actions qui lisent

Lire une page ne change jamais de donnée. Un bouton qui écrit dit ce qu'il écrit sur sa propre page, et une boîte de confirmation demande d'abord confirmation quand l'action charge des données dans les outils de la PO ou en efface.

| Action | Où | Écrit |
|---|---|---|
| "Run" sur Seed (confirmé par "Load seed") | "Ingest" | Le jeu de données Cadenza dans la table des comptes, le stockage, Mailpit et Plane. |
| "Run" sur Ingest | "Ingest" | De nouvelles lignes dans la table des retours, et les charges archivées dans le stockage. Aucun appel au modèle. |
| "Rebuild" | "Knowledge index" | Les sections et leurs vecteurs dans l'index de connaissances. Aucun modèle de chat. |
| "Run" sur Reset analysis | "Analysis" | Supprime ce que René a dérivé et garde les retours. Voir [Réinitialiser l'analyse](/fr/console/reset-analysis/). |
| "Run" sur Analysis | "Analysis" | Lectures, demandes et thèmes, avec le fournisseur de modèle. |
| "Run" sur Prioritize | "Prioritize" | Évaluations d'Impact, scores RICE, propositions MoSCoW et rang, avec le fournisseur de modèle. |
| Contrôles | "Utilities" | Rien de durable : des tours en lecture seule, plus un dépôt, une lecture et une suppression d'un objet de test pour le stockage. |
| Choix du modèle | "Models" et les cartes de graphes | Le modèle qu'un graphe appelle à sa prochaine exécution. |

Tout le reste (l'onglet Runs, les onglets Graph, l'onglet Data, "Architecture", "Activity", "Prompts", "Providers") lit. Une seule action du pipeline tourne à la fois : tant qu'une tourne, chaque bouton "Run" attend, et l'API répond HTTP 409 à un second démarrage.

## Comptes en lecture seule

Sur un déploiement derrière la porte de connexion, chaque personne appartient à un groupe : les administrateurs (`admins`) et les relecteurs (`reviewers`). Un relecteur lit toute la console et peut tester René dans le chat, mais ne peut rien lancer ni rien modifier depuis la console. Sans porte de connexion (une stack locale), la personne est la session locale et a tous les droits.

Un relecteur voit chaque page et chaque chiffre ; la console ne cache rien. Ce qu'il ne peut pas utiliser est grisé, et le survol affiche "Admins only: this account is read-only". La barre du haut montre une pastille "Read-only" avant l'avatar.

| Un relecteur peut | Un relecteur ne peut pas |
|---|---|
| Lire chaque page : Architecture, les étapes du pipeline et leurs onglets Data et Graph, Runs et leurs appels de modèle, Activity, Prompts, Models, Providers, l'état de l'index de connaissances, les lots du générateur de données, les sessions, scores, comparaisons et historique du banc d'essai, les évaluations par étape et leurs rapports. | Appuyer sur "Run" à une étape du pipeline (seed, ingest, index de connaissances, réinitialisation, analyse, priorisation), ni confirmer une réinitialisation. |
| Poser des questions à René dans le chat, sur la page "Assistant" et dans le produit, avec le modèle de son choix pour ses propres tours. | Changer le modèle d'un graphe sur "Models" ou sur la carte d'une étape, ni basculer le stockage. |
| Lancer les contrôles qui ne font que lire : "Connectors", "Knowledge index" et "Privacy". | Lancer les contrôles "Model", "Storage" et "Database" : ils appellent un modèle ou écrivent une sonde. |
| Tester la connexion d'un fournisseur sur "Providers" (une requête de santé ; rien n'est écrit). | Générer un jeu de données, relire ou charger un lot ; générer, importer, modifier, résoudre ou dupliquer un jeu de questions. |
| Exporter une session du banc d'essai (Markdown ou JSON). | Créer, supprimer, lancer, arrêter ou juger une session du banc d'essai, ni modifier ses notes ; lancer ou arrêter une évaluation par étape. |

La règle est appliquée par l'API, pas seulement par les boutons grisés : une action de console envoyée par un relecteur est refusée avec HTTP 403 et le message `read-only account: console actions are for admins`. Les écrans du produit ne sont pas restreints par cette règle.

## Ce que seul make fait

L'API tourne dans un conteneur et ne pilote jamais Docker : quelques actions n'existent donc que sous forme de cibles `make`, lancées depuis le dépôt sur la machine hôte :

| Cible | Ce qu'elle fait |
|---|---|
| `make up` | Construit et démarre toute la stack (`docker compose up -d --build`). |
| `make demo-bake` | Fige la stack en marche comme état de démo de référence : les deux bases, Mailpit, le stockage et l'horloge de démo. |
| `make demo-reset` | Restaure l'état de démo de référence, puis affiche l'heure et un résumé de santé. |
| `make docs-deploy` | Construit, contrôle et déploie le site de documentation depuis la machine hôte. |
| `make nuke` | Arrête la stack et supprime tous les volumes de données, après que l'opérateur a tapé "nuke". |

`make console` ouvre la console dans le navigateur. Les autres cibles qui reproduisent un bouton de la console sont nommées sur la page de ce bouton : `make seed`, `make ingest`, `make knowledge-index`, `make reanalyze`, `make analysis`.

Source : `web/app/console/_components/nav.tsx`, `web/app/console/layout.tsx`, `web/app/console/runs/actions.ts`, `web/app/console/runs/runs-page.tsx`, `web/app/console/graphs/page.tsx`, `web/app/console/settings/page.tsx`, `web/app/console/pipeline/page.tsx`, `Makefile`
