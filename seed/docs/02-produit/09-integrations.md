---
title: Intégrations
book: Produit
slug: module-integrations
tags: [module, intégrations, slack, google drive, github, trello, api]
sources: [product.integrations, BL-05, BL-06, BL-16, release 4.11]
---

# Intégrations

**Statut : partiel**

## Intégrations : rôle du module

Les intégrations relient Cadenza aux outils que les équipes utilisent déjà, pour éviter les ressaisies et garder
l'information au même endroit.

## Intégrations : fonctionnalités disponibles

- **Slack** : envoi des notifications Cadenza dans Slack.
- **Google Drive** : ajout de fichiers Google Drive en pièces jointes.
- **GitHub** : en cours de développement (BL-16), pour lier une pull request à une tâche.
- **Import Trello** (version 4.11) : import de tableaux Trello à partir d'un fichier d'export JSON ; chaque liste
  devient une colonne, chaque carte une tâche avec ses commentaires ; rapport des membres à inviter.
- **API publique** : accès programmatique aux données de l'espace de travail.

## Intégrations : limites connues

- Pas d'intégration Microsoft Teams.

Les équipes qui utilisent Microsoft Teams reçoivent les notifications Cadenza par e-mail, sur le web ou sur mobile.

## Intégrations : pourquoi le statut est « partiel »

L'intégration GitHub n'est pas encore livrée, et l'intégration Slack se limite aux notifications, avec un problème de
doublons connu (BL-06).

## Intégrations : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-05 | Importer des tableaux depuis Trello | story | Terminé | haute | 13 |
| BL-06 | Slack : regrouper les notifications et supprimer les doublons | story | Backlog | moyenne | non estimé |
| BL-16 | GitHub : lier une pull request à une tâche | story | En cours | moyenne | 5 |
