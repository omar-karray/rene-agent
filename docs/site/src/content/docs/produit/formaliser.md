---
title: Formaliser les stories
description: "Bloc 3 (à venir) : rédaction, critique INVEST, estimation relative, validation du PO, envoi dans Plane."
---

:::note[À venir]
Ce bloc n'est pas encore construit. Cette page décrit ce qui est prévu. Le spike sur le modèle local a déjà mesuré
cette chaîne : brouillon, critique et estimation en 17 s ([détail](/fondations/spikes/)).
:::

## Le graphe prévu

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
