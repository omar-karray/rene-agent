---
title: Lentilles stratégiques
book: Vision et stratégie
slug: lentilles-strategiques
tags: [stratégie, priorisation, segments, arbitrage]
sources: [strategy.lenses, strategy.croissance_enterprise, strategy.retention_smb, strategy.O1, strategy.O2, company.segments]
---

# Lentilles stratégiques

Une lentille est une manière de regarder le même backlog et les mêmes retours clients avec une priorité stratégique
différente. Le Product Owner choisit la lentille ; le classement qui en résulte rend l'arbitrage explicite.

## Pourquoi deux lentilles

La vision de Cadenza couvre à la fois l'agence de 10 personnes et le grand groupe. Ces deux publics ne demandent pas
la même chose : les grands comptes exigent sécurité et engagements contractuels, les TPE / PME attendent des
fonctions de production quotidienne et un produit qui ne les freine pas. Avec une capacité de 40 points par sprint,
on ne peut pas servir pleinement les deux en même temps. Plutôt que de cacher ce choix dans un score unique, Cadenza
le nomme.

## Lentille Croissance enterprise

- Objectif servi : **O1, Conquérir les grands comptes**.
- Met en avant les demandes des comptes du segment Grands comptes et des ETI : sécurité, administration, engagements
  de l'offre Enterprise.
- Risque assumé : les demandes des TPE / PME, plus nombreuses mais à plus faible revenu par compte, descendent dans le
  classement.

## Lentille Rétention SMB

- Objectif servi : **O2, Garder nos clients TPE / PME**.
- Met en avant les demandes des TPE / PME, en particulier des agences : vues, exports, fonctions de production
  quotidienne.
- Risque assumé : des demandes de grands comptes à fort revenu peuvent attendre, ce qui pèse sur les renouvellements
  Enterprise.

## Pondération des segments

Chaque lentille applique un poids par segment au calcul de la portée (Reach). Ces poids sont des paramètres de
configuration lus par le code de scoring ; ils ne sont pas réinterprétés au cas par cas.

| Segment | Croissance enterprise | Rétention SMB |
|---|---|---|
| TPE / PME (smb) | 0,8 | 1,5 |
| ETI (mid) | 1,0 | 1,0 |
| Grands comptes (enterprise) | 1,6 | 0,8 |

Le segment ETI garde un poids neutre dans les deux lentilles.

## Comment lire un arbitrage entre lentilles

- Un élément qui reste en tête sous les deux lentilles est un choix sans regret.
- Un élément qui change fortement de rang d'une lentille à l'autre est un arbitrage : la décision revient au Product
  Owner et à la direction produit, et doit être motivée.
- Les bugs qui cassent un usage existant ne passent pas par cet arbitrage (voir « Principes de priorisation »).
- L'objectif O3 (fiabilité mobile) s'applique quelle que soit la lentille choisie.
