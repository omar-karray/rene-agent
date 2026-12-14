---
title: Réinitialiser l'analyse
description: Ce que l'action "Reset analysis" de la console efface, ce qu'elle garde, et ce qu'il faut lancer ensuite.
sidebar:
  order: 70
---

L'action "Reset analysis" remet le pipeline avant l'Analyse. Elle efface ce que René a dérivé des retours (lectures, demandes, thèmes, scores, stories et fiches de bug, et ses propres tickets dans Plane) pour que l'Analyse et la Priorisation (« Prioritize » dans la console) puissent le reconstruire. Les retours eux-mêmes sont l'entrée fixe et ne sont jamais touchés. Cette page s'adresse à la personne qui pilote la console et veut relancer le pipeline, par exemple après un changement de modèle ou de prompt.

Une **réinitialisation** est une exécution du graphe nommé `reset`, enregistrée dans l'historique des exécutions comme les autres. Une **portée** est la profondeur de la réinitialisation : "From grouping" (depuis le regroupement) ou "From reading" (depuis la lecture). Les **décisions de la PO** sont les thèmes, les demandes et les besoins que la PO a façonnés à la main dans l'application (renommés, fusionnés, déplacés, rangés, reformulés, mis de côté avec « Sans suite » ou « Plus tard », ou sortis de l'analyse avec « Hors analyse »).

## Lancer une réinitialisation depuis la page Analysis

L'action "Reset analysis" se trouve sur la page Analysis (`/console/pipeline/analysis`), dans le bloc Runner, à côté de l'action "Analysis". Son bouton affiche "Run". Il ouvre une boîte de confirmation ; rien n'est effacé tant que le bouton destructif de la boîte n'est pas pressé.

| Contrôle | Ce qu'il fait |
|---|---|
| Bouton "Run" de la cellule "Reset analysis" | Ouvre la boîte "Reset René's analysis?". Il est désactivé tant qu'une autre exécution est en cours, car le pipeline fait une action à la fois. |
| Portée "From grouping" | Garde les lectures de René sur chaque retour et leurs vecteurs : la prochaine Analyse les regroupe sans relire. |
| Portée "From reading" | Efface aussi les lectures : la prochaine Analyse relit chaque retour, un appel au modèle chacun. |
| Case "Also forget the PO's decisions" | Décochée par défaut. Cochée, les décisions de la PO sont effacées comme le reste. |
| Listes "Clears" et "Keeps" | L'aperçu : chaque ligne est un type de donnée avec le nombre de lignes compté à l'ouverture de la boîte. Un "?" signifie que le compte est inconnu. |
| Bouton "Cancel" | Ferme la boîte sans rien changer. |
| Bouton "Reset from grouping" ou "Reset from reading" | Lance la réinitialisation avec la portée et la case choisies. Il reste désactivé tant que l'aperçu n'est pas chargé. |

Écrit : supprime les tickets propres à René dans Plane, puis efface les tables dérivées de la base en une seule transaction, et enregistre une exécution `reset` et un événement `analysis.reset`.

Le texte de la boîte énonce la règle pour Plane : seuls les tickets de René partent (ceux dont `external_source = po-copilot`), jamais le backlog, l'intake ni les commentaires. La boîte nomme aussi son équivalent make : `make reanalyze`.

### L'aperçu de la boîte et ses messages

| État | Ce que la boîte affiche |
|---|---|
| Chargement | "Counting…" |
| Aperçu lu | Deux listes, "Clears" et "Keeps", puis une phrase sur le coût de la prochaine Analyse. |
| Aperçu en échec | "The preview could not be read: ..." avec la raison. |
| Plane illisible | "Plane cannot be read (...). The reset would stop there, before the database is touched." La ligne "plane work items" affiche "?". |

La phrase de coût dépend de la portée. Depuis le regroupement : "The next Analysis groups the kept readings again: no reading call, only naming and writing." Depuis la lecture : "The next Analysis reads N feedback again: one model call each, then groups them." Quand les décisions sont gardées, la phrase ajoute : "What the PO shaped stays as she left it; new needs may join her requests."

Le point d'accès de l'aperçu est `GET /console/reset?scope=grouping|reading&forget_po=false`. Il lit Plane et la base et ne change rien.

## Ce qu'une réinitialisation efface

Toute réinitialisation efface les mêmes données dérivées. Les noms ci-dessous sont ceux des lignes de la liste "Clears".

| Ligne de "Clears" | Ce que c'est | Portée |
|---|---|---|
| "plane work items" | Les tickets propres à René dans Plane (les stories approuvées par la PO et poussées). Supprimés en premier. | les deux |
| "scores" | Les scores de René et les surcharges de la PO. | les deux |
| "stories" | Les brouillons, les stories approuvées et les fiches de bug (une fiche de bug est une story de type bug) ; le fil en pause de chacune part avec elle. | les deux |
| "evidence" | Les identifiants de retours gardés comme preuves des demandes et des thèmes. | les deux |
| "need links" | Le lien de chaque besoin vers sa demande est remis à vide : chaque besoin est de nouveau ouvert. Les besoins restent. | les deux |
| "requests" | Les demandes. | les deux |
| "theme links" | Les liens entre retours et thèmes. | les deux |
| "themes" | Les thèmes. | les deux |
| "needs" | Les besoins lus dans chaque retour, avec leurs vecteurs et leur ancrage. | "From reading" seulement |
| "readings" | Les colonnes écrites par la lecture sur chaque retour (nature, sentiment, urgence, citation clé, langue, drapeau d'instruction suspecte, demandes de fonctionnalité, date de traitement). | "From reading" seulement |
| "embeddings" | Le vecteur de chaque retour et le nom du modèle d'embedding. | "From reading" seulement |

Avec "From grouping", les lignes "needs", "readings" et "embeddings" figurent plutôt sous "Keeps", et chaque besoin garde son ancrage (le verdict face à la documentation de Cadenza).

## Ce qu'une réinitialisation garde

Toute réinitialisation garde les mêmes données de base. Les noms ci-dessous sont ceux des lignes de la liste "Keeps".

| Ligne de "Keeps" | Ce que c'est |
|---|---|
| "feedback" | Toutes les lignes de retours : l'entrée fixe. |
| "accounts" | Les comptes clients. |
| "runs" | L'historique des exécutions. |
| "model calls" | Le journal des appels de chaque exécution. |
| "chat threads" | Les conversations avec René. |

Par défaut, une réinitialisation garde aussi les décisions de la PO, qui apparaissent comme six lignes de plus sous "Keeps" :

| Ligne de "Keeps" | Ce qu'elle contient |
|---|---|
| "PO-kept themes" | Les thèmes façonnés par la PO. Un thème gardé garde ses demandes. |
| "PO-kept requests" | Les demandes que la PO a renommées, dans lesquelles elle a fusionné, qu'elle a déplacées ou où elle a rangé des besoins. Une demande gardée garde ses besoins et son lien de thème ; une demande gardée dans un thème non gardé reste, sans thème. |
| "not-a-request needs" | Les besoins que la PO a mis de côté avec « Sans suite ». La boîte de dialogue nomme encore cette ligne "not-a-request needs". Ils restent à l'écart. |
| "later needs" | Les besoins que la PO a mis de côté avec « Plus tard ». Ils restent à l'écart. |
| "frozen readings" | Les retours dont la lecture est celle de la PO. Chaque opération de la PO sur un besoin (le reformuler, le scinder, le fusionner, l'ajouter, le supprimer, le ranger) fige la lecture de son retour : une réinitialisation depuis la lecture ne vide jamais une demande gardée ni ne perd un besoin écrit par la PO. Un retour qui porte un besoin gardé est figé aussi. |
| "out-of-analysis feedback" | Les retours que la PO a sortis de l'analyse avec « Hors analyse ». La ligne n'est jamais supprimée par une réinitialisation ; seule celle qui oublie les décisions de la PO la ramène. |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Ce qu'une réinitialisation efface et garde
  accDescr: Une réinitialisation supprime d'abord les tickets de René dans Plane, puis efface scores, stories, preuves, demandes et thèmes dans la base. Depuis la lecture, elle efface aussi les lectures et les vecteurs. Les retours, comptes, exécutions, appels au modèle et conversations sont gardés, ainsi que les décisions de la PO sauf si l'option est cochée.
  reset[Reset analysis]
  plane[Tickets de René dans Plane<br/>supprimés en premier]
  derived[Scores, stories, preuves,<br/>demandes, thèmes<br/>effacés]
  readings[Besoins, lectures, vecteurs<br/>effacés depuis la lecture seulement]
  base[Retours, comptes, exécutions,<br/>appels au modèle, conversations<br/>gardés]
  decisions[Les décisions de la PO<br/>gardées sauf case cochée]
  reset --> plane --> derived
  reset --> readings
  reset --> base
  reset --> decisions
  class reset po
  class plane ext
  class derived,readings step
  class base src
  class decisions po
```

<figcaption>Plane passe en premier : s'il est injoignable, la réinitialisation s'arrête avant de toucher la base.</figcaption>
</figure>

## L'option "Also forget the PO's decisions"

La case "Also forget the PO's decisions" est décochée par défaut. Sa description dans la boîte dit : "Off: the themes and requests she renamed, merged, moved or placed needs into stay as she left them, and the needs she marked « Pas une demande » stay aside. On: they are cleared too, like everything else." Les mots de la boîte datent d'avant les marques plus fines : "kept" couvre les six décisions listées sous "Keeps" (les besoins mis de côté avec « Sans suite » ou « Plus tard » et les retours sortis de l'analyse avec « Hors analyse » restent aussi à l'écart).

Quand la case est cochée :

- les six lignes "PO-kept themes", "PO-kept requests", "not-a-request needs", "later needs", "frozen readings" et "out-of-analysis feedback" passent de "Keeps" à "Clears" ;
- les six marques sont effacées en premier, puis les mêmes instructions effacent toutes les lignes : rien de ce que la PO a façonné ne survit ;
- avec "From reading", chaque retour est relu, et la phrase de la boîte compte donc tous les retours et non plus tous sauf les lectures figées.

Écrit : case cochée, efface aussi les marques de la PO sur les thèmes, demandes, besoins et lectures.

## Comment une réinitialisation s'exécute

Une réinitialisation tourne en arrière-plan et répond aussitôt avec son identifiant d'exécution. Elle a deux nœuds, `plane` puis `database`, suivis dans la vue en direct de la page Analysis et dans la page Runs.

| Règle | Comportement |
|---|---|
| Une exécution à la fois | Une réinitialisation est refusée tant qu'une autre exécution est en cours (seed, ingest, analysis, prioritize, un lot de stories, une autre réinitialisation) : le bouton affiche "Reset analysis refused. HTTP 409: ..." avec le nom du graphe en cours. Analysis et Prioritize sont refusés pendant une réinitialisation. |
| Plane d'abord | Si Plane est illisible ou si une suppression échoue, l'exécution échoue là et la base n'est pas touchée. |
| Une transaction | La partie base de données est une seule transaction. |
| Trace | L'exécution est stockée comme graphe `reset` avec les comptes de ce qu'elle a effacé ; le flux Activity reçoit un événement `analysis.reset` avec la portée et les comptes. |

Quand l'exécution se termine, le bloc Runner affiche "Reset from grouping" ou "Reset from reading", puis ", the PO's decisions kept," ou ", the PO's decisions forgotten,", la durée et "Next: Analysis, then Prioritize.", suivis d'un compte par ligne effacée (par exemple "plane work items −2"). Dans l'historique, la colonne "what it did" affiche "from grouping, N themes, N requests, N Plane items cleared" (plus "N readings" depuis la lecture).

Points d'accès : `GET /console/reset` (aperçu), `POST /console/reset` avec `{scope, forget_po}` (202 et l'identifiant d'exécution), `GET /console/reset/run` (la dernière réinitialisation de ce processus de l'API et si elle tourne), `GET /runs/{id}/trace` (la trace en direct).

## Ensuite : l'Analyse, puis la Priorisation

Une réinitialisation laisse le pipeline avant l'Analyse. Pour reconstruire, dans l'ordre :

1. Lancer "Analysis" sur la page Analysis. Elle lit les retours pas encore lus, regroupe les besoins en demandes et les demandes en thèmes. Voir [Analysis](/fr/console/analysis/).
2. Lancer "Prioritize" sur la page Prioritize. Elle juge l'Impact, calcule le RICE par le code, propose le MoSCoW et écrit le rang. Voir [Prioritize](/fr/console/prioritize/). Une analyse qui crée ou modifie des demandes lance aussi toute seule une exécution de priorisation.

Les stories ne sont pas reconstruites par une réinitialisation : elles sont rédigées de nouveau depuis l'application une fois le plan en place.

## Équivalent make

`make reanalyze [SCOPE=grouping|reading] [FORCE=1]` exécute le même code depuis l'hôte. Il affiche le même aperçu, demande de taper "reanalyze" pour confirmer (`FORCE=1` saute la question), puis efface. Il est refusé tant qu'une exécution est en cours. L'option d'oubli des décisions de la PO n'a pas de variable make ; le module accepte `--forget-po` quand on l'appelle directement avec `python -m app.console.reset`.

Source : `web/app/console/runs/reset-dialog.tsx`, `web/app/console/runs/runner.tsx`, `api/app/console/reset.py`, `api/app/domain/reset.py`, `api/app/changes/keep.py`
