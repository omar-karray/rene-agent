---
title: "Graphes et exécutions"
description: "Comment René utilise LangGraph : les graphes, les noms d'étapes, l'enregistrement des exécutions, les traces, la vivacité et la sortie structurée avec sa reprise."
sidebar:
  order: 40
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Les graphes du produit

<!-- to write: table: graph, entry, interrupt? -->

## Les noms d'étapes

<!-- to write: naming rule -->

## Comment une exécution est enregistrée

<!-- to write: recording -->

## La trace et le journal des appels

<!-- to write: trace, calls -->

## Vivacité

<!-- to write: how -->

## Sortie structurée et reprise

<!-- to write: validation, one retry -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Le travail de René est fait par cinq graphes LangGraph dans l'API. Quatre sont des **workflows**, aux étapes fixes où
le code et le modèle se relaient ; seul l'assistant de conversation choisit ses propres outils. Ce partage est voulu :
des étapes fixes sont prévisibles, testables et tiennent sur un modèle local, et le libre choix des outils est réservé
à la conversation ([ADR-002](/fr/core/#lagent)). Une mesure ponctuelle l'appuie : un agent libre à qui l'on
confiait le même travail a donné les bons identifiants mais, à chacun de ses 3 passages, 3 de ses 5 scores RICE ne
correspondaient pas à ses propres facteurs ; le workflow les calcule dans le code.

Commun à tous les graphes :

- **Les étapes sont nommées verbe + objet** dans les mots du produit (`read_feedback`, `score_rice`, `push_to_plane`),
  le même nom dans le code, les traces, la console et ces pages ([ADR-053](/fr/core/#la-confiance-et-la-démo)).
- **Les dépendances arrivent dans le contexte du passage** (magasins, clients, routeur de modèles) : les tests
  exécutent exactement le même graphe sur des doublures en mémoire et de faux modèles, hors ligne.
- **Chaque passage est enregistré** : une ligne `run` avec son fournisseur et son modèle, les étapes et leurs durées,
  chaque appel au modèle, et une trace en direct que suit la console. Une étape du modèle qui perd son fournisseur
  arrête le passage là où il en est, en gardant ce qui est fait : classer la moitié d'un backlog induirait en erreur.

| Graphe | De → vers | Étapes du modèle | Lancé depuis |
|---|---|---|---|
| `ingest` | quatre canaux → lignes `feedback` | aucune | console, `make ingest`, `POST /ingest/run` |
| `analyze` | retours → besoins → demandes → thèmes | lecture, rédaction, nommage, jugement du backlog | console, `make analysis`, `POST /analysis/run` |
| `prioritize` | demandes → notées, classées, expliquées | impact, plafond MoSCoW, justification | l'écran « Priorisation », la console |
| `stories` | une demande → une story dans Plane | rédaction, critique, révision, estimation | le PO, sur une demande ou depuis la conversation |
| `assistant` | une question → une réponse vérifiée | choix d'outil, réponse | la conversation « Demander à René » |

#### Collecte

Quatre récupérations tournent en parallèle (Mailpit, l'Intake de Plane, les commentaires Plane, les dépôts in-app dans
le stockage), puis `normalize_messages` → `drop_duplicates` → `save_feedback` → `attribute_relayed` →
`archive_payloads`. Aucun modèle n'intervient. Une source en échec note son erreur et ne rend rien ; les autres canaux
sont tout de même collectés, et le passage suivant récupère ce qui manque. Le passage est idempotent : un retour est
unique par canal et identifiant de source, et les mêmes mots du même auteur ne sont gardés qu'une fois
([ADR-028](/fr/core/#les-données)). Un message écrit par l'équipe de Cadenza qui nomme un seul compte client
est rattaché à ce compte et marqué comme relayé ([ADR-040](/fr/core/#la-confiance-et-la-démo)).

#### Analyse

L'analyse est en cours de reconstruction (v2). La version 1 lisait **un** type et **un** besoin par retour : un
message qui demandait deux choses n'alimentait qu'une seule demande. En v2, l'unité est le **besoin** : une chose que
le produit devrait faire ou cesser de faire, lue dans un retour, avec ses propres citations mot pour mot et son propre
vecteur. Un retour n'atteint une demande ou un thème qu'à travers ses besoins. Le passage (`analyze`) a trois étapes,
chacune un graphe qui tourne aussi seul.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le passage d'analyse
  accDescr: Les retours non lus sont chargés ; le modèle lit chaque retour en 0 à 6 besoins ; le code vérifie que chaque citation est une copie mot pour mot du texte du client ; le serveur de modèles calcule le vecteur de chaque besoin ; les lectures sont enregistrées, 25 retours par lot, et la boucle prend le lot suivant. Une fois tout lu, l'étape des demandes regroupe les besoins en demandes et l'étape des thèmes regroupe les demandes en thèmes ; ces deux étapes sont en construction.
  unread[Retours non lus]
  load[load_unread_feedback]
  read[read_feedback<br/>modèle : 0 à 6 besoins]
  check[check_readings<br/>code : citations mot pour mot]
  embed[embed_needs<br/>serveur de modèles]
  save[save_readings<br/>25 par lot]
  requests[plan_requests<br/>besoins en demandes<br/>en construction]
  themes[group_themes<br/>demandes en thèmes<br/>en construction]
  unread --> load --> read --> check --> embed --> save
  save -- lot suivant --> read
  save -- tout est lu --> requests --> themes
  class unread src
  class load,read,check,embed,save,requests,themes step
```

<figcaption>Le modèle lit, le code vérifie chaque citation, et rien n'est regroupé avant que tout soit lu.</figcaption>
</figure>

**Lecture** (construite ; première lecture en direct le 2026-12-07). Un appel au modèle par retour, le réglage que les
évaluations ont mesuré comme le meilleur sur le modèle local. Le modèle rend 0 à 6 besoins, chacun avec 1 à 3
citations, un énoncé dans les mots français de René, un type (`feature` ou `bug`) et le module de Cadenza concerné ;
un retour sans besoin reçoit à la place une nature (question, éloge…). Le code vérifie ensuite la réponse contre le
texte : un besoin dont aucune citation n'est une copie des mots du client est refusé et renvoyé lors de l'unique
nouvelle tentative ; une citation isolée qui n'est pas une copie est retirée et comptée ; les besoins au même énoncé
sont fusionnés ; un module inconnu est effacé. Le vecteur de chaque besoin est calculé sur son énoncé et ses
citations ; celui de chaque retour sur son seul texte. Un commentaire sous un work item de Plane est lu avec le titre
de ce work item comme contexte délimité, puisque « Pareil chez nous » ne nomme aucun sujet propre. Un retour invalide
deux fois reste non lu pour le passage suivant ; le serveur de modèles éteint, les lectures sont enregistrées sans
vecteurs et le passage s'arrête avant le regroupement.

**Demandes et thèmes** (en construction). Le code regroupera les besoins ouverts en demandes d'après leurs vecteurs, et
le modèle rédigera chaque demande à partir de tous ses énoncés ; chaque demande est ensuite rapprochée du backlog Plane
par une liste courte calculée par le code et un modèle juge ([ADR-037](/fr/core/#les-données)). Le code
regroupera les demandes en thèmes et le modèle les nommera. Tant que ces deux étapes ne sont pas livrées, les demandes
et les thèmes de la base sont ceux de la version 1, qui reste lançable (`make analyze`) jusqu'à la bascule.

#### Priorisation

Le code et le modèle se relaient ; chaque nombre vient du code ([ADR-003](/fr/core/#lagent),
[ADR-034](/fr/core/#lagent)).

| Étape | Qui | Ce qu'elle fait |
|---|---|---|
| `load_requests` | code | Les demandes candidates et leurs preuves |
| `select_evidence` | code | Ce que le modèle peut lire par demande : des retours qui comptent pour le score, jamais un retour signalé, un par compte à tour de rôle |
| `assess_impact` | modèle | Un niveau d'Impact selon la grille de la stratégie, avec preuves citées, et un effort en taille de T-shirt |
| `score_rice` | code | Reach (comptes distincts), Confidence, Effort, RICE, dans `app/prioritization/rules/scoring.py` |
| `propose_moscow` | modèle | Un plafond MoSCoW tiré de la stratégie et des faits, sans texte client |
| `rank_requests` | code | Le rang, le quadrant valeur/effort, la règle de capacité avec les Must d'abord ([ADR-035](/fr/core/#lagent)) |
| `explain_ranks` | modèle | Une justification de 3 à 5 phrases à partir des faits calculés ; chaque chiffre y est vérifié |
| `save_scores` | code | Les jugements du modèle, une ligne par demande |

Après le passage, l'écran « Priorisation » reclasse par le code à chaque lecture, avec les corrections du PO et
l'éventuelle lentille stratégique, sans rappeler le modèle ([ADR-039](/fr/core/#lagent)). Les bugs n'ont pas
de score RICE : ils vont à un tri par gravité calculé par le code ([ADR-042](/fr/core/#lagent)).

#### Stories

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe des stories
  accDescr: Une demande est chargée ; le modèle rédige une story ; un critique INVEST la relit et une story en échec est révisée, deux fois au plus ; le modèle estime ses points par rapport à des stories de référence. Le graphe s'arrête alors à interrupt() pour le PO, qui valide, rejette ou demande une nouvelle rédaction. C'est seulement après la validation que la story est envoyée dans Plane, en un seul work item.
  load[load_request]
  draft[draft<br/>modèle]
  critic[invest_critic<br/>modèle]
  revise[revise<br/>deux fois au plus]
  estimate[estimate<br/>modèle]
  review[Le PO relit<br/>interrupt]
  approve[approve<br/>code]
  push[push_to_plane<br/>code, idempotent]
  plane[Work item Plane]
  reject[reject]
  load --> draft --> critic --> estimate --> review
  critic -- échoue --> revise --> critic
  review -- valide --> approve --> push --> plane
  review -- rejette --> reject
  review -- nouvelle rédaction --> draft
  class load,draft,critic,revise,estimate,approve,push,reject step
  class review po
  class plane ext
```

<figcaption>Le graphe s'arrête au PO ; seule une validation le relance vers Plane.</figcaption>
</figure>

- **La pause est réelle.** `review` contient un `interrupt()` et rien d'autre. Pendant l'attente, le fil est enregistré
  dans Postgres : il survit à un redémarrage, et la réponse du PO le reprend plus tard
  ([ADR-008](/fr/core/#lagent), [ADR-038](/fr/core/#lagent)).
- **Le PO modifie les mots, pas les preuves.** À la validation, le texte modifié par le PO est gardé, mais les
  identifiants des preuves restent ceux que le code a posés.
- **Une story, un work item.** L'envoi porte une source et un identifiant externes (`story-<id>`) ; il cherche d'abord
  le work item, et le 409 de Plane sur un doublon rend l'existant. Un plantage suivi d'une relance ne crée jamais un
  second work item. La story validée est aussi exportée en Markdown dans le stockage.
- **Les aides ne bloquent jamais.** Une critique, une révision ou une estimation qui échoue est notée sur la story, qui
  atteint quand même le PO, sans cette aide ([ADR-044](/fr/core/#lagent)). Une demande faite surtout de bugs
  est refusée : les bugs vont au tri, pas dans des stories.

#### L'assistant

La conversation est une petite boucle écrite à la main plutôt qu'un agent tout fait : chaque appel passe ainsi par la
même couche LLM, et des vérifications du code se placent dans la boucle ([ADR-045](/fr/core/#lagent)) :
`prepare` → `agent` ⇄ `tools` (un outil par tour, 4 tours au plus) → `answer`.

- **`prepare`** (code) ajoute le message du PO et des notes de confiance (la page, la sélection, où en est chaque story
  de la conversation), puis va chercher les objets que nomme le message, comme « demande 34 » ou « #397 », avant que le
  modèle soit sollicité ([ADR-054](/fr/core/#lagent)).
- **`agent`** (modèle) choisit un outil par l'appel d'outils natif ; ses arguments sont validés par le code, avec une
  nouvelle tentative pour un appel invalide.
- **`tools`** (code) exécute l'outil et enveloppe son résultat comme une donnée délimitée.
- **`answer`** (modèle) rédige une réponse structurée, diffusée à l'écran. Le code refuse une référence que les outils
  n'ont pas montrée et un chiffre que le modèle n'a pas lu ; une nouvelle tentative, puis une réponse écrite par le code
  qui liste ce que les outils ont trouvé.

Il a 13 outils : 12 qui ne font que lire (chercher et compter les retours, les thèmes, le classement, n'importe quel
objet par sa référence, le backlog, le wiki de Cadenza, ce site de documentation, les modules du produit, les comptes,
le tri des bugs, les règles de la méthode) et `draft_story`, qui lance le graphe des stories. `draft_story` ne
s'exécute que si le message du PO lui-même demande une story, une fois par tour au plus. **Il n'y a aucun outil
Plane** : une story n'atteint Plane que par la pause du graphe des stories.

#### Hors de René

Deux autres graphes vivent dans l'API comme outils du développeur, jamais appelés par René : le générateur de retours,
qui écrit d'autres retours fictifs ([ADR-050](/fr/core/#lenvironnement-simulé)), et le rédacteur de jeux de
questions, qui prépare des questions pour évaluer l'assistant. Les deux se lancent depuis la [Console](/fr/console/).
