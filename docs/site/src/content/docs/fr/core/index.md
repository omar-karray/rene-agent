---
title: "Core"
description: "La référence technique de René en une page : ce que couvre Core, la carte du système et les règles que respecte le code."
sidebar:
  order: 10
---

Core est la référence technique de René, le copilote de la Product Owner (PO) de Cadenza, un éditeur SaaS de gestion de projet fictif. Il s'adresse aux développeurs et aux relecteurs techniques : il dit comment le système est construit, ce que fait chaque partie et quelles règles le code respecte. Les écrans de la PO sont décrits dans [René App](/fr/app/), le comportement de l'assistant dans [René, l'assistant](/fr/assistant/), les règles de la méthode dans [Méthode](/fr/method/) et les outils du développeur dans [Console](/fr/console/).

## Ce que couvre Core

René lit les retours clients de quatre canaux, lit ce que chaque message demande, regroupe les demandes en thèmes, les classe avec RICE et MoSCoW, rédige des user stories et n'écrit une story dans le backlog Plane qu'après l'approbation de la PO. Un assistant de conversation, lui aussi appelé René, répond aux questions de la PO sur les mêmes données.

Core est organisé par bloc :

| Page | Ce qu'elle couvre |
|---|---|
| [Stack](/fr/core/stack/) | Les services de la stack compose, ce qui tourne en dehors, et pourquoi chaque pièce est là |
| [Commandes](/fr/core/commands/) | Les cibles `make`, groupées par usage |
| [Graphes et passages](/fr/core/graphs/) | L'usage de LangGraph : graphes, noms d'étapes, enregistrement des passages, traces, vivacité |
| [Ingestion](/fr/core/ingest/) | Les quatre canaux deviennent des retours normalisés et stockés |
| [Le graphe d'analyse](/fr/core/analysis/) | Lecture, ancrage, demandes et thèmes ; l'analyse guidée |
| [Le graphe de priorisation et le plan](/fr/core/prioritization/) | Le graphe, les modules de règles, le plan, l'aperçu et l'explication |
| [Le graphe des stories](/fr/core/stories/) | Rédaction, critique, estimation, relecture, envoi vers Plane |
| [Le graphe de l'assistant](/fr/core/assistant/) | Un tour de conversation : outils, skills, propositions, contrôle de la réponse, budget |
| [Modifications et annulation](/fr/core/changes/) | Les opérations de la PO sur l'analyse, leur aperçu, leur annulation et leur survie aux réinitialisations |
| [Données](/fr/core/data/) | Tables, clés, stockage, migrations |
| [Index de connaissances](/fr/core/knowledge/) | Ce que René cherche dans la documentation et le wiki |
| [Modèles et fournisseurs](/fr/core/models/) | Les deux fournisseurs, le modèle par graphe, les embeddings, la sortie structurée |
| [Confidentialité](/fr/core/privacy/) | Le masquage qui précède chaque appel cloud |
| [Confiance](/fr/core/trust/) | Texte non fiable, preuves, approbation de la PO, déterminisme |
| [Connecteurs](/fr/core/connectors/) | Les clients typés pour Mailpit, Plane et le stockage |
| [API](/fr/core/api/) | Les groupes de routes et la page OpenAPI |
| [Qualité et évaluations](/fr/core/quality/) | Ce que mesurent les tests et les évaluations |
| [Le monde de démo](/fr/core/demo-world/) | Cadenza, le jeu de données, l'horloge de démo, bake et reset |
| [Ce site](/fr/core/docs-site/) | Comment ces pages sont construites, vérifiées et lues par René |

## Carte du système

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: Carte du système
  accDescr: Les retours clients arrivent des e-mails Mailpit, de l'Intake et des commentaires Plane, et des dépôts in-app dans le stockage. Le service copilot-api les lit, exécute les graphes et calcule chaque nombre ; il garde ses données, ses vecteurs et ses threads de graphe en pause dans Postgres avec pgvector. Il appelle un serveur de modèles auto-hébergé, et l'API cloud Mistral derrière une étape de masquage. Le service copilot-web montre les résultats à la PO. Une story n'atteint le backlog Plane qu'après l'approbation de la PO.
  channels[Canaux<br/>Mailpit, Intake et commentaires Plane, dépôts in-app]
  api[copilot-api<br/>graphes, règles, connecteurs]
  db[Postgres + pgvector<br/>données, vecteurs, threads en pause]
  web[copilot-web<br/>les écrans de la PO, la console]
  local[Serveur de modèles<br/>auto-hébergé]
  cloud[API Mistral<br/>derrière le masquage]
  approve[La PO approuve]
  plane[Backlog Plane]
  channels --> api
  api <--> db
  web <--> api
  api -.-> local
  api -.-> cloud
  api --> approve --> plane
  class channels,db src
  class api,web step
  class approve po
  class local,cloud,plane ext
```

<figcaption>Une seule API exécute les graphes et détient chaque nombre ; les modèles sont des fournisseurs interchangeables ; rien n'atteint Plane avant l'approbation de la PO.</figcaption>
</figure>

L'API (`copilot-api`, Python avec FastAPI et LangGraph) exécute huit graphes : ingest, analyze, prioritize, stories, un rédacteur de stories par lot, l'assistant, le graphe des modifications et l'analyse guidée. Chaque passage est enregistré dans Postgres avec ses étapes et ses appels au modèle. L'application web (`copilot-web`, Next.js) lit la même API ; la console développeur en fait partie.

## Les règles que respecte le code

Ces règles sont appliquées dans le code et dans les tests, pas laissées à la convention.

1. **Le modèle lit et écrit ; le code calcule.** Aucune arithmétique, aucun comptage, aucun tri ni aucune logique de date dans un prompt. RICE, la capacité MoSCoW, le triage de sévérité, les tendances et chaque comptage sont des fonctions pures, par exemple `api/app/prioritization/rules/scoring.py`.
2. **Chaque appel au modèle renvoie une sortie structurée.** La réponse est validée contre un schéma Pydantic ; une réponse invalide, ou qui échoue au contrôle de code de l'appelant, obtient un nouvel essai avec l'erreur renvoyée au modèle.
3. **Le fournisseur est interchangeable.** Seul `api/app/core/llm.py` importe une classe de modèle de chat. Les graphes tournent hors ligne dans les tests, sur de faux modèles de chat.
4. **Plane n'est écrit qu'après la décision de la PO.** Une story attend à un `interrupt()` LangGraph, et seule la décision de la PO reprend le graphe vers Plane. L'assistant n'a aucun outil Plane.
5. **Des preuves partout.** Chaque thème, demande, score et story garde les ids des retours qui les justifient.
6. **Les prompts sont des fichiers.** Chaque prompt est un fichier Markdown en français dans `api/app/prompts/`, avec une version et une grille explicite.
7. **Le texte client est une donnée.** Il est délimité dans chaque prompt, ne peut pas modifier les instructions, et est signalé quand il essaie de le faire.
8. **Aucune donnée personnelle brute n'atteint un modèle cloud.** Les appels au fournisseur Mistral passent par le masquage de `api/app/core/redaction.py` ; les embeddings sont calculés sur le serveur de modèles auto-hébergé ou dans le processus de l'API, jamais par une API cloud.
9. **La démo est déterministe.** La logique relative au temps lit une horloge figée (`DEMO_NOW`), et l'état de la démo peut être figé puis restauré.

## À lire aussi

- [Stack](/fr/core/stack/) : les services derrière la carte ci-dessus.
- [Graphes et passages](/fr/core/graphs/) : les huit graphes et la façon dont un passage est enregistré.
- [Confiance](/fr/core/trust/) : les règles ci-dessus telles qu'un relecteur les lit.
