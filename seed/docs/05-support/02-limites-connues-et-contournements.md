---
title: Limites connues et contournements
book: Support
slug: limites-connues-et-contournements
tags: [support, limites, contournements]
sources: [product.gantt, product.tasks, product.kanban, product.sprints, product.reporting, product.notifications, product.mobile, product.integrations, product.api, product.auth, product.admin, product.search, product.onboarding, BL-06, BL-07, BL-09, BL-11, BL-14, BL-16, BL-17, BL-19, BL-22, BL-23, BL-24, BL-25, BL-15, BL-26, BL-27]
---

# Limites connues et contournements

Liste, à l'usage du support, des limites connues du produit et de ce que l'on peut proposer au client en attendant.
Ne jamais annoncer de date de livraison : indiquer seulement si le sujet est connu de l'équipe produit. Un retour
client qui signale l'une de ces limites est transmis au Product Owner comme demande, avec le compte concerné.

## Vue Gantt : export limité à la zone visible

L'export de la vue Gantt produit une image PNG de la zone affichée uniquement ; il n'existe pas d'export PDF.
Contournement : choisir le zoom au mois pour faire tenir une période plus longue, et exporter plusieurs images
successives pour un projet long.

## Vue Gantt : pas encore de dépendances entre tâches

Les dépendances entre tâches sont en cours de développement (BL-11). Contournement : matérialiser les étapes clés par
des jalons et ordonner les tâches à la main.

## Tâches : pas de tâches récurrentes

Une tâche ne peut pas se recréer automatiquement (BL-07). Contournement : créer à l'avance une tâche par occurrence,
avec son échéance, et les contrôler dans la vue calendrier.

## Tâches : pas de champs personnalisés

Les tâches n'ont pas de champs personnalisés (BL-09). Contournement : utiliser des étiquettes pour classer les tâches.

## Tâches : échéances décalées hors du fuseau de Paris

Bug connu (BL-23) : pour les utilisateurs situés hors du fuseau horaire de Paris, une échéance peut s'afficher décalée
d'un jour. Pas de contournement fiable ; transmettre les cas au Product Owner.

## Tableau Kanban : lenteur et navigation clavier

Au-delà de 500 cartes, le tableau ralentit (BL-14). Contournement : répartir le travail entre plusieurs projets. La
navigation au clavier n'est pas disponible (BL-24).

## Sprints : pas de burndown

Il n'existe pas de graphique burndown (BL-17). Contournement : suivre la vélocité et le tableau Kanban du sprint.

## Rapports : pas de rapport client prêt à envoyer

Contournement : combiner l'export CSV des tableaux de bord, retravaillé dans un tableur, et l'export PNG de la vue
Gantt.

## Notifications Slack en double

Une même notification peut arriver deux fois dans Slack (BL-06). Le sujet est connu ; pas de contournement côté
client.

## Applications mobiles : pas de mode hors ligne

L'application exige une connexion. Contournement : aucun ; les mises à jour sont à faire une fois le réseau retrouvé.

## Intégrations : pas de Microsoft Teams

Il n'existe pas d'intégration Microsoft Teams. Contournement : notifications par e-mail, web ou mobile, ou
intégration Slack pour les équipes qui l'utilisent.

## Intégrations : pas de lien avec GitLab, Bitbucket, Azure DevOps ou un serveur Git auto-hébergé

Seule l'intégration GitHub est en cours (BL-16) ; aucun autre hébergeur de code n'est couvert. Contournement : coller
le lien de la pull request ou de la branche dans un commentaire de la tâche.

## Intégrations : import Jira et Asana incomplet

L'import reprend tâches, responsables, échéances et commentaires, mais pas la structure complète du projet (BL-27) :
les sous-tâches arrivent comme des tâches indépendantes, les sprints et les pièces jointes ne sont pas repris, et
toutes les tâches arrivent dans la première colonne du tableau. Contournement : recréer à la main le sprint en cours
et les colonnes utiles, et ne joindre que les fichiers encore utiles.

## API : jetons sans limite de droits ni d'expiration

Un jeton d'API porte tous les droits du membre qui l'a créé, n'expire pas et ne peut pas être remplacé sans mettre à
jour l'outil qui l'utilise ; un administrateur ne voit pas les jetons de l'espace de travail (BL-26). Contournement :
créer les jetons d'intégration depuis un membre dédié, avec un rôle limité aux projets concernés.

## API : serveur MCP en bêta

Le serveur MCP est en bêta, sans engagement de disponibilité. Les comportements inattendus signalés par les clients
sont transmis au Product Owner avec le compte et l'assistant utilisé.

## Sécurité : pas de SSO SAML, de SCIM ni de journal d'audit

Voir la page « Sécurité et conformité ». Contournement partiel : connexion Google et double authentification
obligatoire pour l'espace de travail.

## Recherche et prise en main

Pas de filtre par auteur dans la recherche (BL-22). Pas de checklist de démarrage (BL-25) ni de modèles de projets
partagés (BL-15) : orienter les nouveaux clients vers le projet d'exemple et le centre d'aide.
