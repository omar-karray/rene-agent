---
title: API, webhooks et serveur MCP
book: Produit
slug: module-api-webhooks-et-serveur-mcp
tags: [module, api, webhooks, jetons, quotas, mcp, assistants ia, intégrations]
sources: [product.api, BL-26, BL-33, BL-34, release 4.11, release 4.12, company.plans]
---

# API, webhooks et serveur MCP

**Statut : disponible**

## API, webhooks et serveur MCP : rôle du module

Ce module ouvre Cadenza aux outils des clients : leurs scripts, leurs logiciels métier et, depuis la version 4.12,
leurs assistants IA. Il se distingue du module Intégrations, qui relie Cadenza à des outils tiers du marché (Slack,
Discord, Google Drive, GitHub, imports) : ici, c'est le client qui écrit ou branche son propre outil. Il se distingue
aussi de Spart AI, l'assistant IA intégré à Cadenza (page « Assistant Spart AI »).

## API, webhooks et serveur MCP : fonctionnalités disponibles

- **API REST publique** : lecture et écriture des projets, tâches, commentaires et membres. La version 2 de l'API
  est disponible depuis la version 4.11 ; c'est elle que la documentation décrit.
- **Listes paginées** : les listes (tâches d'un projet, commentaires, membres) sont renvoyées par pages de 100
  éléments, avec un curseur pour demander la page suivante. Une liste de tâches peut être restreinte à un projet.
- **Jetons d'API personnels** : chaque membre crée ses jetons depuis son profil. Un jeton agit au nom de son créateur.
- **Webhooks** : Cadenza envoie un événement à l'adresse choisie par le client quand une tâche est créée, change de
  statut ou reçoit un commentaire. Depuis la version 4.11, chaque envoi est signé et, si l'adresse de réception ne
  répond pas, l'envoi est retenté automatiquement.
- **Serveur MCP (bêta, version 4.12)** : les assistants IA des clients se connectent à Cadenza par le protocole MCP
  pour lire les projets et les tâches, et pour créer ou mettre à jour des tâches à la demande de l'utilisateur.

## API, webhooks et serveur MCP : quotas de l'API

Chaque espace de travail dispose d'un quota journalier de requêtes à l'API publique, partagé par tous les jetons de
l'espace. Le compteur repart de zéro chaque jour à minuit, heure de Paris.

| Offre | Quota de requêtes par jour et par espace de travail |
|---|---|
| Gratuit | 1 000 |
| Team | 10 000 |
| Business | 50 000 |
| Enterprise | 200 000 |

- Au-delà du quota, les requêtes sont refusées jusqu'au lendemain, sauf si l'espace a souscrit l'**option API
  étendue** (page « Offres et tarifs »), qui facture le dépassement au lieu de le bloquer.
- Ne sont pas comptées : les requêtes refusées, les requêtes en erreur, les appels du serveur MCP pendant sa bêta et
  l'utilisation de Spart AI.
- La consommation du jour et celle des 30 derniers jours sont visibles dans l'administration de l'espace de travail,
  rubrique API.

## API, webhooks et serveur MCP : outils du serveur MCP

Le serveur MCP met à la disposition de l'assistant cinq outils : lister les projets, lister les tâches d'un projet,
lire une tâche, créer une tâche, mettre à jour une tâche. Une mise à jour ne modifie que les champs que l'assistant
fournit (titre, description, statut, responsables, échéance, étiquettes) ; les autres restent inchangés.

L'assistant se connecte avec le compte Cadenza de l'utilisateur, double authentification comprise quand elle est
obligatoire dans l'espace de travail.

## API, webhooks et serveur MCP : limites connues

- Jetons d'API rattachés au membre qui les crée, avec tous ses droits, sans date d'expiration ni rotation (BL-26).
- Pas de vue administrateur des jetons de l'espace de travail.
- Serveur MCP en bêta, sans engagement de disponibilité.
- Listes de l'API sans filtre (statut, responsable, date de mise à jour), sans tri ni choix des champs renvoyés
  (BL-34).
- Quota journalier commun à tous les jetons et à toutes les intégrations de l'espace de travail.
- Serveur MCP limité aux projets et aux tâches : pas d'outil pour lire les sprints, le backlog ou l'avancement d'un
  projet (BL-33), ni pour commenter une tâche ou lancer une recherche.

Un jeton ne peut donc pas être limité à la lecture ou à un projet, et le remplacer oblige à mettre à jour l'outil qui
l'utilise. Pour retrouver les tâches modifiées récemment, un outil doit relire toute la liste des tâches du projet.

## API, webhooks et serveur MCP : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-26 | API : jetons d'accès à droits limités, avec expiration et rotation | story | Backlog | moyenne | non estimé |
| BL-33 | Serveur MCP : lire les sprints, le backlog et l'avancement des projets | story | Backlog | moyenne | non estimé |
| BL-34 | API : filtres, tri et choix des champs sur les listes | story | Backlog | moyenne | non estimé |

## API, webhooks et serveur MCP : serveur MCP et sécurité

Le serveur MCP agit avec les droits de l'utilisateur qui connecte son assistant : l'assistant ne voit et ne modifie
que ce que cet utilisateur peut voir et modifier dans Cadenza.
