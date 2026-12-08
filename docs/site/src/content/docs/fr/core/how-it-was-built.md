---
title: Comment il a été construit
description: Du problème à l'agent par étapes mesurées ; comment des agents IA ont construit René sous la direction d'un propriétaire humain, et comment leur travail a été contrôlé.
sidebar:
  order: 80
---

René a été construit par des agents de programmation IA dirigés par un humain, le propriétaire du projet. Cette page dit
comment le travail s'est déroulé, comment il a été contrôlé, et où il a changé de cap. Ses faits viennent du journal du
projet, où chaque tâche se termine par ce qui a été fait, la commande qui l'a prouvé, ce que le propriétaire doit
vérifier, et les impasses.

## Du problème à l'agent

Le point de départ, ce sont quatre hypothèses sur la peine d'un PO, posées dans [Commencer](/fr/start/) : la peine est
le volume et la dispersion ; un PO ne fait pas confiance à un score qu'il ne peut pas décomposer ; le PO reste le
décideur ; les retours clients sont des données sensibles. Elles ont façonné la conception : des workflows qui gardent
les preuves, des nombres calculés par le code, une validation avant le backlog, un modèle auto-hébergé par défaut.
**Elles ne sont pas encore vérifiées auprès d'un vrai PO.**

| Phase | Quand | Ce qui en est sorti |
|---|---|---|
| Conception | 26 nov. | La stack, l'architecture, les premières décisions |
| Plan et revue | 3 déc. | Un plan par phases, relu par un agent indépendant sur un autre modèle, qui a jugé l'estimation trop basse d'environ 40 % ; réestimé avec une marge et des lignes de coupe |
| Essais des risques | 3 déc. | Plane, le stockage, le modèle local et la chaîne de documentation mesurés d'abord. Le modèle local a donné 31 réponses structurées valides sur 31 et une story complète en 17,3 s : les stories en direct sur le modèle local étaient possibles |
| Le jeu de données en code | 3–4 déc. | Une entreprise fictive écrite comme un canon ; des retours générés à partir de lui, avec des étiquettes tirées par le code : 273 retours, puis 316, puis 486 |
| Squelette de bout en bout | 3 déc. | La chaîne minimale complète : collecte, lecture, thèmes, un classement, une story envoyée dans Plane seulement après validation |
| Profondeur et confiance | 4 déc. | L'état de démo figé et restauré, les messages relayés attribués, les nouveaux retours qui rejoignent les thèmes, l'injection rendue visible, le tri des bugs |
| Passe sur l'interface, outils de l'assistant | 5–7 déc. | Une question par écran ; la conversation de René dotée d'outils pour lire chaque objet, compter, chercher dans le backlog, le wiki et cette documentation |
| Fondations reprises | 7 déc. | Les embeddings sur le serveur de modèles, la vie des passages par un verrou, l'analyse v2 commencée (le besoin comme unité) |

## Qui fait quoi

| Qui | Rôle |
|---|---|
| Le propriétaire (humain) | La direction et les décisions ; un feu vert explicite avant chaque tâche ; des vérifications à la main |
| L'agent principal (Claude Opus) | Planifie, briefe les agents constructeurs, relit et fusionne leur travail, mène les vérifications en direct, tient le journal |
| Les agents constructeurs | Une tâche chacun, en parallèle, chacun dans son propre worktree git, parti de l'état courant de la branche principale |
| Un relecteur indépendant sur un autre modèle (Claude Fable) | Lit un plan avant tout code. Sur le plan de l'analyse v2, il a trouvé où le plan aurait donné de faux chiffres ; ses changements ont été adoptés avant la construction |
| Les agents de documentation | Écrivent les pages d'une tâche en anglais et en français ; l'agent principal les relit |

## La boucle d'une tâche

1. **Le plan :** ce que la tâche change, ce qu'elle ne fera pas, comment elle sera prouvée.
2. **La revue** des plans les plus gros par le relecteur indépendant.
3. **Le feu vert du propriétaire.**
4. **Les tests d'abord** pour la logique métier, puis le code ; `make test` et `make lint` au vert.
5. **La preuve en direct** sur la stack en marche, par une commande.
6. **La relecture de l'agent principal** et la fusion.
7. **Une entrée au journal**, avec la commande qui a prouvé chaque affirmation : rien n'est dit fonctionner sans elle.

## Où le cap a changé

Chaque changement ci-dessous vient d'une mesure ou d'un fait vérifié.

| Ce qui a été essayé | Ce qui a montré que c'était faux | Ce qui a changé |
|---|---|---|
| Le modèle local avec la « réflexion » activée pour les réponses structurées | Le premier passage de story s'est bloqué trois fois : le modèle tournait en boucle dans le JSON | La réflexion coupée pour les appels structurés : un JSON propre en 8 s |
| Cinq retours par appel au modèle, pour gagner du temps | 0 % de réponses valides du premier coup au départ ; une fois corrigé, le lot ne faisait gagner que 8 %, et une seule citation fautive annulait cinq réponses | Un retour par appel |
| Le rapprochement avec le backlog par un seuil de similarité | Une mauvaise paire obtenait 0,829, au-dessus d'une bonne paire à 0,691 : aucun seuil ne marche | Une liste courte calculée par le code et un modèle juge ([ADR-037](/fr/core/decisions/#les-données)) |
| La capacité MoSCoW remplie dans l'ordre RICE | Au premier classement en direct, le SSO, proposé en Must, a fini en Won't | Les Must engagés d'abord ([ADR-035](/fr/core/decisions/#lagent)) |
| Un besoin par retour (analyse v1) | Un message qui demandait deux choses n'alimentait qu'une demande : la seconde était perdue | Le besoin comme unité, 0 à 6 par retour (analyse v2, en construction) |
| Un passage « vivant » tant qu'il a moins d'une heure | Un redémarrage de conteneur a laissé un passage mort qui a bloqué un recalcul des vecteurs pendant une heure | Vivant tant que son processus tient un verrou Postgres ([ADR-056](/fr/core/decisions/#la-confiance-et-la-démo)) |
| Les embeddings dans le processus de l'API | La première construction de l'index de connaissances a pris 17 min 31 s sur le CPU d'un portable | Sur le serveur de modèles : tout recalculé en 41,6 s ([ADR-055](/fr/core/decisions/#les-modèles-de-langage)) |
| Des agents en parallèle dans un seul arbre partagé | Le contrôle passait au rouge sur des fichiers qu'un autre agent était encore en train d'écrire | Un worktree git par agent constructeur |

## Où l'IA s'est trompée, et comment on l'a vu

| Ce que l'IA a dit ou fait | Comment on l'a vu |
|---|---|
| L'agent principal a dit que la console avait un bouton pour lancer la collecte ; elle n'en avait pas | Le propriétaire a lancé la chaîne et lu « 0 / 0 » ; le bouton a été ajouté |
| Un aperçu du résultat « Must d'abord » disait qu'une fonctionnalité tiendrait dans la capacité | La relance en direct après le code : elle ne tenait pas |
| La critique de story du modèle a inventé un seuil absent des preuves | Lu dans la sortie de l'essai ; les prompts interdisent désormais les chiffres absents de l'entrée, et le code les refuse à la nouvelle tentative |

## Encore à prouver

- Les quatre hypothèses n'ont pas été vérifiées auprès d'un vrai PO.
- Les étiquettes sont les nôtres : les évaluations disent que le modèle suit notre grille, pas qu'il lit bien de vrais
  clients.
- Le fournisseur cloud est mis de côté tant que les données personnelles ne peuvent pas être pseudonymisées : il n'y a
  donc aucune comparaison mesurée, sur le produit, entre le modèle auto-hébergé et le modèle cloud.
- La lecture de l'analyse v2 a tourné en direct mais n'a pas encore d'évaluation ; ses étapes des demandes et des
  thèmes sont en construction.
