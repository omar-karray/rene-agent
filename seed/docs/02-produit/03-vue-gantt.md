---
title: Vue Gantt
book: Produit
slug: module-vue-gantt
tags: [module, gantt, jalons, export, planification]
sources: [product.gantt, BL-02, BL-11]
---

# Vue Gantt

**Statut : partiel**

## Vue Gantt : rôle du module

La vue Gantt est la frise chronologique des tâches et des jalons d'un projet. Elle sert à planifier un projet dans le
temps et à le présenter, notamment lors des points d'avancement avec les clients.

## Vue Gantt : fonctionnalités disponibles

- Frise des tâches et des jalons du projet.
- Zoom à la semaine ou au mois.
- Export en image PNG d'un écran (bouton « Exporter en image ») : l'image reprend la zone affichée, en respectant le
  zoom et les couleurs des jalons.

## Vue Gantt : limites connues

- Export PDF absent ; l'export PNG ne capture que la partie visible de l'écran. Un projet plus long que la zone
  affichée ne peut pas être exporté en une seule image.
- Dépendances entre tâches en cours de développement (BL-11).

## Vue Gantt : pourquoi le statut est « partiel »

La vue couvre la consultation et la planification simple, mais pas deux usages attendus d'un diagramme de Gantt : le
lien entre tâches dépendantes et un export complet d'un projet, exploitable dans un document.

## Vue Gantt : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-02 | Exporter la vue Gantt en image PNG | story | Terminé | moyenne | 3 |
| BL-11 | Dépendances entre tâches dans la vue Gantt | story | En cours | haute | 8 |

BL-02 a été conçu pour une cheffe de projet en agence qui insère la vue Gantt dans un point d'avancement client.
