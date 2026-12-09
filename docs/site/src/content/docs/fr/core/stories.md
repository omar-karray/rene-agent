---
title: "Le graphe des stories"
description: "Comment le graphe des stories rédige, contrôle et révise une story, s'arrête pour la relecture et pousse la story approuvée dans Plane."
sidebar:
  order: 80
---

Cette page décrit le graphe `stories` : comment une demande devient une user story, comment le graphe s'arrête pour la PO, et comment une story approuvée devient un work item dans Plane. Elle couvre aussi le graphe de lot qui rédige le haut du plan. Elle s'adresse aux développeurs et aux relecteurs techniques. Le modèle rédige, critique et estime ; le code sélectionne la preuve, décide des boucles, construit la charge utile Plane et est le seul chemin vers Plane.

Une **story** est une user story rédigée à partir d'une demande : une phrase en trois parties, un problème et 2 à 5 critères d'acceptation en Gherkin, contrôlée selon les critères INVEST et estimée en points.

## Le graphe des stories

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe des stories
  accDescr: Une demande est chargée et le modèle rédige une story. Un critique INVEST la relit ; une story qui échoue est révisée deux fois maximum. Le modèle estime les points. Le graphe s'arrête alors à la relecture, une interruption, pour la PO, qui approuve, rejette ou demande un nouveau brouillon. Seule une approbation continue : la story est approuvée, poussée dans Plane comme un seul work item, et exportée en Markdown.
  load[load_request]
  draft[draft<br/>modèle]
  critic[invest_critic<br/>modèle]
  revise[revise<br/>2 fois au plus]
  estimate[estimate<br/>modèle]
  review[La PO relit<br/>review, interruption]
  approve[approve]
  push[push_to_plane]
  plane[Work item Plane]
  load --> draft --> critic --> estimate --> review
  critic -- échoue --> revise --> critic
  review -- approuve --> approve --> push --> plane
  review -- nouveau brouillon --> draft
  review -- rejette --> stop[reject]
  class load,draft,critic,revise,estimate,approve,push,stop step
  class review po
  class plane ext
```

<figcaption>Le graphe s'arrête devant la PO ; seule une approbation le reprend vers Plane. Après l'envoi, `export` écrit la copie Markdown.</figcaption>
</figure>

| Étape | Qui | Ce qu'elle fait |
|---|---|---|
| `load_request` | code | Construit l'entrée du brouillon à partir de la demande : ses besoins, les plus parlants d'abord selon la distance au centroïde de la demande, jamais ceux d'un retour signalé, 8 au plus. Une demande qui est un bug est refusée, puisque les bugs vont au tri ; une demande sans besoin à montrer est refusée, puisqu'une story exige une preuve |
| `draft`, `revise` | modèle | La story et sa révision ; toutes deux passent par les mêmes contrôles de code, si bien qu'une révision ne peut citer que ce qu'un brouillon pouvait citer |
| `invest_critic` | modèle | Six champs fixes, un par lettre d'INVEST, chacun avec un niveau (ok, fragile ou ko), une raison et un correctif. Un niveau fragile ou ko exige un correctif ; le code décide si la story est passée |
| `estimate` | modèle | Des points de Fibonacci par rapport aux cinq stories de référence de l'équipe ; le code vérifie que les comparaisons concordent avec les points, et marque une story au-dessus de 13 points pour découpage |
| `review` | la PO | `interrupt()` et rien d'autre |
| `approve` | code | Conserve les mots modifiés par la PO, et les identifiants de preuve exactement tels que le code les a fixés |
| `push_to_plane` | code | Le work item Plane, idempotent |
| `export` | code | La copie Markdown dans le stockage, au mieux |
| `reject` | code | Marque la story comme rejetée |

La pause est réelle : le fil est enregistré dans Postgres, un redémarrage ne le perd donc pas, et la réponse de la PO reprend le même fil. Une critique, une révision ou une estimation qui échoue est consignée sur la story, qui parvient quand même à la PO sans cette aide. Seul un fil passé par `approve` peut atteindre l'envoi : la décision de la PO est donc le seul chemin vers Plane.

`POST /stories/draft` rédige de façon synchrone et répond quand le graphe est en pause à la relecture (3 appels de modèle quand la première critique passe, 7 au pire). Un seul brouillon par demande à la fois : une demande dont un brouillon tourne le rejoint, et une demande dont un brouillon attend renvoie ce brouillon, quel que soit le demandeur (la page, l'assistant ou un lot). `POST /stories/{id}/resume` prend le `approve`, `reject` ou `regenerate` de la PO ; une story ne peut être décidée que pendant qu'elle attend.

## Lot

`draft_stories` rédige les N premières fonctionnalités du plan (5 par défaut, jusqu'à 20), chacune dans son propre fil `stories`, chacune en attente de la PO. Le lot n'approuve rien et n'écrit rien dans Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe de lot
  accDescr: Le code sélectionne les fonctionnalités du plan courant dans l'horizon, en écartant celles qui ne peuvent pas ou ne doivent pas être rédigées. Il rédige ensuite une demande par passage jusqu'à ce que toutes soient rédigées ou que le modèle soit perdu, et écrit un rapport. Chaque story rédigée attend la PO dans son propre fil.
  select[select_requests]
  each[draft_each<br/>une demande par passage]
  report[report]
  select --> each
  each --> each
  each --> report
  select --> report
  class select,each,report step
```

<figcaption>Le lot remplit la file de relecture ; la PO approuve chaque story sur son propre fil.</figcaption>
</figure>

`select_requests` prend les fonctionnalités du plan, dans l'ordre du plan, dans l'horizon (jamais Won't), et écarte chaque demande avec une raison, la première qui s'applique dans cet ordre : un bug, un brouillon en cours, une story en attente, approuvée ou poussée (`has_story`), un rapprochement avec un work item du backlog (`in_backlog`), une story que la PO a rejetée (sauf si l'on demande de l'inclure). Une nouvelle exécution après un plantage ne rédige que ce qui manque. Une story qui échoue est consignée sur sa ligne et la boucle continue ; un modèle injoignable arrête la boucle, puisque les demandes suivantes attendraient seulement le même délai d'expiration. Le lot tourne en arrière-plan comme sa propre exécution (`POST /stories/batch`, 202), et est refusé tant qu'une autre exécution qui utilise le modèle est ouverte.

## Envoi et nouvel essai

La charge utile est construite par une seule fonction, `plane_payload`, qui construit aussi l'aperçu que la PO voit avant d'approuver : la PO voit donc exactement ce que Plane recevra.

- **Une story, un work item.** L'envoi porte `external_source = po-copilot` et `external_id = story-<id>`. Il cherche d'abord l'élément par cette paire, et la réponse 409 de Plane à une création concurrente est traitée en le cherchant de nouveau. Un plantage suivi d'une nouvelle exécution ne crée jamais un second élément.
- **Un envoi qui échoue** est consigné sur la story comme `push_error`, et la story reste approuvée. `POST /stories/{id}/push` réessaie sur le même fil, en reprenant au nœud qui a échoué : un nouvel essai n'exige donc aucune nouvelle décision et ne peut jamais contourner `approve`.
- **L'export** copie la story approuvée en Markdown dans `exports/stories/` du stockage ; un échec du stockage n'annule jamais un envoi.

## Charge utile Plane

| Champ | Source |
|---|---|
| Titre | Le titre de la story |
| Description | La story rendue en HTML, avec une section « Pourquoi » contenant le problème, les énoncés des besoins cités et des liens vers les retours par clé ; aucune citation client et aucun nom de client |
| Priorité | D'après la catégorie MoSCoW de la demande : Must haute, Should moyenne, Could basse, Won't ou aucun plan : aucune |
| Labels | `rené` et le module de la story, le module que nomment la plupart des besoins cités, écrit comme les labels propres du backlog ; trouvé ou créé par son nom |
| Parent | Le work item Plane auquel la demande a été rapprochée, quand elle l'a été |
| `external_source`, `external_id` | `po-copilot`, `story-<id>` |
| Ligne d'estimation | Une ligne indiquant l'estimation de la story |

Une fois envoyée, la story garde l'identifiant du work item ; sa référence et sa page viennent de l'instantané du backlog, qui est nul tant que Plane ne peut pas être lu.

## À lire aussi

- [Le graphe de priorisation et le plan](/fr/core/prioritization/) : d'où le lot tire ses demandes.
- [Connecteurs](/fr/core/connectors/) : le client Plane et ses écritures idempotentes.
- [Confiance](/fr/core/trust/) : pourquoi Plane n'est écrit qu'après la décision de la PO.
- [Stories](/fr/method/stories/) : les contrôles INVEST et l'étape d'approbation comme méthode.
