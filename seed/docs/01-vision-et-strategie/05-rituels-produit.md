---
title: Rituels produit
book: Vision et stratégie
slug: rituels-produit
tags: [organisation, sprint, estimation, équipe]
sources: [strategy.delivery, company.team, company.glossary.sprint, backlog.reference]
---

# Rituels produit

Organisation de l'équipe produit et technique de Cadenza : qui décide quoi, à quel rythme, et comment le travail est
estimé.

## Équipe et rôles

- **Nadia Benali**, Chief Product Officer : arbitre la stratégie et le choix de la lentille du semestre.
- **Camille Moreau**, Product Owner : tient le backlog, analyse les retours clients, rédige les user stories et
  propose le contenu des sprints.
- **Romain Petit**, Tech lead : valide les estimations en points.
- **Inès Faure**, Responsable support, et **Hugo Lambert**, Customer Success Manager : remontent les retours clients
  et les risques de départ.
- **Julien Mercier**, Account Executive grands comptes : remonte les demandes des prospects et clients Enterprise.

Le Product Owner reçoit environ 180 retours clients par semaine sur trois canaux (e-mails, tickets, commentaires).

## Squads et capacité

- Deux squads livrent le produit.
- Un sprint dure **14 jours** (2 semaines).
- La capacité de référence est de **40 points par sprint** pour les deux squads ensemble. Elle correspond à la
  vélocité moyenne observée et sert de plafond lors de la composition d'un sprint.

## Cycle d'un sprint

- **Affinage du backlog** : le Product Owner présente les candidats, avec les retours clients qui les justifient ;
  l'équipe pose ses questions et découpe les éléments trop gros.
- **Planification** : le contenu est choisi dans la limite de 40 points, en appliquant les principes de priorisation
  (bugs bloquants d'abord, Must limités à 60 % de la capacité).
- **Revue de sprint** : démonstration de ce qui est terminé.
- **Rétrospective** : amélioration du fonctionnement de l'équipe.

## Estimation en points

Les estimations utilisent la suite de Fibonacci. Elles sont relatives : une nouvelle story est comparée à des stories
déjà livrées dont l'effort réel est connu. Les stories de référence sont :

| Points | Story de référence |
|---|---|
| 2 | BL-01 Exporter une liste de tâches en CSV |
| 3 | BL-02 Exporter la vue Gantt en image PNG |
| 5 | BL-03 Mentionner un membre dans un commentaire avec notification |
| 8 | BL-04 Vue calendrier des échéances |
| 13 | BL-05 Importer des tableaux depuis Trello |

Une story estimée au-delà de 13 points est découpée avant d'entrer dans un sprint.

## Format des user stories

Chaque story suit le format « En tant que… je veux… afin de… » et porte au moins deux critères d'acceptation au
format Étant donné / Quand / Alors. Le backlog est tenu dans l'outil de suivi du projet « Cadenza » (identifiant CAD).
