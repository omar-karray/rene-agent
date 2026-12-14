---
title: "Le plan : horizon, MoSCoW, réserve"
description: Comment le plan remplit un horizon de sprints avec des fonctionnalités par catégorie MoSCoW, garde une réserve pour les bugs, trace la ligne du prochain sprint et applique les épingles de la PO.
sidebar:
  order: 40
---

Le plan est la liste ordonnée des fonctionnalités que René propose pour l'horizon, à côté de la liste des bugs. Cette page explique comment la capacité est répartie, comment une fonctionnalité reçoit sa catégorie MoSCoW, où tombe la ligne du prochain sprint et ce que fait une épingle. Elle s'adresse aux PO et aux relecteurs.

## Horizon du plan

L'horizon est la durée en sprints que couvre le plan : 3 sprints de 40 points, soit 120 points. Le nombre de sprints et les points par sprint viennent de la stratégie. La PO peut essayer une autre durée, de 1 à 12 sprints, sur l'écran ou en le demandant à René ; l'essai n'est jamais enregistré et le plan réel ne change pas.

## La réserve bugs

Une part de l'horizon, 20 %, est réservée aux bugs : 24 points sur 120. La capacité des fonctionnalités que remplit MoSCoW est le reste : 96 points. Les bugs ne passent jamais par RICE. Ils forment leur propre liste, rangée par gravité, celle de la PO quand elle en a fixé une (voir [Le tri des bugs](/fr/method/bug-triage/)). Un bug corrigé dans Plane, ou « ne sera pas corrigé », quitte la liste. La réserve dimensionne les fonctionnalités ; elle ne raccourcit pas la liste des bugs, et un bug S1 est à traiter maintenant quelle que soit la réserve.

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: Comment l'horizon est réparti
  accDescr: L'horizon de 120 points se répartit en une réserve bugs de 24 points et une capacité de fonctionnalités de 96 points, que MoSCoW remplit avec Must, Should et Could ; ce qui ne tient pas est Pas cet horizon.
  horizon[Horizon<br/>120 points]
  reserve[Réserve bugs<br/>24 points]
  features[Capacité fonctionnalités<br/>96 points]
  must[Must]
  should[Should]
  could[Could]
  wont[Pas cet horizon]
  horizon --> reserve
  horizon --> features
  features --> must --> should --> could --> wont
  class horizon src
  class reserve,features,must,should,could step
  class wont src
```

<figcaption>MoSCoW remplit les 96 points de fonctionnalités dans l'ordre Must, Should, Could.</figcaption>
</figure>

## MoSCoW

MoSCoW range chaque demande de fonctionnalité en Must, Should, Could ou Won't (« Pas cet horizon »). Le modèle propose une catégorie pour chaque demande ; le code applique la règle de capacité, en parts cumulées de la capacité des fonctionnalités, 96 points :

| Catégorie | Part cumulée | Points |
|---|---|---|
| Must | Au plus 60 % | 57,6 |
| Must + Should | Au plus 80 % | 76,8 |
| Must + Should + Could | Au plus 100 % | 96 |

Ce qui ne tient pas est Won't. Les Must passent en premier : le code place les demandes proposées Must, puis Should, puis Could, chacune dans l'ordre RICE, et donne à chacune la plus haute catégorie, à partir de sa proposition, qui respecte tous les budgets cumulés. La proposition est un plafond : le code peut la baisser, jamais la relever. Sans proposition, une demande peut aller jusqu'à Must.

Le plan range ensuite les fonctionnalités par catégorie (Must, Should, Could, Won't) puis, dans une catégorie, par rang RICE. Le rang RICE reste visible dans sa propre colonne. Chaque décision garde sa raison.

L'écran propose le plan en tableau (« Tableau ») ou en cartes (« Cartes » : « Prochain sprint », « Ensuite », « Pas cet horizon »). Les deux montrent le même plan, calculé par le code ; déplacer une carte vers une autre colonne ouvre seulement une simulation, et une carte déposée dans sa propre colonne revient à sa place, car le rang est calculé par le code. Voir [La priorisation](/fr/app/prioritization/).

## Le plafond des demandes fragiles

Une demande qui porte le signalement pression d'un compte unique ou le signalement signal faible ne peut pas être proposée au-dessus de Could. Le code applique ce plafond à la proposition du modèle. Le plafond que la PO fixe elle-même n'est jamais abaissé : une PO qui corrige une catégorie le fait les yeux ouverts.

## La ligne du prochain sprint

La ligne du prochain sprint marque la partie du plan qui tient dans un sprint. Un sprint contient 40 × 0,8 = 32 points de fonctionnalités (la capacité d'un sprint moins la part des bugs). Le code parcourt le plan dans l'ordre et prend chaque fonctionnalité tant que le total reste dans 32 points. La ligne est un préfixe : la première fonctionnalité qui ne tient pas la termine, même si une plus petite plus bas tiendrait encore. Le premier Won't la termine aussi : un Won't n'est jamais au-dessus de la ligne.

## Épingles

Une épingle est la décision de la PO de forcer une fonctionnalité dans le prochain sprint ou de l'en écarter : « Mettre dans le prochain sprint » ou « Pas ce sprint ». Une épingle agit sur la ligne du prochain sprint seulement. Le plan autour reste celui de René : MoSCoW sur l'horizon est calculé comme sans épingle, et la catégorie d'une fonctionnalité ne change pas.

Les fonctionnalités épinglées dedans passent au-dessus de la ligne en premier, dans l'ordre du plan, quels que soient leur catégorie et leurs points. Le code remplit ensuite la place qu'elles laissent avec les fonctionnalités non épinglées, dans l'ordre du plan, en sautant celles épinglées dehors. Quand les épingles dépassent à elles seules les 32 points du sprint, elles restent toutes au-dessus de la ligne et le plan le dit : « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (les nombres sont ceux de l'exemple). Rien n'est retiré en silence. « Retirer l'épingle » supprime une épingle.

## Mouvement depuis la dernière exécution

À côté de chaque fonctionnalité, le plan montre de combien sa position a bougé depuis l'exécution précédente : ↑n pour n places gagnées, ↓n pour n places perdues, « nouvelle » pour une fonctionnalité nouvelle dans le plan, = pour la même place. Le mouvement compare le plan brut aux positions de l'exécution précédente. Il n'est pas affiché sous une lentille ou un horizon d'essai, car le réordonnancement d'une lentille n'est pas un mouvement.

## Évaluations périmées

René écrit une courte explication de chaque rang. Le jugement est lié à une empreinte de ce que le modèle a lu : le titre de la demande, sa description et ses besoins ouverts. Quand la demande change, l'explication est marquée comme écrite pour un classement antérieur (« évaluation antérieure aux derniers retours ») et la prochaine priorisation juge de nouveau la demande. Une explication est aussi marquée périmée quand un fait sur lequel elle repose a bougé : Reach, Confiance, RICE, le rang, la position, la catégorie, la lentille ou la capacité des fonctionnalités.

## Voir aussi

- [Le score RICE](/fr/method/rice/) : comment se calcule le rang dans une catégorie.
- [Les lentilles stratégiques](/fr/method/strategy-lenses/) : comment une lentille réordonne le plan.

## Sous le capot

Le code du plan est décrit dans [Le graphe de priorisation et le plan](/fr/core/prioritization/).
