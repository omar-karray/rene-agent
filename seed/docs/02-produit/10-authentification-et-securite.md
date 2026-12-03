---
title: Authentification et sécurité
book: Produit
slug: module-authentification-et-securite
tags: [module, sécurité, authentification, sso, 2fa, enterprise]
sources: [product.auth, BL-20, BL-19, company.plans.enterprise, strategy.KR1.2]
---

# Authentification et sécurité

**Statut : partiel**

## Authentification et sécurité : rôle du module

Le module contrôle qui peut se connecter à un espace de travail et comment. C'est un point d'attention majeur pour
les grands comptes, dont les exigences de sécurité conditionnent la signature et le renouvellement.

## Authentification et sécurité : fonctionnalités disponibles

- Connexion par e-mail et mot de passe.
- Connexion avec un compte Google.
- Double authentification, que l'administrateur peut rendre obligatoire pour tout l'espace de travail (BL-20).

## Authentification et sécurité : limites connues

- Pas de SSO SAML (promis dans l'offre Enterprise).
- Pas de provisioning SCIM.

## Authentification et sécurité : pourquoi le statut est « partiel »

Les deux fonctions qui manquent sont celles qu'attendent les équipes informatiques des grandes organisations :
connexion via le fournisseur d'identité de l'entreprise (SSO SAML) et création ou suppression automatique des comptes
(SCIM). Le SSO SAML figure dans l'offre Enterprise sans être livré : c'est une promesse commerciale non tenue, donc un
risque de départ selon les principes de priorisation.

## Authentification et sécurité : éléments de backlog liés

| Id | Titre | Type | État | Priorité | Points |
|---|---|---|---|---|---|
| BL-20 | Double authentification obligatoire par espace de travail | story | Terminé | haute | 5 |

Le journal d'audit des actions des administrateurs (BL-19), autre attente des grands comptes, est rattaché au module
Administration et facturation.

## Authentification et sécurité : lien avec les objectifs

Ce module concerne l'objectif O1 (Conquérir les grands comptes), en particulier le KR1.2 : débloquer les
renouvellements Enterprise conditionnés à des exigences de sécurité.
