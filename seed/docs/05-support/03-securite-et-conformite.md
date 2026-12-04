---
title: Sécurité et conformité
book: Support
slug: securite-et-conformite
tags: [support, sécurité, conformité, sso, 2fa, audit, enterprise, api, jetons, spart ai, portail client]
sources: [product.auth, product.admin, product.api, product.spart_ai, product.client_portal, product.automations, BL-20, BL-19, BL-26, BL-32, company.plans.enterprise, strategy.KR1.2]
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
| Assistant Spart AI activable ou désactivable par un administrateur, pour tout l'espace | disponible (bêta) |
| Assistant Spart AI activable projet par projet | non disponible (BL-32, dans le backlog) |
| Portail client par lien secret, révocable, avec date d'expiration | disponible (depuis la version 4.13) |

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

## Assistant Spart AI et données

Spart AI est désactivé par défaut ; un administrateur l'active pour tout l'espace de travail. Il agit avec les droits
de la personne qui l'interroge, ne lit pas le contenu des pièces jointes, et ne conserve pas les échanges d'une
session à l'autre. Les contenus transmis à Spart AI ne servent pas à entraîner de modèle d'IA. Il n'est pas encore
possible de l'activer ou de le couper projet par projet (BL-32).

Réponse type : « Spart AI est désactivé tant qu'un administrateur ne l'active pas, et il ne voit que ce que voit
l'utilisateur. Vos contenus ne servent pas à entraîner de modèle. » Les questions sur le lieu de traitement et les
sous-traitants de Spart AI suivent la règle de la rubrique « Hébergement et données ».

## Portail client et automatisations

Le portail client est accessible sans compte, à toute personne qui détient le lien : il n'affiche que les tâches
cochées « Visible dans le portail », jamais les commentaires, pièces jointes, responsables ou étiquettes. Le lien se
révoque à tout moment et peut expirer à une date choisie. Les automatisations peuvent envoyer un e-mail à une adresse
externe : elles sont réservées aux administrateurs et aux responsables de projet, et chaque exécution figure dans
l'historique de l'automatisation.

## Hébergement et données

Cadenza est un service SaaS exploité par Cadenza SAS ; les clients n'installent rien sur leurs propres serveurs. Les
questions détaillées sur l'hébergement, la localisation des données ou les sous-traitants sont transmises à l'équipe
produit, qui y répond au cas par cas. Ne pas improviser de réponse.

## Questionnaires de sécurité

Les questionnaires de sécurité des grands comptes sont pris en charge par l'Account Executive grands comptes, avec
l'appui de l'équipe produit.
