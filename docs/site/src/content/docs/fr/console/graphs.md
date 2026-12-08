---
title: Graphes
description: "L'onglet « Graphs » : chaque graphe LangGraph tel que le code compilé le décrit, ses étapes nommées verbe + objet, et le prompt que chaque étape envoie."
sidebar:
  order: 3
---

L'onglet « Graphs » de la page Runs (`/console/runs?tab=graphs`) montre chaque graphe que l'API fait tourner, une
carte par graphe : son nom, son nombre d'étapes, une ligne sur son rôle, son diagramme, les fichiers de prompt que
chaque étape envoie au modèle (avec un lien vers [Prompts](/fr/console/prompts/)), et son dernier passage.

**Le diagramme ne peut pas s'écarter du code.** Il n'est pas dessiné à la main : l'API demande à chaque graphe compilé
sa propre description (`get_graph()`), renvoie ses étapes, ses arêtes et son texte Mermaid (`GET /console/graphs`,
`api/app/console_graphs.py`), et le navigateur le dessine. Une flèche en pointillés est décidée pendant le passage par
une fonction de routage. Quand le nœud d'un passage est lui-même un graphe (la nouvelle analyse), le dessin l'ouvre et
montre ses étapes internes, celles que nomme la trace en direct (`api/app/graphs/drawing.py`).

## Un seul nom par étape

Chaque étape est nommée pour ce qu'elle fait et sur quoi, dans les mots du produit : `read_feedback`,
`assess_impact`, `rank_requests`, jamais un verbe seul ni une technique ([ADR-053](/fr/core/decisions/)). Une étape
est enregistrée comme sa propre fonction : le nom dans le code est le nom dans la trace, le journal des appels, les
statistiques d'étapes, cet onglet et ce site. Les graphes des stories et du chat gardent leurs noms d'origine : une
story en pause ou une conversation enregistrée se souvient de ses étapes par leur nom.

## Les graphes à ce stade

| Graphe | Étapes, dans l'ordre | Étapes qui appellent le modèle |
|---|---|---|
| `ingest` | `fetch_mailpit`, `fetch_plane_intake`, `fetch_plane_comments`, `fetch_storage_drops` (en parallèle), `normalize_messages`, `drop_duplicates`, `save_feedback`, `attribute_relayed`, `archive_payloads` | aucune |
| `analyze` | `load_unread_feedback`, `read_feedback`, `check_readings`, `embed_needs`, `save_readings`, puis `plan_requests`, `group_themes` | `read_feedback` |
| `prioritize` | `load_requests`, `select_evidence`, `assess_impact`, `score_rice`, `propose_moscow`, `rank_requests`, `explain_ranks`, `save_scores` | `assess_impact`, `propose_moscow`, `explain_ranks` |
| `stories` | `load_request`, `draft`, `invest_critic`, `revise`, `estimate`, `review` (la pause du PO), puis `approve`, `push_to_plane`, `export` ou `reject` | `draft`, `invest_critic`, `revise`, `estimate` |
| `assistant` | `prepare`, puis `agent` et `tools` à tour de rôle (un outil de lecture par tour, 4 tours au plus), puis `answer` | `agent`, `answer` |
| `seedgen` | `plan`, `context`, `invent_companies`, `draft`, `check`, `write` | `invent_companies`, `draft` |
| `questiongen` | `read_state`, `pick_subjects`, `write_questions`, `save_set` | `write_questions` |
| `analyze_v1` | l'analyse précédente, gardée compilée jusqu'à ce que la nouvelle la remplace | `read_feedback`, `name_themes`, `match_to_backlog`, `write_requests` |

`seedgen` et `questiongen` sont des outils de la console, pas des graphes de René : voir
[Générateur de retours](/fr/console/generator/) et [Jeux de questions](/fr/console/question-sets/). Trois passages que
lance le lanceur ne sont pas des graphes LangGraph, mais sont enregistrés et tracés de la même façon, avec leurs
propres étapes : le seed (une étape par cible : comptes, stockage, Mailpit, Plane), l'effacement (`plane`, puis
`database`) et l'index de connaissances (`read_sections`, `embed_sections`, `save_sections`).

## Le nouveau passage d'analyse

L'analyse est en cours de reconstruction autour du **besoin** : une chose que le produit devrait faire ou cesser de
faire, lue dans un retour, avec ses propres citations exactes et son propre vecteur (analyse v2, ADR-057, proposée).
Le passage `analyze` que lance la console a trois stades, chacun un graphe à part entière : lecture, demandes,
thèmes. **Seul le stade de lecture est construit.** Les stades des demandes et des thèmes ne font que passer pour
l'instant : le passage lit, puis se termine sans regrouper.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le passage analyze à ce stade
  accDescr: Le stade de lecture charge les retours non lus, fait lire par le modèle le paquet suivant de 25 retours, un appel chacun, vérifie les lectures dans le code, calcule le vecteur de chaque besoin, et enregistre le paquet. Il boucle jusqu'à ce que tout soit lu, puis passe la main aux stades des demandes et des thèmes, qui ne font que passer pour l'instant. Si le fournisseur ou le serveur de modèles s'arrête, le passage enregistre ce qu'il a lu et se termine sans regrouper.
  load[load_unread_feedback]
  read[read_feedback<br/>un appel par retour]
  check[check_readings<br/>code]
  embed[embed_needs]
  save[save_readings<br/>paquet suivant de 25]
  model[Modèle de chat]
  server[Serveur de modèles<br/>vecteurs]
  requests[plan_requests<br/>pas encore construit]
  themes[group_themes<br/>pas encore construit]
  load --> read --> check --> embed --> save
  save -- reste à lire --> read
  save -- tout est lu --> requests --> themes
  read <--> model
  embed <--> server
  class load,read,check,embed,save step
  class requests,themes src
  class model,server ext
```

<figcaption>Le stade de lecture boucle par paquets ; les deux stades de regroupement attendent d'être construits.</figcaption>
</figure>

- `load_unread_feedback` : les retours jamais lus (ou un échantillon choisi), chaque commentaire avec le titre du work
  item sous lequel il est posté.
- `read_feedback` (modèle) : un appel par retour, par paquets de 25 ; une relance nourrie des objections du code ; un
  retour invalide deux fois reste non lu ; un fournisseur injoignable arrête le passage.
- `check_readings` (code) : chaque citation doit être une copie exacte du texte, les besoins en double sont
  fusionnés, les noms de modules inconnus sont effacés.
- `embed_needs` : un vecteur par besoin et par retour, par le moteur de vecteurs configuré (le serveur de modèles
  auto-hébergé par défaut, jamais une API cloud) ; le serveur éteint, le passage s'arrête.
- `save_readings` : besoins, colonnes dérivées et vecteurs en une transaction, puis le paquet suivant. Un passage qui
  s'arrête enregistre d'abord : le travail du modèle n'est jamais perdu, et rien n'est regroupé sur un ensemble
  partiel.

Code : `api/app/analysis/graphs/pipeline.py` (le passage) et `read_feedback.py` (le stade de lecture).
