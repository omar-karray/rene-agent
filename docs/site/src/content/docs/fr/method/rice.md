---
title: Le score RICE
description: Comment le code calcule Reach, Impact, Confiance et Effort d'une demande de fonctionnalité, et comment ils se combinent en score RICE et en vue valeur / effort.
sidebar:
  order: 30
---

RICE est le score que René donne à chaque demande de fonctionnalité. Cette page explique chaque facteur, d'où vient son nombre et comment lire un exemple chiffré. Elle s'adresse aux PO qui veulent contester un rang et aux relecteurs.

## Le score RICE

Pour chaque demande de fonctionnalité, le code calcule :

- Valeur = Reach × Impact × Confiance
- RICE = Valeur / Effort

Reach compte des comptes, Impact est un niveau transformé en nombre, la Confiance est un nombre de 0,5 à 1, et l'Effort est en points de story, l'unité de la capacité de l'équipe. Le modèle ne donne que le niveau d'Impact et, au besoin, une taille d'effort ; le code calcule tout le reste.

Seules les demandes de fonctionnalité sont notées. Un bug n'entre jamais dans RICE : c'est quelque chose de déjà vendu qui ne marche pas, et il part au [tri des bugs](/fr/method/bug-triage/). Les retours de type question, compliment et risque de départ ne sont pas des demandes. Un retour signalé comme consigne adressée à une IA est exclu de tous les facteurs. Chaque retour écarté reste listé avec sa raison dans le panneau « Pourquoi ce rang ? ».

Les demandes sont classées par RICE décroissant. À égalité, l'effort le plus petit passe d'abord, puis l'id le plus bas. Le plan range ensuite les fonctionnalités par catégorie MoSCoW et utilise le rang RICE à l'intérieur de chaque catégorie (voir [Le plan](/fr/method/plan/)).

## Reach

Reach est le nombre de comptes clients distincts derrière les retours retenus, jamais le nombre de messages : un compte qui écrit cinq fois compte pour un. Un message d'un commercial de Cadenza compte pour le compte qu'il nomme.

Avec une [lentille stratégique](/fr/method/strategy-lenses/), Reach devient la somme, sur ces comptes, du poids du segment de chaque compte (un poids par compte). Le nombre de comptes du thème s'affiche à côté de Reach ; il ne sert jamais à classer.

## Impact

Le modèle choisit un niveau d'Impact sur une grille à cinq niveaux issue de la stratégie et cite les retours qui le justifient. Le code traduit le niveau en nombre.

| Niveau | Valeur | Grille (résumé) |
|---|---|---|
| Minimal | 0,25 | Effet marginal ou cosmétique |
| Faible | 0,5 | Confort ; un contournement simple existe |
| Moyen | 1 | Améliore nettement un usage existant, sans toucher un OKR |
| Fort | 2 | Lève une douleur forte et récurrente, ou sert un OKR sans le débloquer à lui seul |
| Massif | 3 | Débloque directement un OKR du semestre, ou lève un blocage |

Une citation hors des retours retenus est ignorée et listée. La PO peut corriger le niveau ; le classement se recalcule sans appel au modèle.

## Confiance

La Confiance mesure la solidité des preuves. Quatre critères sont chacun vrai ou faux :

| Critère | Vrai quand |
|---|---|
| Volume | Au moins 3 comptes distincts (un compte qui écrit six fois est une seule voix) |
| Diversité | Au moins 2 canaux distincts |
| Accord | Au moins 70 % des messages du même côté ; un message neutre (sentiment entre -0,2 et +0,2) va avec les deux côtés ; un message compte une fois même quand il porte deux besoins de la demande |
| Ancrage | Au moins un besoin retenu est confirmé par la documentation : une limite connue ou un défaut dont le verdict cite une section du wiki ; jamais un besoin nouveau, ni un défaut tranché par le code sans section |

Trois critères ou plus donnent une confiance forte (1), deux une confiance moyenne (0,8), moins une confiance faible (0,5) et le signalement « Signal faible ». La pression d'un compte unique plafonne la confiance à faible : toute la demande vient d'un seul compte, ou seulement de collaborateurs de Cadenza. Reach garde le vrai nombre de comptes.

## Effort

L'effort est toujours en points de story. Il vient de la première de trois sources qui répond :

1. La correction de la PO.
2. La somme des points des stories approuvées ou envoyées de la demande. Quand la PO a choisi ses propres points pour une story (« Vos points pour cette story »), ce sont ces points qui comptent.
3. La taille de t-shirt de René, traduite en points.

| Taille | Points |
|---|---|
| XS | 1 |
| S | 2 |
| M | 5 |
| L | 8 |
| XL | 13 |

Un effort nul est refusé. Quand la PO corrige l'effort, le classement se recalcule sans appel au modèle.

## Valeur / effort

Le quadrant valeur / effort est calculé par l'API pour chaque demande classée. Il n'a pas d'écran à lui : les quatre noms ci-dessous sont ceux de la méthode, pas des libellés de l'application. Il place chaque demande par rapport aux médianes de valeur et d'effort de l'ensemble classé ; une valeur ou un effort au moins égal à la médiane compte comme haut.

| Valeur | Effort | Quadrant |
|---|---|---|
| Haute | Bas | Gain rapide |
| Haute | Haut | Gros pari |
| Basse | Bas | Bouche-trou |
| Basse | Haut | Gouffre |

## Un exemple chiffré

Dans les données de démo, la demande « Mettre en œuvre l'authentification unique via SAML » est notée ainsi :

| Facteur | Valeur | Pourquoi |
|---|---|---|
| Reach | 6 | Six comptes distincts |
| Impact | 3 | Niveau « Massif » |
| Confiance | 1 | Forte : volume, diversité, accord et ancrage sont remplis (deux canaux, e-mail et Intake) |
| Effort | 8 points | Pris d'une story approuvée, pas de la taille de René |
| Valeur | 18 | 6 × 3 × 1 |
| RICE | 2,25 | 18 / 8 |

Son rang RICE est 11 et sa position dans le plan est 2 : le plan range d'abord par catégorie MoSCoW, et la demande est un Must.

## Voir aussi

- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) : ce qui se passe après le score.
- [Les lentilles stratégiques](/fr/method/strategy-lenses/) : comment Reach est repondéré.

## Sous le capot

Le code de notation est décrit dans [Le graphe de priorisation et le plan](/fr/core/prioritization/).
