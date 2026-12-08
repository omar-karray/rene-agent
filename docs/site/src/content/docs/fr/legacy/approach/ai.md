---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
title: L'IA au travail, et son contrôle
description: Qui fait quoi entre le responsable du projet et les agents IA, la boucle d'une tâche, les contrôles et ce que chacun a attrapé, et là où l'IA s'est trompée.
---

René est construit par des agents IA de code dirigés par un humain, le responsable du projet. Cette page dit
qui fait quoi, comment une tâche se déroule, quels contrôles existent et ce que chacun a attrapé. Chaque fait vient
du journal du projet.

*Vérifié contre le journal jusqu'au 2026-12-04.*

## Qui fait quoi

| Qui | Rôle | Concrètement |
|---|---|---|
| Le responsable du projet (humain) | La direction, les décisions, un feu vert explicite pour chaque tâche, des vérifications à la main | Tranche entre les options qu'une tâche fait apparaître ; rien ne démarre sans feu vert |
| L'agent principal (Claude Opus) | Planifie, construit, briefe les autres agents, relit leurs changements, fusionne, lance les vérifications réelles, écrit le journal | La plupart des tâches ; le travail de chaque agent passe par sa relecture |
| Les agents constructeurs | Travaillent en parallèle, chacun sur sa tâche et ses fichiers, tenus hors des documents partagés | Seul l'agent de la seconde vague de données a travaillé dans sa propre copie du dépôt ; les autres partageaient un seul arbre ([une impasse](/fr/legacy/approach/path/#la-méthode)) |
| Les agents rédacteurs | Écrivent les textes des clients fictifs à partir des emplacements générés | 4 agents pour les 273 premiers textes, puis 3 pour les 43 de la seconde vague |
| Un relecteur indépendant sur un autre modèle (Claude Fable) | Lit un plan avant tout code | Le premier plan : « approuvé avec changements », estimation trop basse d'environ 40 %. Puis quatre plans du 4 déc. : 5, 10, 7 et 9 changements acceptés |
| Des agents de documentation | Écrivent les pages du site d'une tâche, dans les deux langues ; l'agent principal les relit | Consignés sur trois tâches du 4 déc. : les nouveaux retours qui rejoignent les thèmes, l'injection rendue visible, le tri des bugs |

## La boucle d'une tâche

1. **Le plan** : ce que la tâche change, ce qu'elle ne fera pas, comment elle sera prouvée.
2. **La relecture** : pour les tâches plus grosses, le relecteur indépendant lit le plan ; le responsable du projet
   voit ce qui a été accepté.
3. **Le feu vert** du responsable du projet.
4. **Les tests d'abord** pour la logique métier, vus en échec avant que le code existe.
5. **La construction**, puis `make test` et `make lint`.
6. **La preuve réelle** sur la pile qui tourne, par commande.
7. **La relecture de l'agent principal** sur ce qu'un agent a produit.
8. **Une entrée du journal** : ce qui a été fait, la commande qui l'a prouvé, ce que le responsable du projet doit
   vérifier, les impasses.

La règle derrière l'étape 8 : ne jamais affirmer que quelque chose marche sans la commande qui l'a montré.

## Les contrôles, et ce que chacun a attrapé

| Contrôle | Ce qu'il a attrapé ou montré | Source |
|---|---|---|
| Des tests écrits d'abord et vus en échec | Le calcul des scores atteint 100 % de couverture des lignes et des branches ; un test existant a rejeté la première version de la règle « les Must d'abord » | T5.1, ADR-035 |
| Des modèles factices, pas de réseau dans les tests | La suite de tests est passée avec tout le réseau sortant bloqué | T9.6 |
| Des mutations volontaires du code | Deux mutations de la déduplication et du saut des e-mails ont chacune été attrapées par un test | T3.2 |
| Le lint de la documentation, lancé dans la construction | Une adresse privée plantée dans une page a fait échouer la construction : rien n'aurait été publié | S4 |
| Les relectures de l'agent principal | Trois corrections à la source dans les contrôles de santé ; des passages Studio qui sautaient le journal des appels au modèle ; un test qui modifiait une liste partagée sur place et ne passait que grâce à l'ordre des fichiers ; des durées de passage horodatées avec l'horloge de la démo | T0.4 review, TC.5, T4.4, live progress |
| Des vérifications réelles sur la pile | Les critères d'acceptation d'une story rendus « Étant donné je suis » (il manquait « que ») ; une construction de production du web qui refusait l'heure courante au pré-rendu, ce que le lint et la vérification des types ne voient pas | T6.4 live check, live progress |
| Les relectures indépendantes des plans | Le plan prévoyait de montrer la citation clé d'un message signalé : l'injection était au caractère 637 sur 855, hors de cette citation, donc le texte entier est montré ; une quatrième gravité pour les bugs silencieux, abandonnée parce qu'elle basculait à un jour de la date de démo | TT.2, TT.4 |

## Vérifié ou décidé à la main

Seulement les vérifications et décisions qu'une entrée du journal consigne :

- **Vérifié par le responsable du projet** : le canon de l'entreprise fictive, validé ; les 11 noms de thèmes du
  premier passage réel, approuvés tels quels ; les réglages de construction du site de documentation, posés par le
  responsable du projet après lecture du journal de construction.
- **Une règle du responsable du projet** : un seul gros modèle local chargé à la fois sur le Mac mini.
- **Décidé par le responsable du projet** : un stockage auto-hébergé plutôt qu'un stockage cloud ; le nom Cadenza ;
  les dates des retours dans notre base plutôt que dans Plane ; le modèle d'embeddings `embeddinggemma-300m` ;
  `mistral-medium-2604` comme modèle cloud ; le rattachement des comptes par domaine e-mail, la déduplication, le
  catalogue des modules dans le prompt et l'urgence laissée telle quelle ; les valeurs du calcul des scores ; les
  Must d'abord ; l'anglais comme langue de référence du site ; des écrans produit bilingues ; les fournisseurs cloud
  et de rejeu mis de côté, avec une première porte en local seulement.
- **Encore sur la liste du responsable du projet** : lire chaque texte généré, dont les 43 de la seconde vague ; la
  conversation avec un vrai PO ; beaucoup de points « à vérifier par l'humain » sans entrée qui les confirme.

## Là où l'IA s'est trompée, et comment on l'a vu

| Ce que l'IA a dit ou fait | Comment on l'a vu | Ce qui a changé |
|---|---|---|
| L'agent principal a dit que la console de développement avait un bouton pour lancer la collecte ; elle n'en avait pas | Le responsable du projet a alimenté la pile, lancé l'analyse et lu « 0 / 0 » | Le bouton a été ajouté |
| L'aperçu du résultat « les Must d'abord » donné par l'agent principal oubliait deux fonctions proposées Should et disait que l'export PDF du Gantt tiendrait | Le nouveau passage réel après le code : il ne tient pas | L'entrée consigne l'aperçu faux |
| Un agent de données a écrit que tous les outils nommés dans le jeu de données étaient fictifs | Vu en écrivant la page du jeu de données : Jira, Asana et Bitbucket sont réels ; seul l'autorouteur est inventé | La page le dit |
| La première formulation de la tâche disait que le message signalé n'était « jamais lu par le modèle » | Consigné pendant cette tâche : l'extraction le lit, c'est ainsi qu'il est signalé | Le texte a été réécrit |
| La critique de story du modèle a inventé un seuil (« 9pt ») absent des preuves | Lu dans la sortie du spike du modèle | Les prompts interdisent les chiffres absents de l'entrée, et le code les refuse à la nouvelle tentative |

## Les garde-fous

- **Les règles écrites des agents**, que chaque agent lit d'abord : le modèle lit et écrit, le code calcule ; une
  sortie structurée avec une seule nouvelle tentative ; aucune écriture dans Plane sans une pause que le PO reprend ;
  les identifiants des preuves partout ; des prompts en fichiers versionnés ; le texte client est une donnée, jamais
  une instruction ; pas de données personnelles brutes vers un modèle cloud ; une démo déterministe.
- **Ne jamais affirmer sans la commande** qui l'a prouvé, dans chaque entrée du journal.
- **Le lint de la documentation** dans la construction du site : les secrets, les adresses privées, les vrais
  e-mails et l'énoncé du test n'atteignent jamais le site publié ([Ce site](/fr/legacy/this-site/)).
- **Le fournisseur cloud est verrouillé dans le code** tant que la pseudonymisation n'existe pas
  ([ADR-024](/fr/core/decisions/#les-modèles-de-langage)).
