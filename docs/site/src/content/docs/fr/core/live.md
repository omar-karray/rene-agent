---
title: "René en direct : le journal de travail"
description: "Comment chaque étape d'un graphe enregistre ce qu'elle fait à chaque objet, et comment ce journal de travail arrive aux écrans et au chat en vue en direct."
sidebar:
  order: 45
---

Les écrans de la PO montrent René au travail : « lit le retour », puis ce que l'étape a trouvé. Cette vue en direct lit le **journal de travail** : une ligne par objet quand une étape commence dessus et quand elle le termine. Cette page décrit la table, l'écrivain, ce que chaque graphe enregistre et les deux routes qui le servent.

## La table

La table `run_work` contient une ligne par événement d'une étape sur un objet :

| Colonne | Contenu |
|---|---|
| `id` | Le numéro de séquence du flux en direct |
| `at` | Le moment d'écriture |
| `run_id`, `graph`, `step` | Le run, son graphe et l'étape (le nom du nœud, verbe et objet) |
| `kind` | `feedback`, `need`, `request`, `theme`, `story` ou `bug` |
| `object_id` | L'id de l'objet ; vide seulement pour une demande ou un thème pas encore enregistré |
| `draft` | La clé locale au run d'une demande ou d'un thème avant d'avoir un id |
| `phase` | `start`, `end` ou `fail` |
| `outcome` | Le JSON du code : codes, comptes, ids, titres écrits par René |
| `call_seq` | Le `llm_call.seq` de l'appel au modèle qui a servi l'objet, que la console peut ouvrir |

La ligne de l'étape d'enregistrement porte à la fois la clé provisoire et l'id qu'elle est devenue.

## L'écrivain

`api/app/runtime/work.py` définit un port `WorkLog` que les graphes reçoivent dans leur contexte. Un run sans destinataire reçoit un journal nul : le code des nœuds ne demande jamais si quelqu'un écoute. L'écrivain d'un run ajoute seulement à un tampon ; une tâche de fond insère le tampon toutes les 0,25 seconde en une seule requête, et les dernières lignes à la clôture du run. Un run de plusieurs centaines de besoins coûte quelques dizaines d'insertions. L'écriture ne fait jamais échouer le run : une insertion qui échoue est journalisée puis abandonnée. Un objet resté ouvert à la fin du run (fournisseur arrêté, plantage) est clos en `fail` avec la raison `unfinished`.

Les lignes ne contiennent jamais de texte client, de citation, de prompt ni de réponse libre : seulement des clés, des codes, des comptes, des ids et les titres écrits par René. Les écrans lisent les mots dans les objets eux-mêmes.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'une étape de graphe aux écrans
  accDescr: Une étape de graphe indique au journal de travail qu'elle commence et finit sur un objet. L'écrivain regroupe les lignes dans la table run_work toutes les 0,25 seconde. Les routes GET /live/work et GET /live/stream lisent la table et servent les écrans web et le chat.
  step[Étape de graphe]
  log[Écrivain WorkLog<br/>tampon, cycle de 0,25 s]
  table[(run_work)]
  routes[/live/work<br/>/live/stream]
  screens[Écrans et chat]
  step --> log --> table --> routes --> screens
  class table src
  class step,log,routes step
  class screens po
```

<figcaption>Une étape informe le journal, l'écrivain regroupe les lignes dans run_work, et deux routes les servent aux écrans.</figcaption>
</figure>

## Ce que chaque graphe enregistre

| Graphe | Étapes qui écrivent dans le journal |
|---|---|
| Ingest | `save_feedback` : une fin par retour amené, `new` quand le run l'a enregistré, sinon l'id du retour qui le contenait déjà ; un élément récupéré qui n'a pas pu être chargé échoue sous sa clé source |
| Analyse | `load_unread_feedback` (avec la position dans la file `{position, of}`), `check_readings`, `save_readings`, `judge_needs`, `write_requests`, `attach_to_requests`, `save_requests`, `group_new_themes`, `name_themes`, `assign_to_themes`, `save_themes` |
| Analyse guidée | `place_needs`, `explain_routes` |
| Priorisation | `assess_impact`, `propose_moscow`, `explain_ranks`, par demande |
| Stories | `draft`, `invest_critic`, `revise`, `estimate`, par story |

## Les routes

- `GET /live/work?kind=&id=` renvoie l'instantané sur lequel un écran s'ouvre : `now` (les objets sur lesquels une étape en cours travaille), `recent` (les lignes `end` et `fail` des 30 dernières secondes) et `last_id`, d'où le flux reprend. `kind` et `id` restreignent à un genre ou à un objet, comme un panneau interroge son propre objet.
- `GET /live/stream?after=` est un flux d'évènements serveur (`event: work`, l'id de la ligne comme id d'évènement). Il lit la table chaque seconde : un run lancé depuis un autre processus est vu aussi. Une ligne de commentaire toutes les 15 secondes évite que les proxys ferment un flux silencieux, et `Last-Event-ID` reprend après une reconnexion. Sans l'un ni l'autre, il démarre à la ligne la plus récente, sans historique.

Le réducteur côté web est `web/lib/live-work.ts`. Une story en cours de rédaction se voit sur sa demande : la dernière étape en cours parmi le brouillon de la nouvelle story (pas encore d'id, repéré par sa demande) et les étapes des stories enregistrées de la demande (critique, estimation), chacune nommant `request_id` ; le panneau de la demande et sa ligne dans « Demandes » le lisent.

Le chat a son propre flux, `GET /activity/stream?thread=` : il porte les actions que la PO a faites ailleurs, que le chat ouvert de René montre en courtes lignes entre les messages (les mêmes évènements sont relus au rechargement d'une conversation). Voir [Le graphe de l'assistant](/fr/core/assistant/).

## Un seul chemin de rafraîchissement pour toute écriture

Le flux propre à la page est `GET /activity/stream` sans `thread`. En plus de `notice` (un run d'ingestion, d'analyse ou de priorisation est terminé) et de `after` (un changement que la personne connectée a fait ailleurs : un autre onglet, le panneau, le chat, une carte qu'elle a décidée, une étape guidée), il envoie l'évènement **`changed`** : chaque changement appliqué ou annulé et chaque ligne de story qui arrive, part ou change (`story.drafted`, `story.edited`, `story.deleted`, `story.restored`, `story.set_aside`, `story.taken_back`, `story.pushed`), quel qu'en soit l'auteur (René, un run, une autre personne), quand aucune ligne `after` ne le porte déjà. Un évènement `changed` contient l'id d'évènement, son type, l'acteur, l'opération et les clés des objets, jamais de mots (le texte client reste hors du flux). Le web le lit, comme toute autre source, par une seule table, `web/lib/refresh.ts`, qui associe chaque genre d'écriture aux vues qu'elle rafraîchit (Flux, le panneau du retour, la carte des routes, l'historique, les demandes, les thèmes, le plan, les stories, l'accueil, le backlog, les cartes du chat). Un changement de l'analyse rafraîchit toutes les vues ; un renommage, une repriorisation et une ligne de story en rafraîchissent moins. Un test vérifie toute la matrice sources × vues. Aucun écran ne garde de copie des lignes du serveur dans son propre état : le panneau de Flux lit sa ligne par id dans la requête du fil, donc sa ligne d'état suit les données.

## Persistance

`run_work` suit son run : la réinitialisation le garde avec le run et ses appels au modèle, et le bake de démo le sauvegarde et le restaure ([Le monde de démo](/fr/core/demo-world/)).

## Voir aussi

- [Graphes et exécutions](/fr/core/graphs/) : les graphes et l'enregistrement d'un run.
- [Données](/fr/core/data/) : les tables.
- [René au travail](/fr/app/rene-at-work/) : la vue en direct côté PO.
