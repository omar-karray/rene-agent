---
title: Notes de version 4.11
book: Notes de version
slug: notes-de-version-4-11
tags: [notes de version, 4.11, trello, jira, asana, import, notifications, e-mail, api, webhooks, quotas, discord]
sources: [release 4.11, BL-05, BL-18, product.integrations, product.notifications, product.api, company.plans]
days_ago: 42
---

# Notes de version 4.11

## Version 4.11 : nouveautés principales

La version 4.11 apporte cinq nouveautés : l'**import de tableaux depuis Trello**, l'**import de projets depuis Jira
et Asana**, le **résumé quotidien des notifications par e-mail**, l'**intégration Discord**, et la **version 2 de
l'API publique** avec une nouvelle version des **webhooks**, des quotas par offre et l'option API étendue.

## Version 4.11 : import de tableaux depuis Trello

Les administrateurs d'un espace de travail peuvent importer leurs tableaux Trello pour que leur équipe passe à
Cadenza sans ressaisie.

- L'import part d'un fichier d'export JSON Trello.
- Chaque liste Trello devient une colonne, chaque carte une tâche, avec ses commentaires.
- À la fin de l'import, un rapport liste les membres Trello qui n'ont pas encore de compte Cadenza, pour que
  l'administrateur les invite.
- Pour les imports de plus de 1 000 cartes, une barre de progression s'affiche ; vous pouvez quitter la page sans
  interrompre l'import.

## Version 4.11 : import de projets depuis Jira et Asana

Les administrateurs peuvent aussi importer un projet Jira ou Asana. L'import reprend les tâches, leurs responsables,
leurs échéances et leurs commentaires, et se termine par le même rapport des membres à inviter que l'import Trello.
Les sous-tâches arrivent comme des tâches indépendantes ; les sprints, les pièces jointes et les statuts d'origine ne
sont pas repris dans cette première version.

## Version 4.11 : résumé quotidien par e-mail

Plutôt que de recevoir un e-mail par notification, chaque membre peut recevoir un résumé quotidien qui regroupe ses
notifications de la journée en un seul e-mail. Les notifications web et mobiles ne changent pas.

## Version 4.11 : intégration Discord

Les équipes qui travaillent sur Discord peuvent y recevoir les notifications de leurs projets, comme avec Slack.

- Un administrateur du serveur Discord autorise Cadenza, puis chaque projet est relié à un salon.
- Sont envoyés : la création d'une tâche, son changement de statut, un nouveau commentaire et une mention, avec un
  lien vers la tâche.

## Version 4.11 : API publique v2 et webhooks

- La version 2 de l'API publique est disponible ; la documentation décrit désormais cette version.
- Les webhooks passent à une nouvelle version : chaque envoi est signé, pour que le client vérifie qu'il vient bien
  de Cadenza, et un envoi auquel l'adresse de réception ne répond pas est retenté automatiquement.
- Les événements couverts restent la création d'une tâche, son changement de statut et l'ajout d'un commentaire.
- L'API v2 applique un quota journalier de requêtes par espace de travail, selon l'offre : 1 000 (Gratuit),
  10 000 (Team), 50 000 (Business), 200 000 (Enterprise). La consommation est visible dans l'administration,
  rubrique API.
- Nouvelle **option API étendue** (49 € par mois) pour les offres payantes : au-delà du quota, les requêtes ne sont
  plus refusées mais facturées par tranche de 10 000 requêtes (détail dans « Offres et tarifs »).

## Version 4.11 : références internes

- Import Trello : élément de backlog BL-05 (13 points), module Intégrations, PRD « PRD : Import de tableaux depuis
  Trello ».
- Import Jira et Asana : module Intégrations ; la suite est suivie dans BL-27.
- Résumé quotidien : élément de backlog BL-18 (5 points), module Notifications.
- Intégration Discord : module Intégrations ; la suite est suivie dans BL-35.
- API v2, webhooks et quotas : module API, webhooks et serveur MCP ; facturation de l'option : « Offres et tarifs ».
