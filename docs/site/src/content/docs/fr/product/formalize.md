---
title: Formaliser les stories
description: "Bloc 3 (en construction) : rédaction, validation du PO, envoi dans Plane ; critique INVEST et estimation à venir."
---

:::note[En construction]
Le **brouillon**, la **validation par le PO** et l'**envoi dans Plane** sont construits et vérifiés sur la
pile : brouillon en 12 s, validation, un seul work item créé dans Plane, une seconde validation refusée. La critique INVEST et l'estimation sont encore prévues, comme l'écran
de relecture (pour l'instant, l'API). Le spike sur le modèle local avait mesuré la chaîne complète : brouillon,
critique et estimation en 17 s ([détail](/fr/foundations/spikes/)).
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

## La validation et l'envoi dans Plane (construit)

```
demande ──▶ brouillon ──▶ ⏸ le PO relit ──┬── valide (tel quel ou modifié) ──▶ work item dans Plane ──▶ export .md
                ▲                          ├── rejette : rien ne sort de PO Copilot
                └──────────────────────────┘ régénère : un nouveau brouillon, nouvelle pause
```

- **Pas de story pour un bug** : une demande faite surtout de bugs est refusée avant tout appel au modèle ; un bug
  part au tri par gravité ([tri des bugs](/fr/product/understand/#le-tri-des-bugs-construit)).
- **Pause pour le PO** : le graphe s'arrête (`interrupt()` de LangGraph) et son état est enregistré dans Postgres.
  La pause survit à un redémarrage de l'API. Aucune écriture dans Plane sans la décision du PO.
- **Le PO modifie les mots, pas les preuves** : il peut réécrire le titre, la phrase, les critères ; la liste des
  retours qui fondent la story reste celle fixée par le code. Un persona hors des six est refusé, et la story
  attend toujours.
- **Une story, un work item** : le work item porte un identifiant externe (`po-copilot`, `story-<id>`). L'agent le
  cherche avant de créer, et Plane refuse un second work item avec le même identifiant : une reprise après une
  panne ne crée jamais de doublon. Une story ne se décide qu'une fois.
- **Export** : la story en Markdown, avec ses preuves et sa référence Plane (`CAD-…`), est copiée dans le stockage
  (`exports/stories/`).
- **Traçabilité** : chaque passage (le brouillon, chaque décision) est un run de la console développeur, avec ses
  étapes et ses appels au modèle.

L'API : `POST /stories/draft` (rédige et s'arrête), `GET /stories/{id}`, `POST /stories/{id}/resume` avec
`approve`, `reject` ou `regenerate`.

## Encore prévu

- **Critique INVEST** : un second appel note la story (Indépendante, Négociable, Valuable, Estimable, Small,
  Testable) et propose des corrections concrètes, deux révisions au plus, avant la pause.
- **Estimation relative** : en points de Fibonacci, par comparaison avec les stories déjà estimées du backlog les
  plus proches. Au-delà de 13 points, l'agent propose un découpage.
- **L'écran de relecture**, avec « Valider et envoyer dans Plane », « Régénérer » et « Rejeter ».
