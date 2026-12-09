---
title: Automatisations
book: Produit
slug: module-automatisations
tags: [module, automatisations, règles, déclencheurs, actions, offres]
sources: [product.automations, BL-28, BL-07, release 4.12, release 4.13, company.plans]
---

# Automatisations

**Statut : disponible**

## Automatisations : rôle du module

Les automatisations évitent les gestes répétitifs dans un projet, sans écrire de code. Une automatisation est une
règle de la forme « quand… si… alors… » : quand un événement se produit sur une tâche (le déclencheur), si la tâche
remplit certaines conditions, alors Cadenza exécute une ou plusieurs actions. Exemple : « quand une tâche passe dans
la colonne Terminé, si elle porte l'étiquette Livrable, alors envoyer un e-mail au client ».

Les automatisations ont été proposées en bêta ouverte avec la version 4.12, puis rendues disponibles pour tous les
espaces de travail concernés avec la version 4.13.

## Automatisations : fonctionnalités disponibles

- **Déclencheurs** : une tâche est créée ; une tâche change de statut (vers une colonne choisie) ; le responsable
  d'une tâche change ; une étiquette est ajoutée ; un commentaire est ajouté.
- **Conditions** (facultatives) : la tâche porte une étiquette donnée, a un responsable donné, ou vient d'une colonne
  donnée.
- **Actions** : déplacer la tâche dans une colonne, assigner un membre, ajouter ou retirer une étiquette, publier un
  commentaire, envoyer un e-mail à un membre ou à une adresse externe (par exemple le client).
- **Une seule exécution par événement** : une automatisation ne s'exécute qu'une fois pour un même événement, et une
  action réalisée par une automatisation ne déclenche pas d'autre automatisation. Les enchaînements en boucle sont
  donc impossibles.
- **Historique des exécutions** (version 4.13) : pour chaque automatisation, la liste des exécutions des 30 derniers
  jours, avec la tâche concernée et le résultat de chaque action.
- Une automatisation se crée, se met en pause ou se supprime depuis les paramètres du projet, par un administrateur
  de l'espace de travail ou un membre ayant le rôle de responsable du projet.

## Automatisations : offres

| Offre | Automatisations |
|---|---|
| Gratuit | non disponible |
| Team | non disponible |
| Business | jusqu'à 20 automatisations actives par espace de travail |
| Enterprise | sans limite |

## Automatisations : limites connues

- Pas de déclencheur lié aux échéances (échéance proche ou dépassée).
- Une automatisation ne s'applique qu'au projet où elle est créée ; pas de règle commune à tout l'espace de travail.
- Pas de règle planifiée : une automatisation ne recrée pas de tâche à date fixe (les tâches récurrentes sont un
  sujet distinct, BL-07).
- Les actions restent dans Cadenza et l'e-mail : pas d'action vers Slack, Discord ou un webhook.

## Automatisations : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-28 | Automatisations de projet : déclencheurs, conditions et actions | story | Terminé | haute | 13 |
| BL-07 | Tâches récurrentes (quotidiennes, hebdomadaires, mensuelles) | story | Backlog | basse | non estimé |
