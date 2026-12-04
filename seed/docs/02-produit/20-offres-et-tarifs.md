---
title: Offres et tarifs
book: Produit
slug: offres-et-tarifs
tags: [offres, tarifs, facturation, enterprise, api, quotas, option api étendue]
sources: [company.plans, company.segments, product.admin, product.auth, product.api, product.spart_ai, product.automations, product.client_portal, BL-19]
---

# Offres et tarifs

Référence interne des offres commerciales de Cadenza. Le prix est exprimé par siège et par mois ; un siège correspond
à un utilisateur facturé dans un espace de travail.

## Grille des offres

| Offre | Prix par siège et par mois | Particularités |
|---|---|---|
| Gratuit | 0 € | Jusqu'à 10 sièges |
| Team | 9 € | |
| Business | 19 € | |
| Enterprise | Sur devis | Prix négocié par contrat ; engagements listés ci-dessous |

## Fonctions selon l'offre

| Fonction | Gratuit | Team | Business | Enterprise |
|---|---|---|---|---|
| Quota de l'API publique (requêtes par jour) | 1 000 | 10 000 | 50 000 | 200 000 |
| Option API étendue | non | oui | oui | oui |
| Portail client | non | oui | oui | oui |
| Automatisations actives | non | non | jusqu'à 20 | sans limite |
| Assistant Spart AI (bêta) | non | non | oui | oui |

Les intégrations (Slack, Discord, Google Drive), les exports et le serveur MCP en bêta sont disponibles dans toutes
les offres.

## Offre Gratuit

L'offre Gratuit permet à une petite équipe de démarrer sans payer. Elle est limitée à 10 sièges ; au-delà, l'espace
de travail doit passer à une offre payante.

## Offres Team et Business

Les offres Team (9 € par siège et par mois) et Business (19 € par siège et par mois) sont facturées au nombre de
sièges. Les factures sont disponibles au format PDF dans l'administration de l'espace de travail.

## Option API étendue

L'option API étendue s'adresse aux espaces de travail dont les intégrations dépassent le quota journalier de leur
offre. Elle se souscrit depuis l'administration de l'espace de travail, rubrique API, dans les offres Team, Business
et Enterprise.

- **Abonnement** : 49 € par mois et par espace de travail, quel que soit le nombre de sièges, ajouté à la facture
  mensuelle de l'abonnement (ligne « Option API étendue »).
- **Dépassement** : avec l'option, les requêtes au-delà du quota journalier ne sont plus refusées. Chaque tranche
  entamée de 10 000 requêtes au-delà du quota, un jour donné, est facturée 3 €.
- **Facturation du dépassement** : les dépassements d'un mois sont additionnés et facturés sur la facture du mois
  suivant, ligne « Dépassement API », avec le détail par jour.
- **Ce qui est compté** : les mêmes requêtes que pour le quota ; les requêtes refusées, les requêtes en erreur, les
  appels du serveur MCP pendant sa bêta et l'utilisation de Spart AI ne sont jamais comptés ni facturés.
- L'option ne relève pas le quota journalier de l'offre : elle facture le dépassement au lieu de le bloquer.

## Offre Enterprise

L'offre Enterprise est vendue sur devis : son prix fait l'objet d'un contrat négocié par compte. Elle comprend :

| Engagement | Statut |
|---|---|
| SLA de disponibilité de 99,9 % | disponible |
| Support dédié | disponible |
| Journal d'audit | prévu (BL-19, non livré) |
| SSO SAML | prévu (promis, non livré) |

Le SSO SAML et le journal d'audit ne doivent jamais être présentés comme disponibles. Ils sont annoncés comme prévus,
sans date d'engagement. Une promesse commerciale non livrée est suivie comme un risque de départ (voir « Principes de
priorisation »).

## Offres et segments de clientèle

Les offres et les segments sont deux notions distinctes. Le segment (TPE / PME, ETI, Grands comptes) est calculé à
partir du nombre de sièges de l'espace de travail ; l'offre est le contrat choisi par le client. Les comptes sous
offre Enterprise relèvent du segment Grands comptes.

## Clients payants

Cadenza compte 1 240 espaces de travail payants, toutes offres payantes confondues.
