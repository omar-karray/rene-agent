---
title: Listes et tâches
book: Produit
slug: module-listes-et-taches
tags: [module, tâches, listes, calendrier, export]
sources: [product.tasks, BL-01, BL-04, BL-07, BL-09, BL-10, BL-21, BL-23, release 4.10]
---

# Listes et tâches

**Statut : disponible**

## Listes et tâches : rôle du module

La tâche est l'unité de travail de Cadenza. Elle porte un ou plusieurs responsables, une échéance, des étiquettes et
des sous-tâches. La vue liste affiche les tâches d'un projet sous forme de tableau ligne par ligne ; la vue calendrier
les place selon leur échéance.

## Listes et tâches : fonctionnalités disponibles

- Sous-tâches.
- Responsables multiples sur une même tâche.
- Échéances.
- Étiquettes (libellés libres).
- Vue calendrier des échéances (version 4.10) : vue mensuelle, tâches colorées par projet, déplacement d'une tâche
  par glisser-déposer pour changer son échéance, lien « +N » quand plus de 4 tâches tombent le même jour.
- Export CSV d'une liste : une ligne par tâche (titre, statut, responsable, échéance, étiquettes) ; si un filtre est
  actif, seules les tâches visibles sont exportées.

## Listes et tâches : limites connues

- Pas de tâches récurrentes (BL-07).
- Pas de champs personnalisés (BL-09).

## Listes et tâches : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-01 | Exporter une liste de tâches en CSV | story | Terminé | moyenne | 2 |
| BL-04 | Vue calendrier des échéances | story | Terminé | haute | 8 |
| BL-07 | Tâches récurrentes (quotidiennes, hebdomadaires, mensuelles) | story | Backlog | basse | non estimé |
| BL-09 | Champs personnalisés sur les tâches | story | Backlog | moyenne | non estimé |
| BL-10 | Suivi du temps passé par tâche | story | Backlog | moyenne | non estimé |
| BL-21 | Archiver automatiquement les tâches terminées depuis 90 jours | story | Backlog | basse | non estimé |
| BL-23 | Échéances décalées d'un jour pour les utilisateurs hors fuseau de Paris | bug | À faire | haute | non estimé |

## Listes et tâches : notes sur le backlog

- BL-07 (tâches récurrentes) est une demande ancienne, jamais cadrée.
- BL-09 prévoit des champs typés (texte, nombre, liste, date) définis par projet.
- BL-23 est un bug connu sur l'affichage des échéances pour les utilisateurs situés hors du fuseau horaire de Paris.
