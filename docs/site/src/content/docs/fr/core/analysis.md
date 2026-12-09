---
title: "Le graphe d'analyse"
description: "Comment le graphe analyze et ses sous-graphes lisent, vérifient et regroupent les retours en demandes et en thèmes, et comment fonctionne l'analyse guidée."
sidebar:
  order: 60
---

Cette page décrit comment René transforme les retours stockés en besoins, en demandes et en thèmes : le graphe `analyze` et ses quatre étapes, puis le graphe d'analyse guidée, qui fait la même chose un retour à la fois, la PO décidant. Elle s'adresse aux développeurs et aux relecteurs techniques. Le modèle lit et écrit ; le code vérifie chaque citation, regroupe par vecteurs et compte.

L'unité d'analyse est le **besoin** : une chose que le produit doit faire ou cesser de faire, lue dans un retour, avec ses propres citations textuelles et son propre vecteur. Un retour peut contenir plusieurs besoins : un message qui demande deux choses alimente deux demandes. Une **demande** est une fonctionnalité ou un bug que un ou plusieurs besoins réclament ; un **thème** est un groupe de demandes voisines. Un retour n'atteint une demande ou un thème que par ses besoins.

## Le graphe analyze

`analyze` est un run unique, avec un seul identifiant de run et une seule trace, dont les nœuds sont quatre étapes compilées. Une étape qui s'arrête (le fournisseur, le serveur de modèles ou l'index du wiki est injoignable) met fin au run : rien n'est regroupé sur un ensemble partiel.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe analyze
  accDescr: Les retours non lus passent par quatre étapes dans l'ordre. La lecture transforme chaque retour en besoins. La vérification juge chaque besoin au regard du wiki de Cadenza. La planification regroupe les besoins ouverts en demandes et les rapproche du backlog Plane. Le regroupement range les demandes en thèmes et les nomme. Toute étape qui s'arrête met fin au run.
  feedback[Retours non lus]
  read[read_new_feedback<br/>besoins, vérifiés, vectorisés]
  ground[ground_needs<br/>jugés au regard du wiki]
  plan[plan_requests<br/>demandes, rapprochées du backlog]
  themes[group_themes<br/>thèmes, nommés]
  feedback --> read --> ground --> plan --> themes
  class feedback src
  class read,ground,plan,themes step
```

<figcaption>Quatre étapes dans l'ordre ; chacune tourne aussi seule, et un arrêt met fin au run pour que rien ne soit regroupé sur un ensemble partiel.</figcaption>
</figure>

`POST /analysis/run` et `make analysis` lancent le graphe. Quand une analyse se termine après avoir créé ou modifié des demandes, un run de priorisation démarre à sa suite. Un run dont les entrées sont inchangées ne regroupe rien et n'appelle aucun modèle.

## Lecture

Étapes : `load_unread_feedback`, `read_feedback` (modèle), `check_readings` (code), `embed_needs` (serveur de modèles), `save_readings`, répétées par lot de 25 retours.

- Un appel au modèle par retour. Le modèle renvoie de 0 à 6 besoins. Chaque besoin a de 1 à 3 citations copiées du texte, un énoncé court en français, un genre (`feature` ou `bug`) et le module de Cadenza concerné ; le retour reçoit aussi une langue, un sentiment, une urgence et un drapeau lorsqu'il tente de donner des instructions au modèle. Un retour sans besoin reçoit une nature à la place : question, compliment ou autre.
- Le code vérifie ensuite la réponse au regard du texte. Un besoin dont aucune citation n'est une copie des mots du client est refusé et renvoyé au modèle lors de l'unique nouvelle tentative. Une citation isolée qui n'est pas une copie est écartée et comptée. Les besoins ayant le même énoncé sont fusionnés, et un module absent du catalogue est effacé.
- Chaque besoin est vectorisé à partir de son énoncé et de ses citations, et chaque retour à partir de son propre texte, sur le serveur de modèles. Un commentaire placé sous un work item Plane est lu avec le titre de cet item comme contexte délimité, car « Pareil chez nous » ne nomme aucun sujet par lui-même.
- Un élément qui reste invalide après la nouvelle tentative demeure non lu pour le run suivant. Si le serveur de modèles est éteint, les lectures sont enregistrées sans vecteurs et le run s'arrête avant le regroupement.

Un retour que les changements de la PO ont figé (voir [Changements et annulation](/fr/core/changes/)) n'est jamais relu.

## Vérification

Étapes : `load_ungrounded_needs`, `retrieve_sections`, `judge_needs` (modèle), `save_groundings`.

La **vérification** confronte chaque besoin à la documentation de Cadenza. Le code vectorise le besoin comme une requête et récupère ses 4 sections de wiki les plus proches, dans le wiki français uniquement. Le modèle juge le besoin au regard de ces sections et rend un verdict :

| Verdict | Sens | Devient une demande |
|---|---|---|
| `exists` | La documentation dit que la capacité existe | non |
| `shipped` | Une note de version dit qu'elle est livrée | non |
| `known_limit` | La documentation la liste comme limite connue | oui, comme fonctionnalité |
| `defect` | Une capacité documentée qui échoue | oui, comme bug |
| `new` | Rien dans la documentation | oui |

Un besoin dont la meilleure section score sous un seuil de 0,45 est tranché par le code, sans appel au modèle : `defect` s'il a été lu comme un bug, sinon `new`. Le seuil ne fait qu'économiser des appels ; le modèle juge toujours tout ce qui le dépasse. Chaque verdict garde les identifiants des sections sur lesquelles il repose. La vérification redérive aussi le genre du retour lui-même : un retour dont chaque besoin trouve sa réponse dans la documentation se lit comme une question.

## Demandes

Étapes : `load_open_needs`, `attach_to_requests`, `group_new_needs`, `write_requests` (modèle), `match_to_backlog` (présélection par le code, jugement du modèle), `save_requests`.

- Un besoin ouvert est un besoin qui a un vecteur, aucune demande, et un verdict qui réclame quelque chose (`known_limit`, `defect`, `new`).
- `attach_to_requests` (code) : un besoin ouvert rejoint la demande enregistrée de son genre dans laquelle le regroupement l'aurait fusionné, ce qui conserve le titre de la demande pendant que ses preuves s'accumulent.
- `group_new_needs` (code) : les autres sont regroupés par genre, par classification à liaison moyenne sur la distance cosinus, arrêtée à 0,395.
- `write_requests` (modèle) : un appel par groupe écrit la demande à partir de tous ses énoncés. Un groupe de faible cohésion (sous 0,85) est présenté au modèle sous forme de paquets de besoins quasi identiques, et le modèle le partitionne en 1 à 4 demandes ; le code vérifie que la partition couvre chaque paquet exactement une fois, et la complète si la nouvelle tentative échoue.
- `match_to_backlog` : le code présélectionne les 5 work items Plane les plus proches de la demande au-dessus d'une similarité de 0,60, plus l'item sous lequel se trouve un commentaire ; le modèle juge comment chaque candidat se rapporte au besoin ; le code décide. Le résultat et ses raisons sont stockés avec la demande. Si Plane est injoignable, les demandes sont enregistrées sans rapprochement et le run suivant les rapproche.

Le texte d'un retour signalé n'atteint jamais un prompt ; ses besoins sont placés par le code dans la demande rédigée la plus proche.

## Thèmes

Étapes : `load_unthemed_requests`, `assign_to_themes`, `group_new_themes`, `name_themes` (modèle), `save_themes`.

- `assign_to_themes` (code) : une demande rejoint le thème enregistré dans lequel le regroupement l'aurait fusionnée (similarité d'au moins 0,78) ; le thème garde son nom, y compris celui donné par la PO.
- `group_new_themes` (code) : les autres, tous genres confondus, par liaison moyenne à la distance 0,22. Un groupe exige au moins 2 demandes ou 4 retours, sinon ses demandes restent sans thème pour le run suivant.
- `name_themes` (modèle) : un appel par nouveau groupe écrit un libellé, un résumé et de 1 à 4 problèmes utilisateur. Le code vérifie que le libellé diffère des autres et ne contient aucun chiffre que le modèle n'a pas reçu ; un groupe encore sans nom après la nouvelle tentative n'est pas enregistré.
- `save_themes` : une transaction écrit les thèmes, le thème de chaque demande et les liens dérivés retour-vers-thème.

Un thème est son identifiant de ligne : les identifiants, les noms et les liens survivent à l'arrivée de nouvelles données.

## Le graphe d'analyse guidée

L'analyse guidée place les nouveaux retours un par un, la PO décidant de chaque placement. Elle lit de la même façon et utilise les mêmes étapes sur un seul retour, mais le regroupement est une proposition par retour au lieu d'un run par lot.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe d'analyse guidée
  accDescr: La file des retours non lus est chargée et le retour suivant est choisi. Il est lu, vérifié et ses besoins sont placés. Chaque placement devient une proposition ; la PO la décide, et le graphe passe à la proposition suivante ou au retour suivant. La PO peut mettre la session en pause, qui se met aussi en pause quand le serveur de modèles cesse de répondre.
  queue[load_queue<br/>pick_feedback]
  read[read_feedback<br/>ground_needs]
  place[place_needs<br/>propose_placement]
  decide[La PO décide<br/>await_decision]
  apply[apply_decision]
  pause[pause_session]
  queue --> read --> place --> decide --> apply
  apply --> place
  apply --> queue
  read -.-> pause
  apply -.-> pause
  class queue,read,place,apply step
  class decide,pause po
```

<figcaption>Chaque placement attend la PO à une interruption ; une pause reprend là où elle s'est arrêtée.</figcaption>
</figure>

- `load_queue` et `pick_feedback` (code) listent les retours non lus, du plus ancien au plus récent, et prennent le suivant ; un retour sans rien à proposer est passé, au plus 3 dans une même étape avant que la session se mette en pause et que le panneau la reprenne.
- `read_feedback` et `ground_needs` exécutent les étapes ci-dessus sur ce seul retour, avec les mêmes prompts, les mêmes vérifications et les mêmes nouvelles tentatives.
- `place_needs` (code, et le modèle pour une nouvelle demande) transforme les besoins ouverts du retour en brouillons : un besoin vers une demande enregistrée, ou une nouvelle demande rédigée par le modèle.
- `propose_placement` écrit le brouillon suivant comme une proposition via le service de changements.
- `await_decision` est un `interrupt()` et rien d'autre. `apply_decision` applique le choix de la PO (appliquer, modifier le titre d'une nouvelle demande, ignorer), passe le reste du retour, ou met en pause.
- `pause_session` est un `interrupt()` que « Reprendre » relance là où la session s'est arrêtée.

Seul `apply_decision` écrit des données que la PO façonne, et seulement à sa reprise. Le modèle ne reprend jamais rien : ce sont les boutons du panneau qui le font, et les messages du chat que le code lit. Routes : `GET /analysis/guided`, `POST /analysis/guided/start`, `/decision` et `/resume`.

## Constantes

| Constante | Valeur | Où |
|---|---|---|
| Retours par lot | 25 | `analysis/context.py` |
| Besoins par retour, citations par besoin | 0 à 6, 1 à 3 | `analysis/reading/schema.py` |
| Sections de wiki par besoin, seuil de similarité | 4, 0,45 | `analysis/grounding/retrieve.py` |
| Distance de regroupement des besoins, similarité de rattachement | 0,395, 0,605 | `analysis/requests/group.py` |
| Cohésion sous laquelle le modèle partitionne un groupe | 0,85 | `analysis/requests/group.py` |
| Taille de la présélection du backlog et seuil | 5, 0,60 | `domain/requests.py` |
| Distance de regroupement des thèmes, similarité de rattachement | 0,22, 0,78 | `analysis/themes/group.py` |
| Retours minimum pour un thème | 4 | `domain/clustering.py` |
| Retours passés en une étape guidée | 3 | `analysis/guided/graph.py` |

## À lire aussi

- [Ingestion](/fr/core/ingest/) : d'où viennent les retours non lus.
- [Le graphe de priorisation et le plan](/fr/core/prioritization/) : ce qui classe ensuite les demandes.
- [Index de connaissances](/fr/core/knowledge/) : la recherche par laquelle passe la vérification.
- [Changements et annulation](/fr/core/changes/) : comment les changements de la PO interagissent avec un nouveau run.
- [Comprendre les retours](/fr/method/understanding-feedback/) : le même flux expliqué comme une méthode.
