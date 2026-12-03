---
title: "PRD : Import de tableaux depuis Trello"
book: PRD
slug: prd-import-de-tableaux-depuis-trello
tags: [prd, intégrations, import, trello, acquisition, livré]
sources: [BL-05, product.integrations, release 4.11, BL-14, strategy.north_star_metric]
---

# PRD : Import de tableaux depuis Trello

## Import Trello : en-tête

- **Fonctionnalité** : Importer des tableaux depuis Trello
- **Élément de backlog** : BL-05
- **Module** : Intégrations
- **Statut** : livré en version 4.11
- **Estimation** : 13 points (story de référence pour l'estimation)
- **Priorité** : haute
- **Objectif rattaché** : métrique north star (espaces de travail actifs chaque semaine), par l'acquisition

## Import Trello : problème

Une équipe qui travaille dans Trello et souhaite passer à Cadenza devait ressaisir ses tableaux, ses cartes et ses
commentaires. Ce coût de migration freine le passage à Cadenza, en particulier pour les équipes qui ont un historique
important.

## Import Trello : utilisateurs

L'administrateur d'un espace de travail qui organise la migration de son équipe. L'import est ponctuel : il a lieu au
démarrage, une fois par tableau.

## Import Trello : périmètre

- Import à partir d'un fichier d'export JSON Trello.
- Chaque liste Trello devient une colonne, chaque carte une tâche, avec ses commentaires.
- Reprise des membres et des pièces jointes des cartes.
- Rapport de fin d'import listant les membres Trello sans compte Cadenza, à inviter.
- Barre de progression pour les imports de plus de 1 000 cartes ; l'import continue si l'utilisateur quitte la page.

## Import Trello : hors périmètre

- Synchronisation continue entre Trello et Cadenza : l'import est ponctuel.
- Import depuis d'autres outils.
- Création automatique de comptes pour les membres Trello : ils sont listés, l'administrateur les invite.

## Import Trello : user story

**En tant qu'**administrateur d'un espace de travail, **je veux** importer mes tableaux Trello avec leurs cartes,
listes, membres et pièces jointes, **afin que** mon équipe puisse passer à Cadenza sans ressaisie.

## Import Trello : critères d'acceptation

1. **Étant donné** un fichier d'export JSON Trello valide, **quand** je lance l'import, **alors** chaque liste devient
   une colonne et chaque carte une tâche, avec ses commentaires.
2. **Étant donné** des membres Trello sans compte Cadenza, **quand** l'import se termine, **alors** un rapport liste
   les membres à inviter.
3. **Étant donné** un import de plus de 1 000 cartes, **quand** il est en cours, **alors** une barre de progression
   s'affiche et je peux quitter la page sans l'interrompre.

## Import Trello : indicateurs de succès

- Nombre d'imports Trello menés à terme.
- Part des espaces de travail ayant importé un tableau Trello qui sont encore actifs plusieurs semaines après.
- Nombre de membres invités à partir du rapport de fin d'import.

## Import Trello : risques et dépendances

- Gros volumes : un tableau Trello importé peut dépasser 500 cartes, seuil au-delà duquel le tableau Kanban de
  Cadenza ralentit (BL-14).
- Fichiers d'export incomplets ou invalides : l'import doit échouer proprement avec un message compréhensible.
- Correspondance des membres : un membre Trello n'a pas forcément de compte Cadenza.

## Import Trello : suivi après livraison

Livré en version 4.11, en même temps que le résumé quotidien des notifications par e-mail. L'accélération des grands
tableaux Kanban (BL-14, 8 points, priorité haute) est à faire.
