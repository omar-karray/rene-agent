---
title: Écrans du projet
description: "Dataset review, Tasks, Journal et Plan & docs : les documents du projet lui-même, lus dans la console."
sidebar:
  order: 9
---

Quatre écrans derrière « More » lisent les documents du projet lui-même, pour que qui fait tourner la stack ait le
plan, l'avancement et le raisonnement à un clic des passages. Ils lisent des fichiers du dépôt et les analysent par le
code ; seule la relecture du jeu de données écrit, et seulement dans son propre fichier.

- **« Dataset review »** (`/console/review`) : les textes du jeu de données figé, un par un, à côté de leurs
  étiquettes de référence, pour qu'une personne juge chacun (ok, à corriger, à rejeter) avec une note. Les verdicts
  sont enregistrés dans `seed/review/decisions.json`, versionné dans git, si bien que la relecture voyage avec le jeu
  de données. Une barre de progression compte ce qui est relu.
- **« Tasks »** (`/console/tasks`) : la liste des tâches, lue dans `docs/TASKS.md`, avec l'horizon de chaque tâche
  (Core, Pro, Full, stretch), ce qui est fait, en cours et ouvert, et les prochaines tâches.
- **« Journal »** (`/console/journal`) : le journal de travail (`docs/JOURNAL.md`), du plus récent au plus ancien,
  avec une recherche. Chaque entrée dit ce qui a été fait, ce qu'une personne doit vérifier, et les impasses.
- **« Plan & docs »** (`/console/docs`) : le plan, l'architecture, les décisions, le jeu de données, Plane, la démo et
  le dernier rapport d'évaluation, rendus avec une table des matières. Ils sont servis depuis une liste fixe : tout
  autre fichier, y compris le fichier d'environnement et ses secrets, est hors d'atteinte.

Ce sont des documents de travail pour l'équipe, pas ce site : l'explication publique de chaque bloc est ici, dans
[Core](/fr/core/) et [René App](/fr/app/). Code : `api/app/console.py`, `web/app/console/{review,tasks,journal,docs}/`.
