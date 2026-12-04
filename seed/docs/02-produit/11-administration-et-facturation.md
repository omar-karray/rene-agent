---
title: Administration et facturation
book: Produit
slug: module-administration-et-facturation
tags: [module, administration, facturation, membres, invitations, audit, api]
sources: [product.admin, product.api, BL-12, BL-13, BL-19, company.plans]
---

# Administration et facturation

**Statut : disponible**

## Administration et facturation : rôle du module

Le module sert aux administrateurs d'un espace de travail : gérer qui en fait partie, avec quels droits, et suivre
l'abonnement.

## Administration et facturation : fonctionnalités disponibles

- Gestion des membres et de leurs rôles.
- Invitation des membres par e-mail : l'administrateur saisit l'adresse, Cadenza envoie un e-mail avec un lien
  d'invitation à usage unique, valable 7 jours. Une invitation peut être renvoyée depuis la liste des membres.
- Facturation par siège : chaque utilisateur facturé occupe un siège, au prix par siège et par mois de l'offre
  choisie.
- Factures au format PDF.
- Rubrique API : consommation de l'API du jour et des 30 derniers jours, souscription et résiliation de l'option API
  étendue. Quand l'option est souscrite, la facture mensuelle porte une ligne « Option API étendue » et, le cas
  échéant, une ligne « Dépassement API » pour les dépassements du mois précédent, détaillés par jour (règles de calcul
  dans « Offres et tarifs »).

## Administration et facturation : limites connues

- Pas de journal d'audit (BL-19).
- Page de facturation à refondre (BL-12).

## Administration et facturation : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-12 | Refonte de la page de facturation | chore | À faire | moyenne | 5 |
| BL-13 | Migrer la base de données vers PostgreSQL 16 | chore | En cours | moyenne | 5 |
| BL-19 | Journal d'audit des actions des administrateurs | story | Backlog | moyenne | non estimé |

BL-13 est un chantier technique sans effet visible pour les utilisateurs.

## Administration et facturation : journal d'audit et offre Enterprise

Le journal d'audit figure dans l'offre Enterprise avec la mention « prévu ». Il est étiqueté sécurité et enterprise
dans le backlog et concerne l'objectif O1 (Conquérir les grands comptes).
