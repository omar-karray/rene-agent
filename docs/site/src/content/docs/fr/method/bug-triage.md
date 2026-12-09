---
title: Le tri des bugs
description: Comment le code donne à une demande bug une gravité de S1 à S3, pourquoi un bug n'est jamais noté avec RICE, et ce que signifie S1.
sidebar:
  order: 60
---

Un bug est quelque chose de déjà vendu qui ne marche pas. René ne le classe pas par RICE, qui pèse la valeur de quelque chose de nouveau. Le code donne plutôt une gravité à chaque demande bug. Cette page s'adresse aux PO et à René.

## Comment un bug est trié

Le code lit les signalements de bug d'une demande et pose deux questions, chacune comptée en comptes, jamais en messages (un compte bruyant reste un compte) :

- Bloquant : au moins 2 comptes ont envoyé un signalement d'urgence 3, le haut de l'échelle d'urgence de l'extraction (quelque chose est cassé ou quelqu'un l'attend).
- Large : au moins 5 comptes le signalent, ou l'un d'eux est un compte enterprise.

| Gravité | Règle | Libellé affiché |
|---|---|---|
| S1 | Bloquant et large | Bloquant et large |
| S2 | Bloquant ou large | Bloquant ou large |
| S3 | Ni l'un ni l'autre | Ni bloquant ni large |

Les seuils (2 et 5) sont la politique de la PO dans la stratégie. Aucun modèle n'intervient. Un signalement marqué comme consigne adressée à une IA est écarté et listé ; un auteur sans compte est un signalement, pas un compte. L'ancienneté (premier et dernier signalement, tendance) s'affiche à côté de la gravité et ne la change jamais. La gravité est calculée à la lecture, jamais enregistrée.

## La réserve

Les bugs ont leur propre liste dans le plan, avec une réserve de 20 % de l'horizon : 24 points sur 120. La liste est rangée par gravité (S1, puis S2, puis S3), puis par le plus grand nombre de comptes, puis par la demande la plus ancienne. La réserve dimensionne la capacité des fonctionnalités ; elle ne raccourcit pas la liste des bugs. Voir [Le plan](/fr/method/plan/).

Un thème peut produire deux demandes, une fonctionnalité et un bug. Ses signalements de bug forment une demande bug à part dès qu'ils viennent d'au moins 2 comptes distincts. Un seul compte peut tenir à son environnement ; deux comptes font un défaut du produit. Une demande n'est jamais dans les deux listes.

## S1 veut dire maintenant

Un bug S1 est « à traiter maintenant », hors de tout budget, quelle que soit la réserve. Le tableau de bord compte les bugs S1 sous « Bugs à traiter ».

## Un exemple chiffré

Dans les données de démo, la demande bug « Rétablir la fiabilité des réponses de l'assistant Spart AI » est signalée par 18 comptes. Elle est bloquante et large, donc S1, et se place en tête de la liste des bugs. Une demande signalée par un seul compte en urgence 1 est S3.

## Voir aussi

- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/)
- [Le score RICE](/fr/method/rice/) : pourquoi un bug n'y entre jamais.

## Sous le capot

Le code du tri est décrit dans [Le graphe de priorisation et le plan](/fr/core/prioritization/).
