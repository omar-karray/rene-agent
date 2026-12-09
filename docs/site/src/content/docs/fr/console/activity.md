---
title: Activité
description: Ce que liste la page Activity de la console (qui a fait quoi, le plus récent d'abord) et comment la filtrer par personne, type et jour.
sidebar:
  order: 100
---

La page Activity (`/console/activity`) est le flux de ce qui s'est passé et de qui l'a fait, le plus récent d'abord. Un **événement** est un fait écrit par le code dans la même transaction de base de données que le fait lui-même : une exécution terminée, une ingestion, une mise à jour du classement, un changement appliqué par la PO, une story approuvée ou poussée, un réglage modifié. La page est en lecture seule ; elle s'adresse à la personne qui pilote la console et veut répondre à « qu'est-ce qui a changé, et qui l'a fait ».

Le titre de la page est "Activity". Son texte d'introduction dit : "What happened and who did it, newest first: runs, ingests, rankings, the PO's changes, approvals and pushes, settings. Written by code in the same transaction as each fact; `local` is the person without a sign-in gate."

## Ce que liste le flux d'activité

Chaque événement est une ligne de cinq colonnes.

| Colonne | Ce qu'elle montre |
|---|---|
| Heure | L'heure de l'événement, à la seconde, dans la langue du navigateur. |
| Personne | Le nom d'utilisateur à l'origine de l'événement. `local` est la personne sans barrière de connexion ; `system` est ce que l'API a constaté d'elle-même. |
| Acteur | Une pastille : `po` (la PO a agi), `rene` (une proposition de René que la PO a acceptée), `pipeline` (une exécution l'a fait), `system` (rien d'humain, par exemple un changement de backlog vu dans Plane). |
| Type | Le type d'événement, en police de code (voir le tableau ci-dessous). |
| Détails | Les clés auxquelles l'événement se réfère, en pastilles, puis ses nombres enregistrés sous forme de paires `nom : valeur`. Une clé d'exécution ouvre cette exécution dans la page Runs. |

Les détails sont des comptes et des clés typées écrits par le code. Ils ne contiennent jamais de texte client.

Les types d'événements forment une liste fermée :

| Type | Signification |
|---|---|
| `feedback.ingested` | Une ingestion a ajouté des retours. |
| `run.started` | Une exécution s'est ouverte. |
| `run.finished` | Une exécution s'est terminée normalement. |
| `run.failed` | Une exécution s'est terminée sur une erreur. |
| `run.interrupted` | Une exécution dont le processus est mort a été fermée comme interrompue. |
| `ranking.updated` | Une exécution prioritize a enregistré des jugements. |
| `change.applied` | Un changement de l'analyse a été appliqué (renommage, fusion, déplacement, surcharge de priorité). |
| `change.undone` | Un changement a été annulé. |
| `story.drafted` | Un brouillon de story a été rédigé. |
| `story.rejected` | La PO a rejeté une story. |
| `story.approved` | La PO a approuvé une story. |
| `story.pushed` | Une story approuvée a été poussée vers Plane. |
| `backlog.changed` | Le backlog de Plane a changé entre deux instantanés (éléments ajoutés, retirés, déplacés). |
| `settings.changed` | Un réglage a changé, comme le modèle d'un graphe. |
| `batch.loaded` | Un lot généré de retours a été chargé dans les canaux. |
| `analysis.reset` | Une réinitialisation a effacé les données dérivées ; voir [Réinitialiser l'analyse](/fr/console/reset-analysis/). |

Un tour de chat n'écrit aucun événement : un par message noierait le flux, et la conversation est son propre historique.

## Les filtres de la page Activity

Quatre filtres se trouvent au-dessus de la liste. Chacun est envoyé à l'API, pas appliqué dans le navigateur, si bien que la liste contient toujours les événements correspondants.

| Contrôle | Nature | Ce qu'il fait |
|---|---|---|
| "Person" | Liste de choix | Liste les noms d'utilisateur présents dans le flux. "Everyone" retire le filtre. |
| "Type" | Liste de choix | Liste le vocabulaire fermé des types ci-dessus. "All types" retire le filtre. |
| "From" | Champ de date | Le premier jour inclus. |
| "To" | Champ de date | Le dernier jour inclus. |
| "Clear" | Bouton, affiché quand un filtre est posé | Retire les quatre filtres. |

Les jours sont inclusifs et comptés dans le fuseau horaire de la PO (réglage `DEMO_TIMEZONE`), sur l'horloge réelle.

| État | Ce que la page affiche |
|---|---|
| Chargement | Un emplacement gris. |
| Aucun événement, aucun filtre | "No activity yet." |
| Aucun événement, filtre posé | "No event matches these filters." |
| Une page d'événements | La liste, puis un bouton "Load more" quand il en reste ("Loading…" pendant le chargement). |
| La lecture a échoué | Un bloc d'erreur. Si seule la page suivante échoue, les lignes chargées restent et l'erreur s'affiche dessous. |

Chaque page contient 100 événements par défaut. "Load more" suit un curseur : l'API renvoie l'identifiant du dernier événement comme `next_before` tant qu'il en reste.

Écrit : rien. La page ne fait que lire.

Points d'accès : `GET /console/activity?username=&type=&since=&until=&before=&limit=` (la page ; `type` peut se répéter ; `limit` au plus 500). La même table alimente `GET /activity/stream`, un flux d'événements serveur de la fin de chaque ingestion, analyse ou priorisation, que le chat affiche comme une pastille de notification. La page Activity n'utilise pas ce flux.

Source : `web/app/console/activity/activity-feed.tsx`, `web/app/console/activity/page.tsx`, `api/app/activity/routes.py`, `api/app/domain/vocabulary.py`
