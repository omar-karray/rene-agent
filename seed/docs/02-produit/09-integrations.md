---
title: Intégrations
book: Produit
slug: module-integrations
tags: [module, intégrations, slack, discord, google drive, github, trello, jira, asana, import]
sources: [product.integrations, BL-05, BL-06, BL-16, BL-27, BL-35, release 4.11]
---

# Intégrations

**Statut : partiel**

## Intégrations : rôle du module

Les intégrations relient Cadenza aux outils que les équipes utilisent déjà, pour éviter les ressaisies et garder
l'information au même endroit. L'API publique, les webhooks et le serveur MCP, qui servent aux outils que les clients
écrivent ou branchent eux-mêmes, ont leur propre page : « API, webhooks et serveur MCP ».

## Intégrations : fonctionnalités disponibles

- **Slack** : envoi des notifications Cadenza dans Slack.
- **Discord** (version 4.11) : envoi des notifications d'un projet dans un salon d'un serveur Discord, sur le même
  principe que Slack. Un administrateur du serveur Discord autorise Cadenza, puis on choisit un salon par projet.
  Les événements envoyés sont la création d'une tâche, son changement de statut, un nouveau commentaire et une
  mention ; chaque message contient le titre de la tâche et un lien vers elle.
- **Google Drive** : ajout de fichiers Google Drive en pièces jointes.
- **GitHub** : en cours de développement (BL-16), pour lier une pull request à une tâche.
- **Import Trello** (version 4.11) : import de tableaux Trello à partir d'un fichier d'export JSON ; chaque liste
  devient une colonne, chaque carte une tâche avec ses commentaires ; rapport des membres à inviter.
- **Import Jira et Asana** (version 4.11) : import d'un projet Jira ou Asana avec ses tâches, leurs responsables,
  leurs échéances et leurs commentaires ; rapport des membres à inviter, comme pour Trello.

## Intégrations : limites connues

- Pas d'intégration Microsoft Teams.
- Discord : notifications seulement, pas de création de tâche depuis Discord ; un seul salon par projet, qui reçoit
  tous les événements du projet, sans fil de discussion par tâche (BL-35).
- Pas d'intégration GitLab, Bitbucket ni Azure DevOps, ni avec un serveur Git auto-hébergé.
- Import Jira et Asana : sous-tâches importées comme tâches indépendantes, sprints et pièces jointes non repris,
  statuts non reliés aux colonnes (BL-27).

Les équipes qui utilisent Microsoft Teams reçoivent les notifications Cadenza par e-mail, sur le web ou sur mobile.
Après un import Jira ou Asana, les tâches arrivent dans la première colonne du tableau et les sous-tâches à plat ; les
pièces jointes restent dans l'outil d'origine.

## Intégrations : pourquoi le statut est « partiel »

L'intégration GitHub n'est pas encore livrée et aucun autre hébergeur de code n'est couvert ; les intégrations Slack
et Discord se limitent aux notifications, avec un problème de doublons connu pour Slack (BL-06) ; l'import Jira et
Asana ne reprend pas encore toute la structure d'un projet (BL-27).

## Intégrations : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-05 | Importer des tableaux depuis Trello | story | Terminé | haute | 13 |
| BL-06 | Slack : regrouper les notifications et supprimer les doublons | story | Backlog | moyenne | non estimé |
| BL-16 | GitHub : lier une pull request à une tâche | story | En cours | moyenne | 5 |
| BL-27 | Import Jira et Asana : reprendre sous-tâches, sprints, pièces jointes et statuts | story | Backlog | moyenne | non estimé |
| BL-35 | Discord : un fil par tâche et choix des événements par salon | story | Backlog | basse | non estimé |

L'intégration Discord est indépendante de l'intégration Slack : le problème de doublons de Slack (BL-06) ne la
concerne pas.
