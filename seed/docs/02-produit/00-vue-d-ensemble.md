---
title: Vue d'ensemble du produit
book: Produit
slug: vue-d-ensemble-du-produit
tags: [produit, catalogue, modules, glossaire]
sources: [company.pitch, company.glossary, product.modules]
---

# Vue d'ensemble du produit

Cadenza est un logiciel SaaS de gestion de projet pour les équipes de 5 à 2 000 personnes : tableaux Kanban, listes,
vue Gantt, sprints, commentaires et intégrations, complétés par des automatisations, un portail client et un
assistant IA en bêta, Spart AI. Ce livre décrit chaque module tel qu'il existe aujourd'hui, avec
ses limites connues. Il fait référence pour savoir si une demande client porte sur une fonction existante, partielle
ou absente.

## Statuts des modules

Chaque module porte un statut :

- **disponible** : le module couvre son usage principal ; il peut avoir des limites connues.
- **partiel** : une partie importante de l'usage attendu n'est pas couverte.
- **absent** : le module n'existe pas dans le produit.

## Catalogue des modules

| Module | Statut | Page |
|---|---|---|
| Tableaux Kanban | disponible | Tableaux Kanban |
| Listes et tâches | disponible | Listes et tâches |
| Vue Gantt | partiel | Vue Gantt |
| Sprints et backlog | disponible | Sprints et backlog |
| Tableaux de bord et rapports | partiel | Tableaux de bord et rapports |
| Commentaires et mentions | disponible | Commentaires et mentions |
| Notifications | disponible | Notifications |
| Applications mobiles | disponible | Applications mobiles |
| Intégrations | partiel | Intégrations |
| Authentification et sécurité | partiel | Authentification et sécurité |
| Administration et facturation | disponible | Administration et facturation |
| Recherche | disponible | Recherche |
| Prise en main | partiel | Prise en main |
| API, webhooks et serveur MCP | disponible | API, webhooks et serveur MCP |
| Assistant Spart AI | partiel | Assistant Spart AI |
| Automatisations | disponible | Automatisations |
| Portail client | disponible | Portail client |

Aucun module du catalogue n'a aujourd'hui le statut « absent ». Les fonctions manquantes sont décrites dans les
limites connues de chaque module.

## Glossaire produit

| Terme | Définition |
|---|---|
| Espace de travail | Compte client ; contient des projets et des membres. |
| Projet | Ensemble de tâches partagé par une équipe. |
| Tâche | Unité de travail, avec responsable, échéance, étiquettes et sous-tâches. |
| Tableau | Vue Kanban d'un projet (colonnes par statut). |
| Vue Gantt | Frise chronologique des tâches et jalons d'un projet. |
| Jalon | Échéance clé d'un projet, affichée dans la vue Gantt. |
| Sprint | Période de 2 semaines avec un engagement en points. |
| Étiquette | Libellé libre posé sur une tâche. |
| Siège | Utilisateur facturé dans un espace de travail. |
| Automatisation | Règle « quand… si… alors… » qui exécute des actions sur les tâches d'un projet. |
| Portail client | Vue en lecture seule de l'avancement d'un projet, partagée avec un client par un lien. |
| Spart AI | Assistant IA intégré à Cadenza (bêta). |
| Quota de l'API | Nombre de requêtes à l'API publique autorisées par jour et par espace de travail. |

Ce vocabulaire est utilisé tel quel dans l'interface, la documentation et les user stories.

## Comment lire une page module

Chaque page module suit la même structure : rôle du module, fonctionnalités disponibles, limites connues, éléments
de backlog liés. Les fonctions réservées à certaines offres sont récapitulées dans « Offres et tarifs ». Les éléments de backlog sont cités par leur identifiant (BL-xx) ; leur état indiqué ici est celui du
moment de la rédaction, l'outil de suivi du backlog fait foi.
