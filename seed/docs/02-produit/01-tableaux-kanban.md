---
title: Tableaux Kanban
book: Produit
slug: module-tableaux-kanban
tags: [module, kanban, tableau, performance, accessibilité]
sources: [product.kanban, BL-14, BL-24]
---

# Tableaux Kanban

**Statut : disponible**

## Tableaux Kanban : rôle du module

Le tableau est la vue Kanban d'un projet : les tâches y sont affichées sous forme de cartes, rangées en colonnes par
statut. C'est la vue de travail quotidienne de la plupart des équipes.

## Tableaux Kanban : fonctionnalités disponibles

- Colonnes par statut.
- Glisser-déposer des cartes d'une colonne à l'autre pour changer leur statut.
- Filtres par responsable.
- Limites WIP (nombre maximal de cartes en cours par colonne).

## Tableaux Kanban : limites connues

- Lenteur au-delà de 500 cartes (BL-14).
- Pas de navigation clavier (BL-24).

## Tableaux Kanban : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-14 | Accélérer le tableau Kanban au-delà de 500 cartes | story | À faire | haute | 8 |
| BL-24 | Navigation au clavier dans le tableau Kanban | story | Backlog | moyenne | non estimé |

La lenteur des grands tableaux concerne aussi les projets importés depuis Trello, qui peuvent dépasser 500 cartes
(voir la page « Intégrations »).
