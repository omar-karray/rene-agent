---
title: Portail client
book: Produit
slug: module-portail-client
tags: [module, portail client, partage, clients, avancement, jalons, offres]
sources: [product.client_portal, product.reporting, BL-29, BL-30, release 4.12, release 4.13, company.plans]
---

# Portail client

**Statut : disponible**

## Portail client : rôle du module

Le portail client donne à un client externe une vue en lecture seule de l'avancement de son projet, par un simple
lien, sans compte Cadenza. Il s'adresse aux équipes qui travaillent pour des clients : agences, studios, cabinets de
conseil, opérateurs qui rendent compte à des élus.

Le portail a été proposé en bêta ouverte avec la version 4.12, puis rendu disponible pour tous les espaces de travail
concernés avec la version 4.13. Il répond en partie à la limite « Pas de rapport client prêt à envoyer » du module
Tableaux de bord et rapports : le client consulte l'avancement en ligne, mais il ne reçoit pas de document.

## Portail client : ce que voit le client

- L'avancement global du projet : la part des tâches terminées.
- La liste des jalons du projet, avec leur date et leur état (à venir, atteint, en retard).
- Les tâches que l'équipe a choisi de montrer, avec leur titre, leur statut et leur échéance.

Ne sont **jamais** affichés dans le portail : les tâches non sélectionnées, les commentaires, les pièces jointes, les
responsables et les étiquettes.

## Portail client : fonctionnalités disponibles

- Activation du portail depuis les paramètres du projet, par un responsable du projet ou un administrateur.
- Choix des tâches visibles : une case « Visible dans le portail » sur chaque tâche ; aucune tâche n'est visible tant
  qu'elle n'a pas été cochée.
- Lien de partage secret, révocable à tout moment ; un nouveau lien remplace l'ancien.
- Date d'expiration facultative du lien (version 4.13).
- Mise à jour en continu : le portail reflète l'état du projet au moment où le client l'ouvre.

## Portail client : offres

Le portail client est disponible dans les offres payantes : Team, Business et Enterprise. Il n'est pas proposé dans
l'offre Gratuit.

## Portail client : limites connues

- Lecture seule : le client ne peut ni commenter ni valider un livrable depuis le portail (BL-30).
- Pas de vue Gantt ni de frise dans le portail, et pas d'export : les jalons y sont présentés sous forme de liste.
- Un seul lien par projet : tous les interlocuteurs du client voient le même portail.
- Pas de personnalisation aux couleurs de l'équipe ou de l'agence.

## Portail client : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-29 | Portail client : partager l'avancement d'un projet par lien | story | Terminé | haute | 8 |
| BL-30 | Portail client : validation des livrables et commentaires du client | story | Backlog | moyenne | non estimé |

Le cadrage du portail est décrit dans le PRD « PRD : Portail client ».
