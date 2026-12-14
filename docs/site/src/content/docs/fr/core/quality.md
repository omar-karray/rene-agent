---
title: "Qualité et évaluations"
description: "Comment René est testé et évalué, et les derniers résultats mesurés."
sidebar:
  order: 180
---

Cette page explique comment René est vérifié et ce que les vérifications ont mesuré. Elle s'adresse aux relecteurs et aux développeurs. Il y a deux sortes de preuves, volontairement séparées. Les tests vérifient le code et n'appellent jamais ni modèle ni réseau. Les évaluations font tourner un vrai modèle sur des données fixes et notent ses réponses par du code, contre des étiquettes de référence. Chaque chiffre ci-dessous provient d'un enregistrement d'exécution conservé et daté ; un chiffre sans date n'est pas cité.

## Tests

`make test` lance les tests unitaires et les tests de graphes. Il est hors ligne par construction.

- **Modèles factices.** Les graphes tournent sur des modèles de discussion factices et un embedder factice. Plane et Mailpit répondent à partir de réponses enregistrées sur les instances en marche. Les graphes en pause utilisent un checkpointer en mémoire. Aucun modèle, aucun réseau et aucun service en marche ne sont nécessaires.
- **Logique métier pure, testée d'abord.** Le scoring, le tri, le regroupement et les contrôles de la lecture sont des fonctions pures, sans entrée ni sortie, sans modèle et sans horloge : leurs tests sont donc exacts.
- **Les chemins de sécurité sont des tests, pas des promesses.** Le client cloud ne peut pas exister sans masqueur. Un message signalé ne modifie jamais un score. Une citation doit être textuelle. Les embeddings n'utilisent jamais le fournisseur cloud. L'index de connaissances ne peut pas lire les documents internes.
- **Le contrat de René avec le modèle est figé.** Tout ce que voit le modèle de discussion, le prompt système et, pour chaque outil, sa description, le schéma de ses arguments et ses résultats, est comparé octet par octet à un fichier enregistré. Un changement de ce que lit le modèle fait échouer la suite tant que le fichier n'est pas réécrit volontairement, et ce changement demande alors de relancer le jeu de questions de référence.
- **Rangés comme le code.** `api/tests/` reproduit `api/app/` : les tests d'un module sont au même chemin sous `tests/`, si bien que les tests de `app/prioritization/rules/scoring.py` sont dans `tests/prioritization/rules/test_scoring.py`. Les faux objets que partagent les tests d'un paquet sont dans le dossier `support/` de ce paquet, et aucun fichier de test n'en importe un autre. Les chemins du dépôt viennent d'un seul endroit, `tests/support/paths.py`.
- **Les modules purs de l'application web ont leurs propres tests.** Le choix du modèle dans le chat, les mentions `@`, les puces d'outils, ainsi que les discussions et la mise en page de l'atelier sont testés par le lanceur intégré de Node : `cd web && pnpm test`.
- **Chaque déploiement l'attend.** La CI lance `make lint` et `make test` avant tout déploiement, à chaque push sur `main`. `make test` répartit la suite sur un worker par cœur (pytest-xdist) : environ 15 secondes sur un portable à 8 cœurs, moins d'une minute dans un seul processus (`uv run pytest`).

## Lint

`make lint` lance, en une seule commande :

- ruff (contrôle et format) sur l'API, les scripts et les évaluations ;
- mypy en mode strict sur l'API et les lanceurs d'évaluation ;
- eslint et TypeScript sur l'application web ;
- le lint de la documentation, qui construit ce site et le wiki de Cadenza et échoue sur un secret, une adresse ou un hôte privé, une vraie adresse e-mail, ou un diagramme qui rompt le style de diagramme partagé.

La CI du dépôt (CircleCI) appelle les mêmes cibles `make`, si bien qu'une exécution locale et la CI ne peuvent pas diverger. Ses jobs sont : l'API (`make lint-api`, puis `make test`), l'application web (`make lint-web`, les tests propres du web avec `pnpm test`, et le build de production), la documentation (`make docs-lint` pour ce site et `make cadenza-build` pour le wiki de Cadenza), la configuration de production (`docker compose config` sur la stack locale et sa surcouche de production, et `shellcheck` sur les scripts de déploiement), et le déploiement.

## Évaluations

Les évaluations appellent un vrai modèle : elles se lancent donc à la main sur la stack en marche, jamais dans `make test`. Chacune est un type avec un jeu fixe de cas, une commande et des métriques principales notées par du code. La console développeur les lance, enregistre chaque exécution (fournisseur, modèle, versions des prompts, paramètres, consommation) et compare deux exécutions.

| Type | Commande | Ce qu'il mesure |
|---|---|---|
| Lecture | `make eval PROVIDER=local` | L'étape de lecture sur un ordre fixe et tiré au sort du jeu de données étiqueté : type, sortie valide, sentiment, urgence, drapeau d'injection |
| Cas à plusieurs besoins | `make eval PROVIDER=local CASES=1` | Des messages contenant deux ou trois besoins : chaque besoin trouvé, puis ancré dans le wiki |
| Recherche d'ancrage | `make eval-grounding` | Rappel et MRR de la recherche d'ancrage sur des paires de référence, et le seuil de similarité ; aucun appel de modèle |
| Thèmes | `make eval-analysis` | Les thèmes contre la référence : pureté par famille et par sujet ; aucun appel de modèle |
| Rapprochement avec le backlog | `make eval-match` | La présélection construite par le code (aucun appel de modèle) et le juge modèle, contre les liens étiquetés |
| Impact, MoSCoW, justification | `make eval-prioritization` | Les étapes modèle de la priorisation : Impact juste, plafond MoSCoW tenu, justification fidèle |
| Rédaction de story, critique, estimation | `make eval-stories` | Les étapes modèle de la story : persona, besoins cités, critères ; le critique INVEST sur des variantes cassées ; l'estimation contre des stories de référence |
| Discussion de René | `make eval-assistant` | Un vrai tour sur un jeu de questions, par couche : choix d'outil, chiffres, citations, nouveaux essais, repli, sécurité |
| Référence agent libre | `make eval-baseline` | Un agent libre à qui l'on confie le même travail, pour tester le choix d'un workflow |
| Lecture d'intention | `make eval-intent` | Le routeur sur 78 messages français étiquetés : l'intention juste par type, les arguments d'un « et si », l'action d'un changement, le chemin que prend le code, la part des lectures qui retombent sur l'agent, les secondes par lecture du modèle |
| Lecture d'intention, style de saisie | `make eval-phrasing` | La même lecture sur 74 messages tapés comme la PO tape (sans accents, abréviations, fautes), chacun étiqueté de l'action que René doit prendre |
| Chaîne complète | `make e2e` | D'un état amorcé jamais analysé jusqu'à une story approuvée dans Plane, vérifié contre les étiquettes |

Les évaluations qui appellent un modèle tournent sur les deux fournisseurs quand l'étape le permet ; une modification de prompt relance le type correspondant et l'écart de score est noté. Aucune évaluation ne couvre les fiches de bug : elles sont tenues par des contrôles de code et des tests sur de faux modèles, comme le graphe des stories.

## Derniers résultats mesurés

La dernière exécution enregistrée de chaque évaluation d'étape, telle que l'historique de la console la conserve. Le modèle du serveur de modèles est le modèle auto-hébergé ; le modèle cloud est celui de Mistral.

| Évaluation | Résultat | Modèle | Date |
|---|---|---|---|
| Lecture, 40 éléments | Type bien lu 95,0 % ; valide du premier coup 97,5 % ; urgence concordante 67,5 % ; erreur de sentiment 0,143 ; injection signalée 100 % | Auto-hébergé | 5 déc. 2026 |
| Recherche d'ancrage, 20 paires | Rappel@4 100 % ; rappel@1 76,5 % ; MRR 0,853 ; seuil suggéré 0,52 | Embeddings internes | 7 déc. 2026 |
| Thèmes | Pureté par famille 83 % ; pureté par sujet 63 % ; 10 familles retrouvées ; 25 thèmes ; 21 demandes sans thème | Aucun modèle | 8 déc. 2026 |
| Présélection du backlog | Le bon élément dans les 3 premiers dans tous les cas | Aucun modèle | 7 déc. 2026 |
| Juge du backlog | Précision 87,5 % et rappel 70,0 % par brouillon | Auto-hébergé | 5 déc. 2026 |
| Évaluation de l'impact, 7 cas | Impact, OKR et taille justes dans tous les cas | Mistral | 8 déc. 2026 |
| Plafond MoSCoW, 7 cas | Plafond juste et limite tenue dans tous les cas | Mistral | 8 déc. 2026 |
| Justification, 7 cas | Fidèle, cause nommée, 2 ou 3 phrases et stable d'un tour à l'autre, dans tous les cas | Auto-hébergé | 8 déc. 2026 |
| Rédaction de story, 8 cas | Persona juste 87,5 % ; besoins clés cités 83,3 % ; problème juste 100 % ; 2 à 5 critères 100 % | Mistral | 8 déc. 2026 |
| Critique INVEST, 11 cas | Aucun faux ko sur les stories de référence | Mistral | 8 déc. 2026 |
| Estimation relative, 5 stories | Points exacts 60 % ; à un cran de Fibonacci près 80 % ; mêmes points à chaque tour 100 % | Auto-hébergé | 8 déc. 2026 |

### Ce que ces chiffres ne disent pas

- **Les étiquettes sont les nôtres.** Le jeu de données et ses étiquettes de référence ont été écrits pour ce projet. Un score élevé dit que le modèle suit cette grille, pas qu'il lit bien de vrais clients.
- **Petits échantillons.** La plupart des types comptent entre 5 et 20 cas. Les chiffres se lisent comme des observations, pas comme des statistiques.
- **Un type sans exécution récente n'est pas cité.** Les cas à plusieurs besoins n'ont aucune exécution enregistrée dans l'historique : aucun chiffre n'est donc donné.
- **Les jugements de la priorisation** (impact, MoSCoW, justification) sont aussi tenus par des contrôles de code et des tests sur modèles factices, en plus des scores ci-dessus.

## À lire aussi

- [Confiance](/fr/core/trust/) : les règles que ces tests et évaluations démontrent.
- [Modèles](/fr/core/models/) : les fournisseurs et les prompts sur lesquels tournent les évaluations.
- [Commandes](/fr/core/commands/) : toutes les cibles `make`.
- [Monde de démo](/fr/core/demo-world/) : le jeu de données et les étiquettes contre lesquels les évaluations notent.
