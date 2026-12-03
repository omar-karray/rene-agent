---
title: Intégrations
book: Produit
slug: module-integrations
tags: [module, intégrations, slack, google drive, github, trello, jira, asana, import]
sources: [product.integrations, BL-05, BL-06, BL-16, BL-27, release 4.11]
---

# Intégrations

**Statut : partiel**

## Intégrations : rôle du module

Les intégrations relient Cadenza aux outils que les équipes utilisent déjà, pour éviter les ressaisies et garder
l'information au même endroit. L'API publique, les webhooks et le serveur MCP, qui servent aux outils que les clients
écrivent ou branchent eux-mêmes, ont leur propre page : « API, webhooks et serveur MCP ».

## Intégrations : fonctionnalités disponibles

- **Slack** : envoi des notifications Cadenza dans Slack.
- **Google Drive** : ajout de fichiers Google Drive en pièces jointes.
- **GitHub** : en cours de développement (BL-16), pour lier une pull request à une tâche.
- **Import Trello** (version 4.11) : import de tableaux Trello à partir d'un fichier d'export JSON ; chaque liste
  devient une colonne, chaque carte une tâche avec ses commentaires ; rapport des membres à inviter.
- **Import Jira et Asana** (version 4.11) : import d'un projet Jira ou Asana avec ses tâches, leurs responsables,
  leurs échéances et leurs commentaires ; rapport des membres à inviter, comme pour Trello.

## Intégrations : limites connues

- Pas d'intégration Microsoft Teams.
- Pas d'intégration GitLab, Bitbucket ni Azure DevOps, ni avec un serveur Git auto-hébergé.
- Import Jira et Asana : sous-tâches importées comme tâches indépendantes, sprints et pièces jointes non repris,
  statuts non reliés aux colonnes (BL-27).

Les équipes qui utilisent Microsoft Teams reçoivent les notifications Cadenza par e-mail, sur le web ou sur mobile.
Après un import Jira ou Asana, les tâches arrivent dans la première colonne du tableau et les sous-tâches à plat ; les
pièces jointes restent dans l'outil d'origine.

## Intégrations : pourquoi le statut est « partiel »

L'intégration GitHub n'est pas encore livrée et aucun autre hébergeur de code n'est couvert ; l'intégration Slack se
limite aux notifications, avec un problème de doublons connu (BL-06) ; l'import Jira et Asana ne reprend pas encore
toute la structure d'un projet (BL-27).

## Intégrations : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-05 | Importer des tableaux depuis Trello | story | Terminé | haute | 13 |
| BL-06 | Slack : regrouper les notifications et supprimer les doublons | story | Backlog | moyenne | non estimé |
| BL-16 | GitHub : lier une pull request à une tâche | story | En cours | moyenne | 5 |
| BL-27 | Import Jira et Asana : reprendre sous-tâches, sprints, pièces jointes et statuts | story | Backlog | moyenne | non estimé |
