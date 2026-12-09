---
title: Notifications
book: Produit
slug: module-notifications
tags: [module, notifications, e-mail, push, slack, discord]
sources: [product.notifications, BL-06, BL-18, release 4.11, release 4.12]
---

# Notifications

**Statut : disponible**

## Notifications : rôle du module

Les notifications préviennent les membres de ce qui les concerne, par exemple une mention dans un commentaire, sur le
web, par e-mail ou sur leur téléphone.

## Notifications : fonctionnalités disponibles

- Notifications web, dans l'application.
- Notifications par e-mail.
- Résumé quotidien par e-mail (version 4.11) : un seul e-mail par jour qui regroupe les notifications.
- Notifications push sur les applications mobiles iOS et Android, avec un nouveau moteur depuis la version 4.12.

Les notifications vers Slack et vers Discord sont fournies par les intégrations Slack et Discord (voir la page
« Intégrations »). Les automatisations peuvent aussi envoyer un e-mail (voir la page « Automatisations »).

## Notifications : limites connues

- Doublons de notifications avec l'intégration Slack (BL-06) : la même notification peut arriver deux fois dans
  Slack, à la création puis à la mise à jour d'une tâche.

## Notifications : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-18 | Résumé quotidien des notifications par e-mail | story | Terminé | moyenne | 5 |
| BL-06 | Slack : regrouper les notifications et supprimer les doublons | story | Backlog | moyenne | non estimé |

BL-06 est rattaché au module Intégrations. La solution envisagée est de regrouper les événements d'une même tâche sur
1 minute et de dédoublonner.

## Notifications : lien avec les objectifs

Les notifications mobiles sont suivies par l'OKR O3 (Fiabiliser l'expérience mobile), dont le résultat clé KR3.1 est
de n'avoir aucun incident de notification mobile ouvert plus de 7 jours.
