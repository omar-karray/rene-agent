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
- le menu du thème et l'avatar du compte : connecté, les initiales de la personne ; son menu montre le nom, l'e-mail et le rôle ("Administrator", "Reviewer" ou "Member"), "Settings" (il ouvre Assignments) et "Sign out". Sur une stack locale sans porte de connexion, le menu lit "Local session" et "Sign out" ouvre seulement la page de connexion de René, puisqu'il n'y a pas de session à fermer. Un administrateur a aussi "Activity panel", qui allume ou éteint la fenêtre d'activité pour ce navigateur (voir [Activité](/fr/console/activity/)). Un relecteur voit aussi une pastille "Read-only" juste avant l'avatar.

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
| "Playground" | "Bench" | `/console/bench` | Des jeux de questions posés au chat de René, un modèle par session, notés par le code et jugés par la PO. Voir [Banc d'essai](/fr/console/bench/) et [Jeux de questions](/fr/console/question-sets/). |
| "Settings" | "Providers" | `/console/settings/providers` | Où tourne chaque modèle, sa clé et un test de connexion ; ajouter, modifier et supprimer un fournisseur. Voir [Fournisseurs](/fr/console/providers/). |
| "Settings" | "Models" | `/console/settings/models` | Le catalogue des modèles et leur vérification. Voir [Modèles](/fr/console/models/). |
| "Settings" | "Assignments" | `/console/settings/assignments` | Quel modèle chaque graphe appelle. Voir [Affectations](/fr/console/assignments/). |
| (bouton, à droite) | "Open René" | `/` | Ouvre le produit dans un nouvel onglet. |

"Playground" porte une marque ambre, parce que ses pages sont des outils de développeur extérieurs aux graphes de René. Dans le menu "Pipeline", un séparateur sépare les quatre étapes de "Runs", "Activity" et "Utilities".

## Redirections à l'intérieur de la console

Certaines adresses renvoient vers la page qui contient leur contenu :

| Adresse | Renvoie vers |
|---|---|
| `/console/pipeline` | `/console/pipeline/ingest` (la première étape) |
| `/console/graphs` | `/console/runs?tab=graphs` (l'onglet Graphs de "Runs") |
| `/console/settings` | `/console/settings/assignments` |
| `/console/questions` | `/console/bench` |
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
| Choix du modèle | "Assignments" et les cartes de graphes | Le modèle qu'un graphe appelle à sa prochaine exécution (événement `model.assigned`). |
| Ajouter, modifier, activer, désactiver ou supprimer un fournisseur ; poser ou remplacer sa clé | "Providers" | La ligne du fournisseur dans le catalogue ; sa clé, scellée et jamais réaffichée. |
| Ajouter, modifier, vérifier ou retirer un modèle ; importer un fichier de modèles | "Models" | Le catalogue des modèles (une vérification enregistre son résultat avec sa date). |
| Nouvelle session, lancement, note, suppression | "Bench" | Une session, ses réponses (chacune fait tourner René pour de bon), les notes et remarques de la PO. |

Tout le reste (l'onglet Runs, les onglets Graph, l'onglet Data, "Architecture", "Activity", "Prompts" et les résultats du Bench) lit. Une seule action du pipeline tourne à la fois : tant qu'une tourne, chaque bouton "Run" attend, et l'API répond HTTP 409 à un second démarrage.

## Comptes et rôles

La stack locale est protégée par défaut : `AUTH_GATE=on` dans `.env`, la connexion propre à René (voir [Connexion](/fr/core/sign-in/)) et deux comptes que `make env` génère, un administrateur et un relecteur. Avec `AUTH_GATE=off`, il n'y a pas de connexion : tout le monde est la session locale, `local`, avec tous les droits. L'entrée d'exploitation en boucle locale agit comme administrateur. Porte activée, une requête qui ne porte aucun utilisateur connecté est anonyme et n'a aucun droit d'écriture.

Chaque personne connectée appartient à un groupe, qui donne son rôle.

| Rôle | Groupe | Ce qu'elle peut faire dans la console |
|---|---|---|
| "Administrator" | `admins` | Tout : chaque action, et le "Activity panel". |
| "Reviewer" | `reviewers` | Lit chaque page et chaque chiffre ; ne peut rien lancer ni modifier depuis la console. |
| "Member" | aucun groupe | Une personne connectée d'aucun des deux groupes : aucune écriture dans la console. |

### Comptes en lecture seule

Un relecteur voit chaque page et chaque chiffre ; la console ne cache rien. Ce qu'il ne peut pas utiliser est grisé, et le survol affiche "Admins only: this account is read-only". La barre du haut montre une pastille "Read-only" avant l'avatar.

| Un relecteur peut | Un relecteur ne peut pas |
|---|---|
| Lire chaque page : Architecture, les étapes du pipeline et leurs onglets Data et Graph, Runs et leurs appels de modèle, Activity, Prompts, Providers, Models, Assignments, l'état de l'index de connaissances, les lots du générateur de données, les sessions, résultats et comparaisons du Bench, les évaluations par étape et leurs rapports. | Appuyer sur "Run" sur une étape du pipeline (seed, ingest, knowledge index, reset, analysis, prioritize), ni confirmer une réinitialisation. |
| Poser des questions à René dans le chat, sur la page "Assistant" et dans le produit, avec le modèle de son choix pour ses propres tours. | Changer le modèle d'un graphe sur "Assignments" ou sur la carte d'une étape, ni basculer le stockage. |
| Lancer les contrôles qui ne font que lire : "Connectors", "Knowledge index" et "Privacy". | Lancer les contrôles "Model", "Storage" et "Database" : ils appellent un modèle ou écrivent une sonde. |
| Tester un fournisseur sur "Providers" ("Test" lit la liste de modèles du serveur et n'écrit rien) ; exporter le fichier de modèles. | Ajouter, modifier, activer, désactiver ou supprimer un fournisseur ; poser ou remplacer une clé ; ajouter, modifier, vérifier ou retirer un modèle ; importer un fichier de modèles. |
| Utiliser « Recevoir un retour client » de Flux dans le produit (voir [Générateur de jeu de données](/fr/console/dataset-generator/)). | Générer un jeu de données, relire ou charger un lot ; générer, importer, modifier, résoudre ou dupliquer un jeu de questions. |
| Exporter une session du Bench (Markdown ou JSON). | Créer, supprimer, lancer, arrêter ou noter une session du Bench, ni modifier ses notes ; lancer ou arrêter une évaluation par étape. |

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

Les comptes et les clés ont leurs propres cibles :

| Cible | Ce qu'elle fait |
|---|---|
| `make user-add ACCOUNT=<identifiant> GROUP=admins\|reviewers [NAME=…] [EMAIL=…]` | Crée un compte de connexion. |
| `make user-passwd ACCOUNT=<identifiant>` | Pose un nouveau mot de passe (demandé deux fois) ; les sessions du compte se terminent. |
| `make user-unlock ACCOUNT=<identifiant>` | Lève le verrou d'un compte après des échecs répétés. |
| `make users` | Liste les comptes de connexion (ni mot de passe, ni empreinte). |
| `make secrets-rotate` | Crée une nouvelle `SECRETS_KEY`, re-scelle la clé de chaque fournisseur de la console, écrit `.env` et redémarre l'API. |
| `make auth-activity HOST=<alias-ssh> [DAYS=7] [WHO=<utilisateur>] [LIMIT=50]` | Lit les tentatives de connexion sur le serveur par SSH : elles ne figurent pas dans le fil d'activité. |

`make console` ouvre la console dans le navigateur. Les autres cibles qui reproduisent un bouton de la console sont nommées sur la page de ce bouton : `make seed`, `make ingest`, `make knowledge-index`, `make reanalyze`, `make analysis`.

Source : `web/app/console/_components/nav.tsx`, `web/components/account-menu.tsx`, `web/lib/account.ts`, `api/app/activity/roles.py`, `web/app/console/layout.tsx`, `web/app/console/runs/actions.ts`, `web/app/console/runs/runs-page.tsx`, `web/app/console/graphs/page.tsx`, `web/app/console/settings/page.tsx`, `web/app/console/pipeline/page.tsx`, `Makefile`
