---
title: "PRD : Vue calendrier des échéances"
book: PRD
slug: prd-vue-calendrier-des-echeances
tags: [prd, tâches, calendrier, vues, livré]
sources: [BL-04, product.tasks, release 4.10, BL-23, BL-07, strategy.north_star_metric]
---

# PRD : Vue calendrier des échéances

## Vue calendrier : en-tête

- **Fonctionnalité** : Vue calendrier des échéances
- **Élément de backlog** : BL-04
- **Module** : Listes et tâches
- **Statut** : livré en version 4.10
- **Estimation** : 8 points (story de référence pour l'estimation)
- **Priorité** : haute
- **Objectif rattaché** : métrique north star (espaces de travail actifs chaque semaine), par l'usage régulier

## Vue calendrier : problème

Avant cette fonctionnalité, les échéances n'étaient visibles que tâche par tâche, dans les listes ou le tableau Kanban
d'un projet. Une cheffe de projet qui mène plusieurs projets en parallèle ne pouvait pas voir d'un coup d'œil quelles
semaines concentraient trop d'échéances, ni réorganiser rapidement son planning.

## Vue calendrier : utilisateurs

La cheffe de projet qui suit plusieurs projets à la fois, notamment en agence, et qui doit répartir la charge entre
les semaines. Usage attendu : consultation plusieurs fois par semaine, lors de la planification.

## Vue calendrier : périmètre

- Calendrier mensuel des tâches qui ont une échéance, sur l'ensemble des projets de l'utilisateur.
- Couleur par projet.
- Déplacement d'une tâche par glisser-déposer pour changer son échéance, tracé dans l'historique de la tâche.
- Lien « +N » quand un jour compte plus de 4 tâches, qui ouvre la liste complète du jour.

## Vue calendrier : hors périmètre

- Tâches récurrentes (BL-07, sujet distinct).
- Synchronisation avec un calendrier externe.
- Affichage des tâches sans échéance.

## Vue calendrier : user story

**En tant que** cheffe de projet, **je veux** voir les tâches de mes projets dans un calendrier mensuel selon leur
échéance, **afin de** repérer d'un coup d'œil les semaines surchargées.

## Vue calendrier : critères d'acceptation

1. **Étant donné** des tâches avec une échéance, **quand** j'ouvre la vue calendrier, **alors** chaque tâche apparaît
   le jour de son échéance, colorée par projet.
2. **Étant donné** une tâche dans le calendrier, **quand** je la glisse sur un autre jour, **alors** son échéance est
   mise à jour et l'historique de la tâche le trace.
3. **Étant donné** plus de 4 tâches le même jour, **quand** j'affiche le mois, **alors** un lien « +N » ouvre la liste
   complète du jour.

## Vue calendrier : indicateurs de succès

- Part des espaces de travail actifs qui ouvrent la vue calendrier au moins une fois par semaine.
- Nombre d'échéances modifiées depuis le calendrier par glisser-déposer.
- Retours clients mentionnant la vue calendrier, après livraison.

## Vue calendrier : risques et dépendances

- Gestion des fuseaux horaires : une échéance doit tomber le même jour pour tous les membres, où qu'ils soient.
- Performance de l'affichage pour les utilisateurs qui suivent beaucoup de projets.

## Vue calendrier : suivi après livraison

Livrée en version 4.10. Un bug a été ouvert depuis : les échéances sont décalées d'un jour pour les utilisateurs hors
du fuseau horaire de Paris (BL-23, priorité haute, à faire). Il concerne l'affichage des échéances en général, et donc
aussi le calendrier.
