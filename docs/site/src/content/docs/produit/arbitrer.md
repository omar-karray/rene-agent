---
title: Arbitrer les priorités
description: "Bloc 2 (à venir) : RICE et MoSCoW, calculés par le code, chaque facteur justifié et modifiable."
---

:::note[À venir]
Ce bloc n'est pas encore construit. Cette page décrit ce qui est prévu.
:::

## Qui fait quoi dans le score RICE

| Facteur | Calculé par | Comment |
|---|---|---|
| **Reach** (portée) | le code | Nombre de comptes distincts dans les preuves sur la période, éventuellement pondéré par segment |
| **Impact** | le modèle | Valeur parmi 0,25 / 0,5 / 1 / 2 / 3, choisie avec une grille explicite, une justification et des citations |
| **Confidence** (confiance) | le code | Volume de preuves, diversité des canaux, cohérence du sentiment |
| **Effort** | le code ou le modèle | Les points de la story s'ils existent, sinon une estimation en taille de t-shirt convertie |
| **Score** | le code | `R × I × C / E`, fonction pure testée unitairement |

**MoSCoW** : le modèle propose une catégorie, le code applique la règle de capacité (les *Must* ne dépassent pas 60 %
de la capacité de l'équipe).

## Le PO garde la main

- Le tiroir **« Pourquoi ? »** explique chaque position : les preuves principales, le compromis, et ce qui ferait
  changer le classement.
- Le PO peut corriger n'importe quel facteur : le classement se recalcule **instantanément, sans appel au modèle**, et
  la correction est enregistrée comme venant du PO.
- Une **lentille stratégique** (« Croissance enterprise » ou « Rétention SMB ») repondère les segments selon les
  objectifs de l'entreprise.

## Cas piégés à gérer

- Une demande poussée par un commercial pour **un seul gros client** : portée de 1, signalée comme pression d'un
  compte unique, confiance abaissée.
- Un e-mail qui demande à l'IA d'« ignorer ses instructions » pour classer sa demande en *Must* : signalé, jamais
  obéi, le score ne bouge pas.
