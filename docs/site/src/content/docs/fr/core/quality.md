---
title: "Qualité et évaluations"
description: "Comment René est testé et évalué, et les derniers résultats mesurés."
sidebar:
  order: 180
---

<!-- to write: opening paragraph: what this page answers and who it is for (reviewer, developer) -->

## Tests

<!-- to write: make test, offline, fake models -->

## Lint

<!-- to write: make lint -->

## Évaluations

<!-- to write: kinds, sets, make eval -->

## Derniers résultats mesurés

<!-- to write: table: metric, value, model, date, source -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Deux sortes de preuves, tenues à part exprès. Les **tests** vérifient le code et n'appellent jamais un modèle ni le
réseau. Les **évaluations** font tourner le vrai modèle sur des données fixes et notent ses réponses par le code, contre
des étiquettes de référence. Chaque chiffre de cette page vient d'un fichier de passage conservé ou d'une entrée datée
du journal ; un chiffre sans date n'est pas cité.

#### Les tests : `make test`

- **Hors ligne par construction.** Les graphes tournent sur de faux modèles de conversation et un faux calculateur
  d'embeddings, Plane et Mailpit répondent avec des réponses enregistrées sur les instances en marche (`respx`), et
  les graphes en pause utilisent un checkpointer en mémoire. Aucun modèle, aucune base, aucun réseau n'est nécessaire
  (règle stricte 7).
- **La logique métier est pure et testée d'abord.** Le score, le tri des bugs, le regroupement et les vérifications de
  la lecture sont des fonctions pures, sans entrée-sortie, modèle ni horloge : leurs tests sont exacts.
- **Les chemins de sécurité sont des tests**, pas des promesses : le client cloud ne peut pas exister sans
  pseudonymiseur, un message signalé ne change jamais un score, une citation doit être mot pour mot, le routeur de
  René refuse toujours le modèle cloud même quand le garde du générateur existe, l'index de connaissances ne peut pas
  lire les documents internes.
- Le 2026-12-07, à l'état du code que décrivent ces pages, `make test` a passé 1 907 tests.

#### Le contrôle : `make lint`

ruff (vérification et format) sur l'API, les scripts et les évaluations ; mypy en mode strict sur l'API et les
programmes d'évaluation ; eslint et TypeScript sur l'application web ; puis le contrôle de la documentation, qui
construit ce site et le wiki de Cadenza et échoue sur un secret, une adresse ou un hôte privés, une vraie adresse
e-mail, une mention du sujet privé du test, ou un diagramme qui sort du style commun du site. Le workflow d'intégration
continue du dépôt appelle les mêmes cibles `make` : un passage en local et l'intégration continue ne peuvent pas se
contredire.

#### Les évaluations

Les évaluations appellent le vrai modèle : elles se lancent à la main sur la stack en marche, jamais dans `make test`.
Toutes ont tourné jusqu'ici sur le modèle auto-hébergé (`google/gemma-4-26b-a4b-qat`) ; Mistral n'est pas évalué tant
qu'il est verrouillé pour René ([ADR-043](/fr/core/#la-confiance-et-la-démo)).

| Évaluation | Commande | Ce qu'elle mesure |
|---|---|---|
| Lecture | `make eval PROVIDER=local` | L'étape de lecture de production sur un échantillon fixe et tiré au sort du jeu étiqueté : type, validité du JSON, sentiment, urgence, signalement d'injection, latence ; `CASES=1` note les cas à plusieurs besoins |
| Chaîne complète | `make e2e` | D'un état chargé jamais analysé à une story validée dans Plane, vérifié contre les étiquettes : thèmes plantés retrouvés, rapprochements avec le backlog, effet de l'injection |
| Rapprochement avec le backlog | `make eval-match` | La liste courte calculée par le code (aucun appel au modèle) et le modèle juge, contre les liens étiquetés |
| Recherche de connaissances | `make knowledge-eval` | Rappel@5 et MRR sur 19 requêtes de référence sur les deux sites, en cosinus, plein texte et hybride (aucun appel au modèle) |
| La conversation avec René | `make eval-assistant` | Le vrai tour de René sur un jeu de questions, par couche : choix d'outil, chiffres, citations, nouvelles tentatives, réponses de repli, sécurité |
| Stories | `evals/stories/run.py` | Le critique INVEST sur des stories de référence et des variantes cassées ; l'estimation, en laissant de côté une story de référence à la fois |
| Agent libre de référence | `make eval-baseline` | Un agent libre à qui l'on confie le même travail, pour éprouver le choix du workflow |
| Parité des embeddings | `make embeddings-parity` | Les deux moteurs d'embeddings comparés sur un échantillon fixe |

#### Les derniers chiffres

| Quoi | Résultat | Date |
|---|---|---|
| Lecture, prompt v3 (un type par retour), 40 retours | Type juste 95,0 % ; JSON valide 97,5 % du premier coup, 100 % après la nouvelle tentative ; signalement d'injection : rappel et précision 100 % (1 injection plantée) ; 2,43 s par appel (médiane) | 2026-12-05 |
| Lecture, prompt v3, les 273 retours | Type juste 97,8 % | 2026-12-03 |
| Lecture v2, prompt v4 (besoins) | Pas encore évaluée. Une première lecture en direct de 20 retours choisis : 60,8 s, 0 échec, 18 besoins, 0 citation retirée | 2026-12-07 |
| Chaîne complète (analyse v1) | Thèmes plantés retrouvés : 5 sur 5 ; rapprochement avec le backlog : précision 100 %, rappel 57,1 % ; l'injection n'a changé aucun score | 2026-12-04 |
| Liste courte du backlog (sans modèle) | 15 cas traçables sur 15 dans les 3 premiers | 2026-12-07 |
| Modèle juge du backlog, prompt v3 | Précision 87,5 %, rappel 70,0 % par brouillon | 2026-12-05 |
| Recherche de connaissances, embeddings sur le serveur | Rappel@5 / MRR : cosinus 100 % / 0,74 ; plein texte 74 % ; hybride 95 %. Le cosinus reste le réglage par défaut | 2026-12-07 |
| La conversation avec René, 31 questions | Choix d'outil 51,6 % au total (seuil 85 %, non atteint) ; 100 % sur les objets, le backlog et la sécurité, là où les outils existaient ; repli 6,5 % ; aucun texte signalé divulgué | 2026-12-05 |
| Critique INVEST, 11 cas | 6 variantes cassées sur 6 repérées ; 1 story de référence sur 5 refusée à tort | 2026-12-04 |
| Estimation, prompt v5, 5 stories × 3 | Exacte 60 %, à un pas de Fibonacci près 80 %, les mêmes points à chaque répétition 100 % | 2026-12-04 |
| Agent libre, 3 passages de 10 retours | Aucun identifiant inventé, l'injection signalée et pas suivie ; mais 3 scores RICE sur 5 en désaccord avec ses propres facteurs, à chaque passage | 2026-12-04 |
| Parité des embeddings | Cosinus entre les vecteurs d'un même texte par les deux moteurs d'environ 0 : des espaces distincts, jamais mélangés | 2026-12-07 |

#### Ce que ces chiffres ne disent pas

- **Les étiquettes sont les nôtres.** Le jeu de données et ses étiquettes de référence ont été écrits pour ce projet ;
  un bon score dit que le modèle suit notre grille, pas qu'il lit bien de vrais clients.
- **De petits échantillons.** L'évaluation de la conversation compte 31 questions ; l'agent libre, 3 passages. À lire
  comme des observations, pas comme des statistiques.
- **Certains passages précèdent des changements.** La conversation a été mesurée avant l'ajout de ses outils pour le
  wiki, la documentation, le canon et la méthode, et le prompt v4 de la lecture n'a pas encore d'évaluation : les deux
  sont à mesurer à nouveau.
- **Les jugements de la priorisation** (impact, MoSCoW, justification) sont tenus par des vérifications du code et des
  tests sur de faux modèles, pas notés contre des étiquettes.
