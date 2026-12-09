---
title: "Core"
description: "La référence technique de René en une page : ce que couvre Core, la carte du système et les règles que respecte le code."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer, reviewer) -->

## Ce que couvre Core

<!-- to write: scope and map of the Core pages -->

## Carte du système

<!-- to write: Mermaid flowchart TB -->

## Les règles que respecte le code

<!-- to write: present-tense rules -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René est un agent IA pour le Product Owner (PO) de Cadenza, un éditeur SaaS fictif. Il collecte les retours clients
de quatre canaux, lit chaque message, transforme ce que les clients demandent en demandes regroupées en thèmes, classe
les demandes avec RICE et MoSCoW, rédige des user stories, et n'écrit une story dans le backlog Plane qu'une fois que
le PO l'a validée. Un assistant de conversation, lui aussi appelé René, répond aux questions du PO sur les mêmes
données.

Core en est le côté technique : comment tout cela est construit, et pourquoi chaque pièce est comme elle est. Les
écrans du PO sont décrits dans [René App](/fr/app/), les outils du développeur dans [Console](/fr/console/).

#### L'architecture en une image

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: L'architecture de René
  accDescr: Les retours clients de quatre canaux (e-mail, Intake de Plane, commentaires Plane, dépôts in-app) entrent dans le graphe de collecte, qui n'utilise aucun modèle. Le graphe d'analyse les lit en besoins, demandes et thèmes ; le graphe de priorisation classe les demandes avec RICE et MoSCoW calculés par le code ; le graphe des stories rédige une story et s'arrête jusqu'à ce que le PO la valide, et c'est seulement alors qu'il écrit un work item dans Plane. René l'assistant lit les mêmes données avec ses outils et peut lancer une story. Chaque appel au modèle va à un modèle de langage interchangeable. La console développeur lance et suit les passages.
  channels[Quatre canaux<br/>e-mail, Intake,<br/>commentaires, in-app]
  ingest[Collecte<br/>sans modèle]
  analysis[Analyse<br/>besoins, demandes, thèmes]
  prioritize[Priorisation<br/>RICE et MoSCoW en code]
  stories[Stories<br/>rédaction, critique, estimation]
  approve[Le PO valide]
  plane[Backlog Plane]
  assistant[René, l'assistant<br/>outils de lecture + draft_story]
  model[Modèle de langage<br/>un fournisseur interchangeable]
  console[Console développeur<br/>passages, traces, évaluations]
  channels --> ingest --> analysis --> prioritize --> stories --> approve --> plane
  assistant -- draft_story --> stories
  analysis & prioritize & stories & assistant -.-> model
  console -.-> ingest & analysis & prioritize
  class channels,console src
  class ingest,analysis,prioritize,stories,assistant step
  class approve po
  class plane,model ext
```

<figcaption>Cinq graphes dans une seule API ; le modèle est appelé depuis leurs étapes ; rien n'atteint Plane avant la validation du PO.</figcaption>
</figure>

Chaque boîte indigo est un graphe LangGraph exécuté par l'API (`copilot-api`, Python et FastAPI). Chaque passage est
enregistré dans Postgres avec ses étapes et ses appels au modèle : c'est ce que montre la console développeur. Les
écrans du produit (`copilot-web`, Next.js) lisent la même API.

#### Les règles que chaque changement respecte

Les règles des agents du projet (`AGENTS.md` dans le dépôt) fixent une courte liste de règles strictes. La plupart des
choix de ces pages découlent de l'une d'elles.

1. **Le LLM lit et rédige ; le code calcule.** Aucun calcul, comptage, tri ni logique de date dans un prompt. RICE est
   du Python pur dans `app/prioritization/rules/scoring.py`.
2. **Chaque appel au modèle rend une sortie structurée**, validée par un schéma Pydantic, avec une seule nouvelle
   tentative qui renvoie l'erreur au modèle.
3. **Indépendant du fournisseur.** Seul `app/core/llm.py` sait quel modèle répond ; les tests exécutent les graphes
   sur de faux modèles.
4. **Aucune écriture dans Plane sans le PO.** Une story attend à un `interrupt()` LangGraph jusqu'à ce que le PO la
   reprenne.
5. **Des preuves partout.** Chaque thème, demande, score et story garde les identifiants des retours qui le
   justifient.
6. **Les prompts sont des fichiers** dans `api/app/prompts/`, versionnés, en français, avec des grilles explicites.
7. **Le texte client est une donnée non fiable.** Il est délimité dans les prompts, ne peut jamais changer les
   instructions, et il est signalé quand il essaie.
8. **Aucune donnée personnelle brute vers un modèle cloud.** Les appels cloud exigent un pseudonymiseur ; les
   embeddings ne partent jamais vers une API cloud.
9. **Une démo déterministe.** La logique liée au temps lit une horloge de démo figée, et l'état de démo peut être
   figé puis restauré.

#### Dans cette section

| Page | Ce qu'elle couvre |
|---|---|
| [Stack et installation](/fr/core/stack/) | Les services, les bibliothèques, comment tout lancer sur une seule machine |
| [Modèles](/fr/core/models/) | La couche LLM, la sortie structurée, les prompts, les embeddings, les données personnelles et le cloud |
| [Graphes d'agent](/fr/core/graphs/) | Collecte, analyse, priorisation, stories et l'assistant, étape par étape |
| [Données et passages](/fr/core/data/) | Le modèle de données, la chaîne de preuves, les passages et leur vie, le stockage, l'index de connaissances |
| [Connecteurs](/fr/core/connectors/) | Les clients minces pour Plane, Mailpit, SMTP et le stockage objet |
| [Confiance et sécurité](/fr/core/trust/) | Validation, preuves, texte non fiable, données personnelles, ce que les écrans montrent comme travail du modèle |
| [Tests et évaluations](/fr/core/quality/) | Ce que mesurent `make test`, `make lint` et chaque évaluation, avec les derniers chiffres |
| [Comment il a été construit](/fr/start/) | Du problème à l'agent : comment l'IA a été utilisée et contrôlée |
| [Décisions d'architecture](/fr/core/) | Chaque choix structurant, ses raisons et ce qui a été écarté |
