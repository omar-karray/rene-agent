---
title: "Graphes et exécutions"
description: "Comment René utilise LangGraph : les graphes, les noms d'étapes, l'enregistrement des exécutions, les traces, la vivacité et la sortie structurée avec sa reprise."
sidebar:
  order: 40
---

Cette page explique comment René utilise LangGraph : quels graphes existent, comment leurs étapes sont nommées, et comment chaque exécution est enregistrée, tracée et maintenue en vie. Elle s'adresse aux développeurs qui lisent ou étendent un graphe. Chaque graphe a sa propre page ; celle-ci contient ce qu'ils partagent.

Un **graphe** est un graphe d'états LangGraph dont les nœuds sont des étapes exécutées par le code ou par le modèle. L'essentiel du travail de René est fait par des **workflows**, des graphes à étapes fixes où le code et le modèle interviennent à tour de rôle ; seul l'assistant laisse le modèle choisir ses outils, dans une boucle que le code borne. Les étapes fixes sont prévisibles, testables sur des faux modèles et robustes sur un modèle auto-hébergé, si bien que le libre choix des outils est réservé à la conversation.

## Les graphes du produit

| Graphe | Fait | Démarré par | Pause pour la PO |
|---|---|---|---|
| `ingest` | Les quatre canaux deviennent des lignes `feedback` ; aucun appel au modèle | `POST /ingest/run`, `make ingest` | non |
| `analyze` | Les retours deviennent des besoins, des besoins ancrés, des demandes et des thèmes, en quatre étapes | `POST /analysis/run`, `make analysis` | non |
| `guided_analysis` | La file de retours d'une personne est analysée en deux étapes : les besoins (`show_needs`, `await_needs`, `settle_needs`), puis où va chacun (`route_needs`, `explain_routes`, `await_routes`, `settle_routes`). Une session par personne ; chaque étape est son propre run ; le modèle est celui d'Analyse | la discussion de René, la skill `/analyser` | oui : à `await_needs`, à `await_routes`, et dans `pause_session` |
| `prioritize` | Les demandes sont jugées, notées, classées et expliquées | `POST /prioritize/run`, enchaîné après une analyse | non |
| `stories` | Une demande devient une story, relue, puis envoyée à Plane (`load_request`, `draft`, `invest_critic`, `revise`, `estimate`, `review`, `apply_edit`, `approve`, `push_to_plane`, `export`, `set_aside`, `take_back`) | `POST /stories/draft`, l'outil `draft_story` de l'assistant | oui : à `review` |
| `draft_stories` | Le haut du plan est rédigé, un fil `stories` chacune (`select_requests`, `draft_each`, `report`) | `POST /stories/batch` | non en soi ; chaque fil qu'il démarre attend |
| `bug_sheet` | Une demande de bug devient une fiche, relue, puis envoyée à Plane (`load_bug`, `draft`, `review`, `apply_edit`, `approve`, `send_to_plane`, `set_aside`, `take_back`) ; voir [Fiches de bug](/fr/core/bugs/) | `POST /bugs/sheets` | oui : à `review` |
| `assistant` | Un message de la PO devient une réponse vérifiée (`prepare`, `guide`, `clarify`, `read_intent`, `agent`, `tools`, `answer`) | `POST /assistant/threads/{id}/messages` | non |
| `changes` | Une proposition de René attend la décision de la PO (`load_proposal`, `await_decision`, `apply_decision`) | les outils d'écriture de l'assistant | oui : à `await_decision` |
| `guided_cleanup` | Le ménage du backlog : le code trouve les candidats, René propose une carte à la fois ; aucun appel au modèle et aucune ligne de run | la skill `/organiser` | oui : à chaque carte, et dans `pause_session` |

Deux autres graphes sont des outils de laboratoire hors du produit : le générateur de retours (`seedgen` : `plan`, `context`, `invent_companies`, `draft`, `check`, `write`) et le rédacteur de jeux de questions (`questiongen`). Ils s'exécutent depuis la console, et le générateur peut utiliser un modèle cloud, derrière la garde du canon. Le modèle de chaque graphe vient du catalogue de modèles et des affectations de la console ([Modèles et fournisseurs](/fr/core/models/)).

Trois graphes sont **silencieux** : l'assistant, l'analyse guidée et la fiche de bug n'écrivent aucun évènement de run dans le fil d'activité, car un run par tour de chat, par clic ou par décision l'inonderait (`api/app/domain/activity.py`). Ce que la PO décide s'y trouve comme évènement propre. Ce que chaque graphe fait à chaque objet est dans le journal de travail ([René en direct](/fr/core/live/)).

Chaque graphe est compilé une fois pour le dessin (la vue des graphes de la console et LangGraph Studio la lisent) et compilé de nouveau avec le checkpointer Postgres partagé quand il s'exécute avec une interruption. Le graphe `analyze` contient quatre sous-graphes compilés comme nœuds (`read_new_feedback`, `ground_needs`, `plan_requests`, `group_themes`) ; chacun s'exécute aussi seul.

Les dépendances arrivent dans un graphe par son contexte d'exécution : magasins, clients, routeur de modèles et horloge de démo. Les tests exécutent le même graphe sur des faux en mémoire et de faux modèles de chat, hors ligne.

## Les noms d'étapes

Une étape se nomme **verbe + objet** dans les mots du produit : `read_feedback`, `score_rice`, `push_to_plane`. Les graphes dont l'état est sauvegardé puis repris (stories, fiches de bug, assistant, changements et `seedgen`) gardent des noms courts comme `draft`, `review` et `approve`. Le nom d'un nœud est le nom de sa fonction, si bien que le code, les traces, la console et ces pages ne peuvent pas diverger. Un nom de nœud fait partie de chaque point de contrôle stocké, donc il ne change pas dès qu'un graphe peut être mis en pause. La console dessine un graphe à partir de la description propre à LangGraph, les étapes d'un sous-graphe étant montrées à la place du sous-graphe ; les noms d'étapes sont donc uniques dans les étapes d'un même graphe.

## Comment une exécution est enregistrée

Chaque exécution ouvre une ligne `run` avec son graphe, le fournisseur et le modèle qu'elle utilise, et son début ; elle ferme la ligne avec ses statistiques. Le début et la fin viennent de l'horloge de Postgres, donc ils forment un registre de ce qui s'est réellement passé et ne lisent jamais l'horloge de démo.

- **Démarrage.** Une route démarre une exécution en arrière-plan et répond 202 avec l'identifiant de l'exécution. Une seule exécution d'un graphe à la fois par processus d'API (409 sinon). Les exécutions qui partagent le modèle ou modifient les données qu'elles lisent se refusent mutuellement : une analyse, une priorisation, un lot de stories, une réinitialisation et un amorçage.
- **Modèle épinglé.** Une exécution demande au routeur le modèle de son graphe au démarrage et le garde. Un changement dans la console s'applique à l'exécution suivante.
- **Statistiques.** Un gestionnaire de rappels passé dans la configuration de l'exécution enregistre, par étape, le temps passé et les appels au modèle faits, chaque reprise comptant pour un appel. Il n'enregistre que des noms, des nombres et des durées, jamais le texte des clients. Les comptes propres à l'exécution (besoins lus, demandes écrites, positions d'un plan) sont à côté.
- **Modèle perdu en cours d'exécution.** Une étape modèle qui perd son fournisseur arrête l'exécution là où elle est et garde ce qui est fait : classer la moitié d'un backlog induirait en erreur, donc les étapes suivantes ne demandent rien et l'étape d'enregistrement écrit ce qui existe.

## La trace et le registre des appels

Deux enregistrements, séparés à dessein.

- **La trace en direct** (`GET /runs/{id}/trace`, évènements envoyés par le serveur) publie `node_start`, `node_end` avec la durée et les comptes du nœud, `llm_call` avec le modèle, les jetons et le temps, et un `done` final avec le rapport de l'exécution. Un abonné tardif reçoit d'abord tout ce qui est déjà publié. La trace contient des nombres et des noms, jamais des mots de clients, et le hub garde les 20 dernières exécutions ; la table `run` est l'enregistrement permanent.
- **Le registre des appels** (`llm_call`) contient chaque appel au modèle d'une exécution tel que le fournisseur l'a reçu et tel qu'il a répondu. Pour un fournisseur cloud, le registre contient le texte masqué, donc il montre exactement ce qui a quitté la machine. Les instructions d'un appel sont stockées une fois par texte distinct, par SHA-256, dans `llm_system_prompt`. Les appels sont numérotés par exécution, et l'évènement `llm_call` de la trace porte le même numéro, si bien que la console ouvre le prompt et la réponse d'une ligne de trace.

Le registre des appels est le seul endroit qui contienne du texte de clients dans des prompts ; il reste dans la base propre à René et n'est lu que par la console.

## Vivacité

Une exécution est vivante tant que son processus détient un verrou consultatif Postgres. La ligne d'exécution et le verrou sont créés dans une seule transaction, sur une connexion propre à l'exécution ; quoi qui termine le processus (un redémarrage, un plantage, un kill), Postgres abandonne aussitôt la connexion et le verrou. Les exécutions dont le verrou a disparu sont closes comme interrompues, en gardant ce qu'elles contenaient, au démarrage de l'API et avant toute liste d'exécutions ouvertes.

L'âge d'une exécution ne dit rien de son processus, et une ligne ne peut pas savoir si son processus vit ; Postgres, si. Les commandes qui réécrivent des données dérivées (une réinitialisation, un recalcul d'embeddings, une réinitialisation de démo) refusent de s'exécuter à côté d'une exécution vivante.

## Sortie structurée et reprise

Chaque appel au modèle renvoie un objet d'un type Pydantic, validé, avec une reprise qui renvoie l'erreur au modèle. Le contrôle de code propre à l'appelant partage cette reprise. Une défaillance de transport lève aussitôt une erreur, sans reprise cachée. [Modèles et fournisseurs](/fr/core/models/#sortie-structurée) décrit le mécanisme et ses exceptions.

## À lire aussi

- [Le graphe d'analyse](/fr/core/analysis/), [Le graphe de priorisation et le plan](/fr/core/prioritization/), [Le graphe des stories](/fr/core/stories/), [Le graphe de l'assistant](/fr/core/assistant/) et [Modifications et annulation](/fr/core/changes/) : une page par graphe.
- [Ingestion](/fr/core/ingest/) : le graphe qui n'utilise aucun modèle.
- [Fiches de bug](/fr/core/bugs/) et [René en direct](/fr/core/live/) : le graphe des bugs et le journal de travail.
- [Données](/fr/core/data/) : les tables `run` et `llm_call`.
