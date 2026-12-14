---
title: "Le monde de démo"
description: "L'entreprise fictive Cadenza, les données de départ, l'horloge de démo et la façon dont l'état de démo est figé et restauré."
sidebar:
  order: 190
---

Cette page décrit les données sur lesquelles René travaille en démo et la mécanique qui les garde identiques d'un run à l'autre. Elle s'adresse aux développeurs et aux relecteurs. Tout ce que la démo montre est fictif : une entreprise de logiciels, ses clients et leurs retours ont été inventés pour ce projet, et les mêmes entrées produisent toujours le même état de départ.

## Cadenza et ses clients

Cadenza est une entreprise SaaS fictive qui vend un logiciel de gestion de projet (tableaux Kanban, listes, vue Gantt, sprints, commentaires et intégrations) à des équipes de 5 à 2 000 personnes. René est le copilote de sa Product Owner. Le monde est décrit dans des fichiers simples sous `seed/world/` :

| Fichier | Ce qu'il contient |
|---|---|
| `company.yaml` | L'entreprise, son équipe, ses offres et ses segments, ses versions et un glossaire |
| `product.yaml` | Les modules du produit, leurs fonctionnalités et leurs limites connues |
| `accounts.yaml` | 43 comptes clients, chacun avec une offre, un segment, un secteur et des contacts nommés |
| `personas.yaml` | Les types de personnes qui écrivent au support, comme un administrateur, un responsable sécurité ou un utilisateur final |
| `strategy.yaml` | Les objectifs et les angles stratégiques selon lesquels la PO priorise |
| `backlog.yaml` | Les 35 items du backlog de l'équipe, tels qu'ils existent dans Plane |

Chaque personne, entreprise et adresse est inventée. Les adresses e-mail utilisent le domaine réservé `.test` : aucune ne peut atteindre une vraie boîte, et le lint de la documentation refuse une vraie adresse. Le wiki produit que tient l'équipe fictive est lui aussi fictif (voir [Connaissances](/fr/core/knowledge/)).

## Le jeu de départ

Le jeu de départ est un jeu de données figé de 486 messages clients écrits en français, sur quatre canaux :

| Canal | Où il atterrit | Messages |
|---|---|---|
| E-mail | La boîte du support, dans Mailpit | 164 |
| Intake | L'intake de Plane, sous forme de tickets | 157 |
| In-app | Des fichiers JSON déposés dans le stockage | 98 |
| Commentaire | Les commentaires Plane sur les items du backlog | 67 |

Le jeu est construit en deux étapes, et la séparation suit la règle selon laquelle le code calcule et le modèle écrit. Un fichier de scénario (`seed/scenario.yaml`) est une spécification, pas des données : thèmes, signaux, effectifs, comptes, canaux et dates. Le code le déploie de façon déterministe, à partir d'une graine fixe, en un emplacement par message (`seed/data/slots.json`) et son étiquette de référence (`seed/labels.json`) : le genre, le résultat attendu, le sentiment, l'urgence, l'item du backlog avec lequel il doit être rapproché et s'il s'agit d'une tentative d'injection. Des rédacteurs n'ont ensuite écrit que le texte français de chaque emplacement. Les situations que le produit doit gérer sont plantées dans les données : des thèmes récurrents, un pic ces dernières semaines, des demandes qui correspondent à un item du backlog, des bugs, du bruit, la pression d'un seul compte et un message qui tente de donner des instructions au modèle.

Le retour qu'une personne ajoute depuis Flux (« Recevoir un retour client ») est ouvert aux administrateurs comme aux relecteurs, et c'est une donnée générée comme celles de la console : il ne fait pas partie du jeu de données figé.

`make seed` charge le jeu de données dans la table des comptes, le stockage, Mailpit et Plane. Il est idempotent : le relancer ne crée rien en double, car chaque élément porte un identifiant externe stable.

Les retours produits ensuite par le générateur de la console sont gardés à part dans `seed/generated/`. Le jeu figé ne lit jamais ce dossier ; les éléments générés n'atteignent René que lorsque l'opérateur les charge, et ils suivent alors les mêmes quatre canaux.

## L'horloge de démo

La logique relative au temps ne lit jamais directement l'horloge système. Le code appelle `now()`, qui renvoie la valeur de `DEMO_NOW` quand elle est définie et l'heure réelle sinon. `DEMO_NOW` doit porter un décalage UTC. Le scénario exprime chaque date en nombre de jours avant `DEMO_NOW`, sur une fenêtre de 56 jours : « les deux dernières semaines » et la détection du pic signifient donc la même chose le jour où les données sont figées et le jour de la démo. Les prompts de l'assistant reçoivent la même date comme date du jour.

## Figer et restaurer

Deux cibles rendent l'état de démo reproductible.

```bash
make demo-bake    # fige la stack en cours comme état de référence
make demo-reset   # le restaure en moins de trois minutes
```

Un « bake » écrit un dossier qui contient :

- un dump de la base de René (retours, thèmes, runs et leur journal de travail, scores, stories et fiches de bug, le registre des appels, les fils de chat, l'index de connaissances, les points de reprise des graphes et les comptes de connexion, mais jamais les sessions ni les tentatives) ;
- un dump de la base de Plane (projets, work items, intake, commentaires) ;
- la boîte Mailpit et les volumes de stockage, pour que les pièces jointes de Plane correspondent toujours à sa base ;
- un manifeste avec l'heure, la valeur de `DEMO_NOW`, les versions des images, les sommes de contrôle des fichiers et les effectifs qu'une restauration doit rétablir.

Le dossier reste sur la machine : les dumps contiennent des identifiants, ils ne sont donc jamais versionnés. Un nouveau « bake » est écrit à côté et ne remplace le précédent que lorsqu'il est complet, et le précédent est conservé.

Une restauration vérifie tout ce qu'elle peut avant d'arrêter quoi que ce soit. Elle refuse s'il n'existe aucun « bake », si les images ou `DEMO_NOW` diffèrent de ceux du « bake », ou si un run de graphe est en cours. Elle met ensuite de côté les comptes de connexion du jour (un mot de passe changé depuis le « bake » reste changé), arrête les services qui écrivent les données, remplace les deux bases et les volumes (une restauration, jamais une fusion), remet les comptes en place, déconnecte tout le monde, vide le cache de Plane et sa file de tâches pour qu'aucun webhook périmé ne se déclenche dans l'état restauré, relance les services et compare les effectifs au manifeste. Elle affiche l'heure et un résumé de santé, et n'affiche jamais un secret.

Tout élément à état ajouté au produit doit être couvert par le « bake » et la restauration.

## À lire aussi

- [Données et runs](/fr/core/data/) : les tables que le dump contient.
- [Ingestion](/fr/core/ingest/) : comment les quatre canaux deviennent des lignes de retours.
- [Qualité et évaluations](/fr/core/quality/) : les évaluations qui notent par rapport aux étiquettes de référence.
- [Commandes](/fr/core/commands/) : les cibles `make` pour l'état de démo.
