---
title: Sécurité et conformité
book: Support
slug: securite-et-conformite
tags: [support, sécurité, conformité, sso, 2fa, audit, enterprise, api, jetons]
sources: [product.auth, product.admin, product.api, BL-20, BL-19, BL-26, company.plans.enterprise, strategy.KR1.2]
---

# Sécurité et conformité

Référence pour répondre aux questions de sécurité des clients et prospects. Les réponses doivent refléter exactement
l'état du produit : ne jamais présenter comme disponible une fonction prévue.

## État des fonctions de sécurité

| Fonction | Statut |
|---|---|
| Connexion par e-mail et mot de passe | disponible |
| Connexion avec un compte Google | disponible |
| Double authentification (2FA), obligatoire à l'échelle de l'espace de travail | disponible |
| Gestion des membres et des rôles | disponible |
| SSO SAML | non disponible, prévu (promis dans l'offre Enterprise) |
| Provisioning SCIM | non disponible |
| Journal d'audit des actions des administrateurs | non disponible, prévu (BL-19) |
| Jetons d'API personnels, avec les droits de leur créateur | disponible |
| Jetons d'API à droits limités, avec expiration et rotation | non disponible (BL-26, dans le backlog) |
| Webhooks signés | disponible (depuis la version 4.11) |

## Double authentification

La double authentification est disponible. Un administrateur peut la rendre obligatoire pour tous les membres de
l'espace de travail (BL-20, livré).

## Connexion Google

Les membres peuvent se connecter avec leur compte Google, en plus de la connexion par e-mail et mot de passe.

## SSO SAML et SCIM

Le SSO SAML n'est pas disponible. Il est inscrit dans l'offre Enterprise comme engagement prévu, sans date de
livraison communiquée. Le provisioning SCIM (création et suppression automatiques des comptes depuis l'annuaire de
l'entreprise) n'est pas disponible non plus.

Réponse type : « Le SSO SAML est prévu dans notre offre Enterprise mais n'est pas encore disponible. En attendant, vous
pouvez imposer la double authentification à tous les membres et utiliser la connexion Google. »

Toute demande de SSO ou de SCIM d'un client ou d'un prospect est transmise au Product Owner avec le nom du compte :
ces sujets conditionnent des signatures et des renouvellements Enterprise (OKR KR1.2).

## Journal d'audit

Il n'existe pas aujourd'hui de journal des actions des administrateurs. Il figure dans l'offre Enterprise avec la
mention « prévu » (BL-19, dans le backlog).

## Jetons d'API et serveur MCP

Les jetons d'API sont personnels : chacun agit avec tous les droits du membre qui l'a créé, sans date d'expiration,
et un administrateur ne peut pas lister les jetons de l'espace de travail. Des jetons limités (lecture seule, un
projet), expirables et rattachables à l'espace de travail sont dans le backlog (BL-26), sans date. Le serveur MCP
(bêta) agit lui aussi avec les droits de l'utilisateur qui y connecte son assistant.

Réponse type : « Les jetons d'API agissent avec les droits du membre qui les crée. Créez-les depuis un membre dédié à
l'intégration, avec un rôle limité aux projets nécessaires. »

## Hébergement et données

Cadenza est un service SaaS exploité par Cadenza SAS ; les clients n'installent rien sur leurs propres serveurs. Les
questions détaillées sur l'hébergement, la localisation des données ou les sous-traitants sont transmises à l'équipe
produit, qui y répond au cas par cas. Ne pas improviser de réponse.

## Questionnaires de sécurité

Les questionnaires de sécurité des grands comptes sont pris en charge par l'Account Executive grands comptes, avec
l'appui de l'équipe produit.
