---
title: Ingestion
description: Comment la page Ingest charge le jeu de données de départ et collecte les retours clients de quatre canaux, ce que chaque action écrit et les équivalents make.
sidebar:
  order: 40
---

"Ingest" (`/console/pipeline/ingest`) est la première étape du pipeline de René et contient deux actions. Seed remplit les outils de la PO (Mailpit et Plane) ainsi que les comptes et le stockage propres à René avec le jeu de données fictif Cadenza. Ingest lit ensuite les quatre canaux de retours dans la table des retours, qui est l'entrée de l'analyse. Un retour est un message d'un client : un e-mail, un élément d'intake Plane, un commentaire Plane ou un message dans l'application. La page suit la mise en page de toute page d'étape ([Les étapes du pipeline](/fr/console/pipeline/)) : un exécuteur à deux cellules, puis les onglets "Runs" et "Graph".

Le titre de la page est "Ingest" et sa ligne dit "René's first input: what customers write, from four channels." Aucune des deux actions n'appelle de modèle : les deux cellules affichent "no model".

## Seed : charger le jeu de données

La cellule Seed porte le numéro 01. Sa description dit "The frozen Cadenza dataset into accounts, storage, Mailpit and Plane, like make seed. A re-run creates 0."

- Bouton : "Run". Il ouvre la boîte "Load the seed dataset?", dont le texte dit que l'action écrit dans les outils de la PO comme `make seed`, et qu'une relance ne crée rien car ce qui existe déjà est conservé. La boîte liste les quatre cibles et deux boutons "Cancel" et "Load seed" ; seul "Load seed" démarre l'exécution.
- Écrit : le jeu de données Cadenza dans la table des comptes de René, le stockage, Mailpit et Plane (tableau de la section suivante). Idempotent : ce qui existe est conservé, donc une deuxième exécution crée 0.
- Endpoint : `POST /console/seed/run` répond HTTP 202 avec l'identifiant de l'exécution ; `GET /console/seed/run` dit si le dernier seed tourne encore.
- Refus : HTTP 409 "the seed is already loading" si un seed tourne, et "an ingest is running: load the seed once it is done" tant qu'une ingestion tourne.
- Ligne de dernière exécution : "Never loaded from here (make seed keeps no run row)." quand aucune exécution de seed n'est enregistrée ; sinon la ligne habituelle avec le compte "`<n>` created, `<n>` already there", et ", failed: `<cibles>`" quand une cible n'a pas pu être jointe.

La vue en direct montre une étape par cible, dans cet ordre : `accounts`, `storage`, `mailpit`, `plane`. Une cible injoignable est signalée dans sa propre entrée avec son erreur, les autres tournent quand même et l'exécution se termine "done" ; elle compte comme échouée dans la liste. La ligne de résultat dit "`<n>` created, `<n>` already there", puis une entrée `nom +n` par compte (accounts, storage, mailpit, plane backlog, plane intake, plane comments) ou l'erreur de la cible en rouge.

Un premier chargement prend des minutes, car la limite de débit de Plane s'applique aux quelque deux cents éléments qu'il crée.

## Ingest : collecter les retours

La cellule Ingest porte le numéro 02. Sa description dit "The four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table. A re-run adds 0."

- Bouton : "Run". Il démarre aussitôt, sans confirmation.
- Écrit : de nouvelles lignes dans la table des retours, et la charge brute de chaque nouvelle ligne archivée dans le stockage. Aucun appel au modèle.
- Endpoint : `POST /ingest/run` répond HTTP 202 avec l'identifiant de l'exécution ; `GET /ingest/run` dit si la dernière ingestion tourne encore.
- Refus : HTTP 409 "an ingest is already running", et "the seed is loading: ingest once it is done" tant que le seed tourne.

Le graphe nommé `ingest` compte neuf étapes, dessinées dans l'onglet "Graph". Quatre étapes de lecture tournent en parallèle, puis cinq étapes à la suite :

| Étape | Ce qu'elle fait |
|---|---|
| `fetch_mailpit` | Lit la boîte de support de Mailpit. |
| `fetch_plane_intake` | Lit les éléments d'intake de Plane. |
| `fetch_plane_comments` | Lit les commentaires des work items de Plane, sauf ceux des work items propres à René (une story ou une fiche de bug qu'il a envoyée) : René ne lit pas ce qui s'écrit sous son propre travail. |
| `fetch_storage_drops` | Lit les messages de l'application déposés dans le stockage. |
| `normalize_messages` | Attend les quatre lectures et met chaque élément sous une même forme de retour. |
| `drop_duplicates` | Écarte ce qui est déjà stocké, puis les répétitions des mêmes mots du même auteur, dans cette exécution ou face à ce qui est stocké, même quand elles arrivent par un autre canal. Le plus ancien écrit est gardé. Une répétition écartée compte comme "already there". |
| `save_feedback` | Insère les nouvelles lignes de retours. |
| `attribute_relayed` | Relie les messages écrits par le personnel de Cadenza au seul compte que leur texte nomme. |
| `archive_payloads` | Archive une fois la charge des lignes qui viennent d'être insérées. |

Les commentaires écrits par l'équipe dans Plane sont aussi ignorés. Un canal en échec (Plane arrêté, stockage injoignable) enregistre une erreur pour ce canal seulement ; les autres sont ingérés quand même et l'exécution suivante rattrape ce qui a manqué. La ligne de résultat de la vue en direct dit "`<n>` new, `<n>` already there, `<s>` s" suivie des comptes par canal (`email`, `intake`, `comment`, `inapp`, chacun "+n"), et une ligne rouge par canal en erreur. Un compte de messages du personnel reliés apparaît sous la forme "`<n>` relayed by staff linked" quand il dépasse 0.

## Ce que chaque action écrit

| Action | Cible | Ce qu'elle écrit |
|---|---|---|
| Seed | `accounts` | Les comptes clients, dans la base de René. |
| Seed | `storage` | Les commentaires de l'application, un dépôt chacun. |
| Seed | `mailpit` | Les e-mails des clients, envoyés dans la boîte de support. |
| Seed | `plane` | Le projet Cadenza dans Plane : backlog, tickets d'intake et commentaires. |
| Ingest | `save_feedback` | Une ligne par nouveau retour. |
| Ingest | `archive_payloads` | La charge brute de chaque nouvelle ligne, dans le stockage. |

Relancer l'une ou l'autre action n'ajoute rien de ce qui existe déjà : un e-mail déjà stocké n'est pas retéléchargé, et l'insertion ignore un retour déjà connu par son canal et sa référence source.

## Équivalents make

Les deux actions exécutent le même code qu'une cible make, depuis le dépôt sur la machine hôte :

| Action de la console | Cible make | Remarques |
|---|---|---|
| Seed | `make seed` | `make seed T=plane` charge une seule cible. N'écrit aucune ligne d'exécution, d'où la mention "Never loaded from here" de la cellule Seed. |
| Ingest | `make ingest` | Lance le graphe `ingest` dans son propre processus, de façon synchrone ; enregistré comme une exécution, sans trace en direct. |

Source : `web/app/console/pipeline/ingest/page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/seed.py`, `api/app/ingest/graph.py`, `api/app/ingest/routes.py`, `Makefile`
