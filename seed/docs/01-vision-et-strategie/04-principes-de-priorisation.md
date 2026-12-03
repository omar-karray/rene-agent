---
title: Principes de priorisation
book: Vision et stratégie
slug: principes-de-priorisation
tags: [priorisation, rice, moscow, bugs, règles]
sources: [strategy.principles, strategy.lenses, strategy.delivery, company.plans.enterprise]
---

# Principes de priorisation

Règles partagées par l'équipe produit pour décider de ce qui entre dans un sprint. Elles s'appliquent quelle que soit
la lentille stratégique choisie.

## Les trois principes

1. **Un bug qui casse un usage existant passe avant une nouvelle fonctionnalité.** Un client qui perd une
   fonctionnalité qu'il utilisait est plus exposé au départ qu'un client à qui il manque une nouveauté.
2. **Une demande portée par un seul client ne se priorise pas sans preuve d'un besoin plus large.** Quelle que soit
   la taille du compte ou l'insistance de l'équipe commerciale, il faut des retours d'autres clients pour la faire
   monter.
3. **Toute promesse commerciale non livrée est un risque de churn.** Une fonctionnalité inscrite dans une offre mais
   pas encore disponible (par exemple le SSO SAML de l'offre Enterprise) est suivie comme un risque, pas comme un
   simple souhait.

## Traitement des bugs

Les bugs ne sont pas classés avec un score de type RICE. Ils sont triés par gravité et par nombre de comptes
concernés, puis traités avant les nouvelles fonctionnalités lorsqu'ils cassent un usage existant. Un incident de
notification mobile est en outre suivi au regard du KR3.1 (aucun incident ouvert plus de 7 jours).

## Score RICE pour les fonctionnalités

Les demandes de fonctionnalités sont comparées avec le score RICE :

- **Reach (portée)** : nombre de comptes clients concernés, pondéré par segment selon la lentille choisie.
- **Impact** : contribution aux OKR du semestre, sur l'échelle 0,25 / 0,5 / 1 / 2 / 3, toujours justifiée.
- **Confidence (confiance)** : solidité des preuves (nombre et diversité des retours, cohérence des demandes).
- **Effort** : estimation en points validée par le tech lead.

Le score est calculé, pas négocié. Le débat porte sur les entrées (portée, impact, confiance, effort), chacune
appuyée sur des retours clients identifiés.

## Catégories MoSCoW pour le sprint

Pour composer un sprint, les éléments retenus sont classés en Must, Should, Could et Won't. Les Must ne doivent pas
dépasser 60 % de la capacité du sprint (40 points), afin de garder de la marge pour les imprévus et les correctifs.

## Preuves attendues

- Chaque thème, score ou user story garde la trace des retours clients qui le justifient.
- Une demande qui ne s'appuie que sur une pression commerciale est signalée comme telle et reçoit une confiance plus
  faible.
- Une question d'utilisation dont la réponse existe déjà dans le produit n'est pas une demande de fonctionnalité :
  elle relève du support (voir la FAQ du livre Support).
