---
title: API, webhooks et serveur MCP
book: Produit
slug: module-api-webhooks-et-serveur-mcp
tags: [module, api, webhooks, jetons, mcp, assistants ia, intégrations]
sources: [product.api, BL-26, release 4.11, release 4.12]
---

# API, webhooks et serveur MCP

**Statut : disponible**

## API, webhooks et serveur MCP : rôle du module

Ce module ouvre Cadenza aux outils des clients : leurs scripts, leurs logiciels métier et, depuis la version 4.12,
leurs assistants IA. Il se distingue du module Intégrations, qui relie Cadenza à des outils tiers du marché (Slack,
Google Drive, GitHub, imports) : ici, c'est le client qui écrit ou branche son propre outil.

## API, webhooks et serveur MCP : fonctionnalités disponibles

- **API REST publique** : lecture et écriture des projets, tâches, commentaires et membres. La version 2 de l'API
  est disponible depuis la version 4.11 ; c'est elle que la documentation décrit.
- **Jetons d'API personnels** : chaque membre crée ses jetons depuis son profil. Un jeton agit au nom de son créateur.
- **Webhooks** : Cadenza envoie un événement à l'adresse choisie par le client quand une tâche est créée, change de
  statut ou reçoit un commentaire. Depuis la version 4.11, chaque envoi est signé et, si l'adresse de réception ne
  répond pas, l'envoi est retenté automatiquement.
- **Serveur MCP (bêta, version 4.12)** : les assistants IA des clients se connectent à Cadenza par le protocole MCP
  pour lire les projets et les tâches, et pour créer ou mettre à jour des tâches à la demande de l'utilisateur.

## API, webhooks et serveur MCP : limites connues

- Jetons d'API rattachés au membre qui les crée, avec tous ses droits, sans date d'expiration ni rotation (BL-26).
- Pas de vue administrateur des jetons de l'espace de travail.
- Serveur MCP en bêta, sans engagement de disponibilité.

Un jeton ne peut donc pas être limité à la lecture ou à un projet, et le remplacer oblige à mettre à jour l'outil qui
l'utilise.

## API, webhooks et serveur MCP : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-26 | API : jetons d'accès à droits limités, avec expiration et rotation | story | Backlog | moyenne | non estimé |

## API, webhooks et serveur MCP : serveur MCP et sécurité

Le serveur MCP agit avec les droits de l'utilisateur qui connecte son assistant : l'assistant ne voit et ne modifie
que ce que cet utilisateur peut voir et modifier dans Cadenza.
