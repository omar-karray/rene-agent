---
title: Modèle de PRD
book: PRD
slug: modele-de-prd
tags: [prd, modèle, méthode]
sources: [strategy.okrs, strategy.principles, strategy.delivery]
---

# Modèle de PRD

Les fonctionnalités importantes font l'objet d'un PRD (Product Requirements Document) avant leur entrée en
sprint. Le PRD est rédigé par le Product Owner, relu par le tech lead et
validé par la direction produit. Copier ce modèle dans une nouvelle page du livre PRD.

## En-tête du PRD

- **Fonctionnalité** : titre court, identique au titre de l'élément de backlog.
- **Élément de backlog** : identifiant BL-xx.
- **Module** : module du catalogue produit concerné.
- **Statut** : en cadrage, prêt pour le sprint, en cours, livré (avec le numéro de version).
- **Estimation** : points, validés par le tech lead.
- **Objectif rattaché** : OKR et résultat clé auxquels la fonctionnalité contribue.

## Problème

Ce que les utilisateurs ne peuvent pas faire aujourd'hui, ou font mal, et ce que cela leur coûte. Citer les retours
clients qui le montrent (identifiants des retours) et préciser combien de comptes et quels segments sont concernés.

## Utilisateurs

Qui utilise la fonctionnalité, dans quel contexte et à quelle fréquence. Reprendre les rôles utilisés dans les user
stories (cheffe de projet, membre d'équipe, administrateur d'un espace de travail).

## Périmètre et hors périmètre

Liste de ce qui est livré, puis liste explicite de ce qui ne l'est pas. Le hors périmètre évite les malentendus avec
le support et l'équipe commerciale.

## User stories et critères d'acceptation

Une ou plusieurs stories au format « En tant que… je veux… afin de… », chacune avec au moins deux critères
d'acceptation au format Étant donné / Quand / Alors. Les critères nomment les écrans et boutons réels du produit.

## Indicateurs de succès

Les indicateurs à suivre après la livraison et leur lien avec la métrique north star (espaces de travail actifs
chaque semaine). Préciser comment chaque indicateur est mesuré.

## Risques et dépendances

Risques techniques, risques d'usage, dépendances envers d'autres éléments du backlog, et limites connues du produit
que la fonctionnalité pourrait aggraver.

## Suivi après livraison

Rubrique complétée après la mise en production : version de livraison, retours clients reçus, bugs ouverts liés.
