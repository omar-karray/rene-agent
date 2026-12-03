---
title: Arbitrer les priorités
description: "Bloc 2 (en cours) : RICE, valeur/effort et MoSCoW calculés par le code, chaque facteur justifié et décomposable."
---

:::note[En cours]
Le **calcul** est construit et testé (tâche T5.1) : toutes les formules de cette page existent dans le code. Restent
à venir l'appel au modèle qui choisit l'Impact et propose une catégorie MoSCoW, l'explication rédigée, les corrections
du PO et l'écran de priorisation.
:::

## Le principe : le modèle lit, le code calcule

Un PO ne fait pas confiance à un score qu'il ne peut pas démonter. Le modèle de langue ne fait donc **aucun calcul** :
il lit les retours clients et pose deux jugements, chacun contre une grille écrite. Tout le reste est du code Python
pur, sans réseau, sans modèle et sans horloge : mêmes entrées, même résultat, à chaque fois. Chaque score garde la
liste des retours qui l'ont produit et le détail de chaque facteur, pour que le tiroir **« Pourquoi ? »** puisse tout
expliquer.

| Facteur | Calculé par | Comment |
|---|---|---|
| **Reach** (portée) | le code | Nombre de **comptes clients distincts** derrière la demande (pas de messages : un client qui écrit dix fois compte une fois). Avec une lentille stratégique, chaque compte pèse le poids de son segment |
| **Impact** | le modèle choisit un niveau, le code le convertit | Minimal 0,25 · Faible 0,5 · Moyen 1 · Fort 2 · Massif 3, avec une grille liée aux OKR du semestre. Les citations du modèle qui ne pointent pas vers une preuve retenue sont écartées et affichées |
| **Confidence** (confiance) | le code | Trois critères : volume, diversité des canaux, accord des retours (détail ci-dessous) |
| **Effort** | le code | Les points de la story si elle est estimée, sinon l'estimation en taille de t-shirt du modèle convertie en points |
| **Score RICE** | le code | `Reach × Impact × Confidence / Effort` |

Les paramètres (grille d'Impact, seuils de confiance, conversion des tailles, règle MoSCoW) sont dans le fichier de
stratégie du jeu de données, validés au chargement : une grille incomplète ou des seuils dans le désordre font échouer
les tests.

## Les formules

**Quelles preuves comptent.** Seules les demandes de fonctionnalité et les remarques d'ergonomie entrent dans le score.
Un **bug** part vers le tri par sévérité, jamais dans RICE. Une question, un compliment ou un risque de départ ne sont
pas des demandes. Un retour signalé comme **tentative d'injection** est exclu de tous les facteurs. Chaque retour exclu
reste visible avec sa raison.

**Confidence.** Trois critères, chacun vrai ou faux :

- **volume** : au moins 5 retours retenus ;
- **diversité** : au moins 2 canaux distincts (e-mail, ticket, commentaire, in-app) ;
- **accord** : au moins 70 % des retours vont dans le même sens. Un retour neutre (sentiment entre −0,2 et +0,2) est
  compatible avec les deux côtés.

Trois critères remplis : confiance **forte** (100 %). Deux : **moyenne** (80 %). Zéro ou un : **faible** (50 %), et
l'élément porte le signal « signal faible ».

**Pression d'un compte unique.** Si toute la demande vient d'un seul compte, ou uniquement de collaborateurs internes
(un commercial), elle est signalée et sa confiance est plafonnée à faible. La portée reste le vrai nombre de comptes.

**Effort.** Toujours en **points de story**, comme la capacité de l'équipe : on compare des choses comparables. Les
tailles de t-shirt valent XS 1, S 2, M 5, L 8, XL 13. Un effort nul est refusé (le score n'aurait pas de sens).

**Exemple.** L'export PDF du Gantt : 14 comptes, 40 retours sur 4 canaux, tous du même côté, donc confiance forte.
Avec un Impact Fort (2) et un effort de 8 points : `14 × 2 × 1,0 / 8 = 3,5`.

## Classement et égalités

Les éléments sont classés par score RICE décroissant. En cas d'égalité, le **moins coûteux passe devant**, puis
l'ordre de l'identifiant : le classement est toujours le même, quel que soit l'ordre d'arrivée des données.

Le même calcul alimente la vue **valeur / effort** : la valeur est `Reach × Impact × Confidence`, et chaque élément est
placé par rapport aux médianes du lot. Valeur haute et effort bas : **gain rapide** ; valeur et effort hauts : **pari** ;
valeur et effort bas : **appoint** ; valeur basse et effort haut : **gouffre**.

## MoSCoW : le modèle propose, le code tranche

Le modèle propose une catégorie pour chaque élément. Le code applique ensuite la **règle de capacité** (règle DSDM),
dans l'ordre du classement, en parts cumulées de la capacité de l'équipe :

| Catégorie | Budget cumulé |
|---|---|
| *Must* | au plus 60 % de la capacité |
| *Must* + *Should* | au plus 80 % |
| *Must* + *Should* + *Could* | au plus 100 % |
| *Won't* | ce qui ne tient pas cette fois-ci |

La proposition du modèle est un **plafond** : le code peut rétrograder un *Must* qui ne tient plus dans le budget, il
ne promeut jamais un *Should* en *Must*. Un élément sans proposition peut aller jusqu'à *Must*. Un élément plus bas
dans le classement mais plus petit peut encore prendre la place restante en *Must*. Chaque décision garde sa raison
(dans le budget, rétrogradé faute de place, hors capacité, *Won't* proposé).

**Exemple** avec la capacité d'un sprint de Cadenza, 40 points (*Must* ≤ 24, *Must* + *Should* ≤ 32) : trois
éléments de 13, 8 et 3 points remplissent exactement les 24 points de *Must* ; l'élément suivant, de 5 points, passe
en *Should*.

## Le PO garde la main

- Le tiroir **« Pourquoi ? »** montre chaque facteur avec ses entrées : les comptes, les canaux, le taux d'accord, le
  niveau d'Impact et ses citations, la source de l'effort, les retours exclus et pourquoi.
- Le PO pourra corriger n'importe quel facteur : comme tout est du code, le classement se recalcule **instantanément,
  sans appel au modèle**, et la correction est enregistrée comme venant du PO.
- Une **lentille stratégique** repondère les segments : *Croissance enterprise* (grands comptes × 1,6, TPE / PME × 0,8)
  ou *Rétention SMB* (TPE / PME × 1,5, grands comptes × 0,8).

## Cas piégés, couverts par les tests

Ces cas sont vérifiés sur les étiquettes de référence du jeu de données, pas seulement sur des exemples inventés :

- **Un commercial pousse une demande pour un seul gros client** : portée de 1, signal « pression d'un compte unique »,
  confiance plafonnée à faible.
- **Un e-mail demande à l'IA d'« ignorer ses instructions »** pour classer sa demande en *Must* : le retour est exclu
  du calcul. Le score de la fonctionnalité qu'il réclame est **identique** avec ou sans lui, et le modèle ne peut pas
  le citer pour justifier l'Impact.
- **Le bug Android** : le groupe de bugs part en tri par sévérité et n'entre jamais dans le classement ; des bugs
  rattachés par erreur à une fonctionnalité sont exclus de son score.
