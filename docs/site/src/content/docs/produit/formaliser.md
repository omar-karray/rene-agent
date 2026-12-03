---
title: Formaliser les stories
description: "Bloc 3 (en construction) : rédaction, critique INVEST, estimation relative, validation du PO, envoi dans Plane."
---

:::note[En construction]
Le **brouillon** est construit et mesuré (section suivante). La critique INVEST, l'estimation, la validation du PO
et l'envoi dans Plane sont encore prévus. Le spike sur le modèle local avait mesuré la chaîne complète : brouillon,
critique et estimation en 17 s ([détail](/fondations/spikes/)).
:::

## Le brouillon (construit)

À partir d'un besoin et des retours qui le justifient, le modèle rédige **une** user story au format du backlog
de Cadenza : titre, « En tant que… je veux… afin que… », 2 à 6 critères d'acceptation Gherkin (Étant donné /
Quand / Alors), hors périmètre, dépendances, questions ouvertes.

- **Ce que le modèle lit** : le besoin et au plus 8 de ses retours, les plus représentatifs, avec leur canal et le
  segment du client. Jamais le nom de l'auteur, jamais un retour signalé comme instruction adressée à une IA.
- **Ce que le code lui fournit** : les modules du produit, les six personas et une story déjà livrée comme exemple
  de format, tirés du canon de Cadenza.
- **Ce que le code vérifie** : le persona est l'un des six, chaque retour cité a bien été montré, deux critères ne
  disent pas la même chose. Une réponse refusée est renvoyée une fois au modèle avec la raison.
- **Ce que le code fixe** : le persona et la liste des retours qui fondent la story (les preuves), à partir des
  numéros que le modèle a cités. Le modèle ne compte rien : les chiffres s'affichent à côté de la story.

**Mesure** (modèle local, une story par thème, en attendant les demandes de fonctionnalité) : 11 stories valides
du premier coup sur 11, de 8 à 11 s chacune ; le persona choisi est celui attendu par le jeu de données pour les 11
thèmes. À noter : pour la résidence des données, les clients demandent un engagement contractuel, et la story le
reprend fidèlement. En faire une story, une tâche juridique ou une option d'hébergement reste une décision du PO.

## Le graphe complet (prévu)

```
brouillon ──▶ critique INVEST ──▶ (révision, 2 fois au plus) ──▶ estimation
                                                                     │
                                       ┌─────────────────────────────┘
                                       ▼
                              ⏸ le PO relit, modifie, valide ou rejette
                                       │ validé
                                       ▼
                              création du work item dans Plane
```

- **Brouillon** : titre, « En tant que… je veux… afin de… », critères d'acceptation au format Gherkin
  (Étant donné / Quand / Alors), hors périmètre, dépendances, questions ouvertes. Le persona vient des preuves.
- **Critique INVEST** : un second appel note la story (Indépendante, Négociable, Valuable, Estimable, Small, Testable)
  et propose des corrections concrètes.
- **Estimation relative** : en points de Fibonacci, par comparaison avec les stories déjà estimées du backlog les plus
  proches. Au-delà de 13 points, l'agent propose un découpage.
- **Pause pour le PO** : le graphe s'arrête (`interrupt()` de LangGraph, état persisté en base) jusqu'à la décision
  du PO. Aucune écriture dans Plane sans elle.
- **Envoi idempotent** : l'identifiant externe est enregistré avant l'appel à Plane, pour qu'une reprise ne crée
  jamais de doublon. La story garde le lien vers ses preuves.
