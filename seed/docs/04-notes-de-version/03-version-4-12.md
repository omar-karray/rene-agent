---
title: Notes de version 4.12
book: Notes de version
slug: notes-de-version-4-12
tags: [notes de version, 4.12, mobile, notifications, push, ios, android, mcp, assistants ia, export, pdf, markdown, automatisations, portail client, bêta]
sources: [release 4.12, product.notifications, product.mobile, product.api, product.tasks, product.automations, product.client_portal]
days_ago: 21
---

# Notes de version 4.12

## Version 4.12 : nouveautés principales

La version 4.12 introduit un **nouveau moteur de notifications push pour les applications iOS et Android**, le
**serveur MCP en bêta**, qui permet aux assistants IA des clients de travailler dans Cadenza, et deux nouveaux
**exports** : une tâche en PDF, un projet en Markdown. Elle ouvre aussi en **bêta ouverte** deux fonctions attendues
dans la version suivante : les **automatisations** et le **portail client**.

## Version 4.12 : nouveau moteur de notifications push

Les notifications push des applications mobiles Cadenza, sur iOS comme sur Android, reposent désormais sur un
nouveau moteur. Les notifications web et par e-mail, ainsi que le résumé quotidien par e-mail, ne sont
pas concernés par ce changement.

## Version 4.12 : serveur MCP en bêta

Les clients qui utilisent un assistant IA compatible avec le protocole MCP peuvent le connecter à Cadenza. L'assistant
lit les projets et les tâches de l'utilisateur, et crée ou met à jour des tâches à sa demande, avec ses droits.
Le serveur MCP est proposé en bêta, sans engagement de disponibilité.

## Version 4.12 : exports PDF d'une tâche et Markdown d'un projet

- « Exporter en PDF », dans le menu d'une tâche, produit une fiche imprimable : titre, description avec sa mise en
  forme et ses images, sous-tâches, commentaires dans l'ordre chronologique et liste des pièces jointes.
- « Exporter en Markdown », dans le menu d'un projet, produit un fichier avec toutes les tâches du projet, leur
  statut, leur description et leurs sous-tâches, prêt à verser dans une documentation ou un dépôt de code.

L'export de la vue Gantt ne change pas : il reste une image PNG de la zone affichée.

## Version 4.12 : automatisations et portail client en bêta ouverte

Les administrateurs peuvent activer dès maintenant, depuis les paramètres d'un projet :

- les **automatisations** (offres Business et Enterprise) : des règles « quand… si… alors… » qui déplacent, assignent,
  étiquettent, commentent ou envoient un e-mail quand une tâche change ;
- le **portail client** (offres Team, Business et Enterprise) : une vue en lecture seule de l'avancement d'un projet,
  partagée avec le client par un lien.

Les deux fonctions sont en bêta ouverte jusqu'à leur disponibilité générale.

## Version 4.12 : pour qui

Le nouveau moteur concerne tous les utilisateurs des applications mobiles Cadenza, en particulier les équipes qui
suivent et mettent à jour leurs tâches depuis leur téléphone, hors du bureau. Le serveur MCP s'adresse aux équipes
qui travaillent déjà avec un assistant IA et veulent qu'il consulte et tienne à jour leurs tâches. Les exports, les
automatisations et le portail client s'adressent aux équipes qui rendent compte de leur travail, en interne ou à
leurs clients.

## Version 4.12 : ce que les utilisateurs doivent faire

Mettre à jour l'application Cadenza sur leur téléphone vers la version 4.12. Pour le serveur MCP, suivre la page
« API, webhooks et serveur MCP ».

## Version 4.12 : références internes

- Modules : Notifications et Applications mobiles ; API, webhooks et serveur MCP ; Listes et tâches (exports) ;
  Automatisations ; Portail client.
- Suivi : les notifications mobiles relèvent de l'objectif O3, Fiabiliser l'expérience mobile (KR3.1 : zéro
  incident de notification mobile ouvert plus de 7 jours).
