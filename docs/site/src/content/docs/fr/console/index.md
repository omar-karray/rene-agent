---
title: "La console développeur"
description: "Ce qu'est la console développeur, comment elle est organisée et lesquelles de ses actions écrivent."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Ce qu'est la console

<!-- to write: purpose, who it is for -->

## La navigation

<!-- to write: table of every nav item, group by group -->

## Actions qui écrivent et actions qui lisent

<!-- to write: safe vs writing actions -->

## Ce que seul make fait

<!-- to write: up, demo-bake, demo-reset, docs-deploy, nuke -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

La console développeur est l'outil de l'opérateur. Elle se tient à côté du produit, pas dedans : le Product Owner
travaille dans les écrans de René (voir [René App](/fr/app/)) ; qui fait tourner la stack, règle un prompt ou évalue
René travaille ici. Elle répond à tout moment à trois questions : que fait René, qu'a-t-il envoyé au modèle et
qu'a-t-il reçu, et la stack est-elle en bonne santé ?

#### À quoi elle sert

- **Lancer le pipeline et le suivre.** Charger les données, collecter les retours, reconstruire l'index de
  connaissances, effacer ce que René a dérivé, lancer l'analyse et la priorisation, chacune avec une vue en direct du
  passage en cours.
- **Relire chaque passage.** Les étapes, les durées et les comptes de chaque passage, et chaque appel au modèle tel
  que le fournisseur l'a reçu et tel qu'il a répondu.
- **Essayer un modèle ou un prompt.** Effacer les données dérivées, relancer, comparer avec le passage précédent.
- **Tester René.** Parler à René en voyant tout ce qu'il reçoit et envoie, préparer des jeux de questions pour
  l'évaluer, générer de nouveaux retours fictifs.
- **Vérifier le système.** L'état de chaque service, le modèle actif, les autovérifications de la stack.

#### Où elle se trouve

À l'adresse `/console` de la stack en marche, servie par la même application web que le produit
(`web/app/console/`), adossée aux routes `/console/*` de l'API. Elle n'est servie que sur la machine locale. C'est un
outil, pas un écran du produit : elle montre les données brutes, les prompts et les appels au modèle que les écrans du
produit cachent.

**En anglais seulement, exprès** ([ADR-025](/fr/core/)). Les écrans du produit sont en français par défaut,
avec un sélecteur vers l'anglais, parce que leurs utilisateurs sont des Product Owners français. La console est
l'outil de l'opérateur, et ses lecteurs sont des développeurs et des évaluateurs : une seule langue, pas de
sélecteur. Ce que René écrit (thèmes, questions, retours) reste en français partout où cela s'affiche. Les libellés
de la console sont donc cités en anglais sur ces pages, entre guillemets.

#### Le menu en un coup d'œil

La barre du haut porte les sections de tous les jours ; les écrans de référence sont derrière « More ».

| Menu | Écran | Page ici |
|---|---|---|
| Runs | Le lanceur, la vue en direct, la comparaison, l'historique des passages, les graphes, les données | [Passages](/fr/console/runs/), [Effacer et comparer](/fr/console/reset-analysis/), [Graphes](/fr/console/runs/) |
| Prompts | Chaque fichier de prompt et où il sert | [Prompts et playground](/fr/console/prompts/) |
| Architecture | Chaque service de la stack, en direct ; le choix du modèle | [Système](/fr/console/architecture/) |
| Assistant | Le chat de René sur un banc d'essai | [Banc de l'assistant](/fr/console/assistant-workbench/) |
| Playground | Une conversation brute avec le modèle actif | [Prompts et playground](/fr/console/prompts/) |
| More → Dataset review, Tasks, Journal, Plan & docs | Les documents du projet lui-même | [Écrans du projet](/fr/console/) |
| More → Generate | Le générateur de retours fictifs | [Générateur de retours](/fr/console/dataset-generator/) |
| More → Question sets | Des questions pour évaluer le chat de René | [Jeux de questions](/fr/console/question-sets/) |

Un écran d'analyse suivra quand la nouvelle analyse (la lecture, puis les demandes et les thèmes) sera complète ;
d'ici là, un passage d'analyse se suit sur la page Runs comme les autres.

#### Comment la console pilote et observe le pipeline

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: La console pilote le pipeline et lit ce qu'il enregistre
  accDescr: L'opérateur lance une action depuis le lanceur. L'API exécute le graphe en arrière-plan, un passage à la fois, en appelant le modèle là où une étape en a besoin. Le passage publie une trace en direct faite de noms et de nombres, et enregistre sa ligne, les statistiques de ses étapes et chaque appel au modèle dans Postgres. La page Runs lit les deux, la trace pour la vue en direct, les enregistrements pour l'historique et le journal des appels.
  operator[Opérateur]
  runner[Lanceur<br/>une action à la fois]
  run[Passage d'un graphe<br/>dans l'API, en arrière-plan]
  model[Fournisseur du modèle]
  trace[Trace en direct<br/>noms et nombres seulement]
  records[Ligne du passage, statistiques<br/>et journal des appels dans Postgres]
  views[Page Runs<br/>direct, historique, appels]
  operator --> runner --> run
  run <--> model
  run --> trace --> views
  run --> records --> views
  views --> operator
  class operator po
  class runner,run,views step
  class model ext
  class trace,records src
```

<figcaption>La console lance des passages et lit deux choses qu'ils laissent : une trace pendant qu'ils tournent, un enregistrement quand ils finissent.</figcaption>
</figure>

Un bouton n'attend jamais la fin d'un passage : l'API répond aussitôt avec le numéro du passage (`202`), exécute le
graphe en arrière-plan (`api/app/runtime/graph_runs.py`) et refuse un second passage qui chevaucherait le premier (`409`). La
console suit ensuite ce numéro. Les mêmes passages peuvent être lancés par des cibles `make` ou depuis les écrans du
produit ; tous arrivent dans le même historique.
