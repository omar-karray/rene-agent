---
title: "Données"
description: "La base de données, ses tables et clés principales, les backends de stockage et les migrations."
sidebar:
  order: 110
---

Cette page décrit où René garde ses données : la base Postgres et ses tables, les clés qui nomment les objets, le stockage de fichiers et les migrations. Elle s'adresse aux développeurs. René garde les lignes, les vecteurs, l'historique des exécutions et l'état des graphes en pause dans une seule base ; les fichiers vivent à part, dans un stockage compatible S3.

## Base de données et extensions

Les données de René vivent dans une seule base **Postgres 16** avec l'extension **pgvector** (image `pgvector/pgvector` 0.8.7). Une seule base contient les retours clients et ce que René en dérive, les vecteurs, l'historique des exécutions et le registre des appels, et les tables de points de contrôle de LangGraph, qui contiennent les graphes en pause pour la PO. À quelques milliers de lignes, une base vectorielle séparée ajouterait un service sans ajouter de capacité, et une seule transaction peut écrire une demande, ses preuves et son vecteur ensemble.

Les vecteurs sont `vector(768)`, la dimension du modèle d'embeddings, avec des index HNSW cosinus. Chaque vecteur stocké enregistre le modèle qui l'a produit, si bien qu'un changement de modèle d'embeddings peut retrouver ce qu'il faut recalculer.

L'intégrité vit dans le schéma, pas seulement dans le code :

- Un retour est unique par `(channel, source_ref)`, donc l'ingestion ne crée jamais de doublon.
- Les preuves et l'appartenance aux thèmes sont des clés étrangères, donc une preuve ne peut pas pendre dans le vide.
- Les vocabulaires fermés (canal, nature, statut) sont des colonnes texte avec contraintes CHECK plutôt que des enums natifs, donc ajouter une valeur est un simple changement de contrainte dans une migration.

Les données dérivées sont jetables. Les retours clients sont l'entrée fixe ; thèmes, demandes, preuves, scores, stories et items Plane de René peuvent être effacés et reconstruits, tandis que ce que la PO a façonné est conservé (voir [Modifications et annulation](/fr/core/changes/#survie-aux-réinitialisations)).

## Tables principales

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'un retour client à une story
  accDescr: Un compte client envoie un retour. La lecture transforme un retour en 0 à 6 besoins, chacun avec des citations textuelles. Un besoin appuie une demande ; la table des preuves, dérivée des besoins, relie chaque demande aux retours qui la justifient, avec une citation. Les demandes sont regroupées en thèmes. Un score appartient à une demande, tout comme une story, qui devient un work item Plane une fois que la PO l'a approuvée.
  account[account]
  feedback[feedback<br/>un message]
  need[feedback_need<br/>0 à 6 par retour]
  request[request<br/>fonctionnalité ou bug]
  evidence[evidence<br/>demande, retour, citation]
  theme[theme]
  score[score<br/>RICE, MoSCoW]
  story[story<br/>fil LangGraph]
  plane[Work item Plane]
  account --> feedback --> need --> request --> theme
  need -. dérive .-> evidence
  evidence --> request
  score --> request
  story --> request
  story -- approuvée --> plane
  class account,feedback,need,request,evidence,theme,score,story src
  class plane ext
```

<figcaption>Chaque objet dérivé renvoie, par des clés étrangères, au retour qui le justifie.</figcaption>
</figure>

| Table | Contient |
|---|---|
| `account` | Les entreprises clientes de Cadenza : segment, offre, MRR, sièges et le domaine e-mail sur lequel l'ingestion rapproche les expéditeurs |
| `feedback` | Un message client : canal, identifiant source, compte, texte et date ; puis ce que la lecture en a dérivé, son vecteur et le modèle qui l'a produit |
| `feedback_need` | Un besoin lu dans un retour : nature, énoncé, citations textuelles, module, vecteur, verdict d'ancrage, la demande qu'il appuie et s'il est mis de côté |
| `request` | Une demande de fonctionnalité ou de correction : titre et description générés, titre propre à la PO, thème, appariement au backlog, centroïde |
| `evidence` | Pourquoi une demande existe : une ligne par retour qui l'appuie, avec la citation montrée à la PO ; dérivée des besoins |
| `theme`, `feedback_theme` | Les thèmes (libellé généré, libellé propre à la PO, centroïde) et leurs retours membres, dérivés des besoins |
| `score` | Une notation d'une demande : le jugement du modèle et les facteurs calculés par le code, ou la dérogation de la PO comme ligne à part |
| `story` | Une user story, son verdict INVEST, son estimation, son statut, son identifiant Plane, l'erreur d'envoi et le fil LangGraph où elle attend |
| `run`, `llm_call`, `llm_system_prompt` | Chaque exécution de graphe avec ses statistiques, chaque appel au modèle qu'elle a fait, et chaque texte d'instruction distinct une seule fois |
| `chat_thread` | Les conversations de la PO avec René, telles que l'historique les liste |
| `knowledge_chunk` | Sections des deux sites publics, pour la recherche ; voir [Index de connaissance](/fr/core/knowledge/) |
| `change_proposal`, `change_log` | Les modifications que René propose et chaque modification faite à l'analyse, avec son inverse |
| `model_assignment` | Le fournisseur et le modèle que la console a choisis pour chaque graphe |
| `activity_event` | Ce qui s'est passé et qui l'a fait, le fil que l'assistant lit pour se remettre à jour |
| `bench_session`, `bench_question`, `bench_answer`, `eval_run` | Les enregistrements d'évaluation du développeur : le banc de questions et les évaluations d'étapes |

Une demande compte chaque retour une seule fois, donc la Portée ne compte jamais un message deux fois, même quand un retour à deux besoins appuie deux demandes. Un thème est l'identifiant de sa ligne : un nouveau retour rejoint le thème où la règle de regroupement l'aurait mis, et seul le reste est regroupé à nouveau, si bien que identifiants, noms et liens survivent aux nouvelles données.

Les heures d'exécution (`started_at`, `finished_at`) viennent de l'horloge de Postgres, un registre de ce qui s'est réellement passé ; la logique temporelle du produit lit l'horloge de démo ; voir [Le monde de démo](/fr/core/demo-world/#lhorloge-de-démo).

## Clés et poignées

Chaque objet que la PO ou le modèle nomme a une clé typée : un préfixe de type, un trait d'union et le numéro de l'objet. Une clé porte son type pour qu'un numéro seul ne nomme jamais deux objets. Les clés se lisent quelle que soit la casse, avec un trait d'union, une espace ou rien entre le préfixe et le numéro.

| Type | Format de clé | Identifiant |
|---|---|---|
| retour client | `FB-<n>` | `feedback.id` |
| demande | `REQ-<n>` | `request.id` |
| thème | `TH-<n>` | `theme.id` |
| story | `US-<n>` | `story.id` |
| item du backlog | `CAD-<n>` | L'identifiant de séquence de Plane ; le préfixe est l'identifiant du projet Plane |
| compte | `ACC-<n>` | Le numéro du compte, sur deux chiffres au moins |
| exécution | `RUN-<n>` | `run.id` |

Une section de wiki ou de docs est `wiki:<n>` ou `doc:<n>`, et un module du produit est `module:<key>`. Ce ne sont pas des lignes que la PO numérote. L'application web a la même table dans `web/lib/keys.ts`. Un item du backlog créé par l'amorçage porte aussi un identifiant externe `BL-<n>` dans Plane, que René fait correspondre à la clé `CAD-<n>` de l'item.

## Stockage

Les fichiers vivent dans un seul bucket avec trois préfixes : `drops/` (les retours dans l'application, le quatrième canal), `raw/` (une copie de chaque charge utile ingérée, gardée comme preuve, au mieux) et `exports/` (la copie Markdown de chaque story approuvée). Les points de contrôle des graphes et les lignes de retours sont dans Postgres, et les téléversements propres à Plane sont dans un autre bucket du même silo, que René ne touche jamais.

Deux backends se tiennent derrière une petite interface asynchrone, `Storage` dans `api/app/core/storage.py` :

| Backend | Ce que c'est |
|---|---|
| `s3` | N'importe quelle API S3 : le service silo de la stack ; un autre point d'accès et d'autres clés sélectionnent un autre service S3 |
| `local` | Un répertoire, pour les tests hors ligne et comme repli |

Le backend actif change à l'exécution (`PUT /storage/active`), comme le fournisseur de modèles. `boto3` est synchrone, donc chaque appel s'exécute dans un thread de travail. `make storage-check` fait l'aller-retour sur les deux.

## Migrations

Le schéma est géré par Alembic. Les migrations vivent dans le paquet, `api/app/db/migrations/`, si bien que l'image les embarque avec le code ; l'URL de la base vient de `DATABASE_URL`. `make migrate` les applique et crée les tables de points de contrôle de LangGraph, dont LangGraph gère lui-même les versions ; il remplit aussi `chat_thread` pour toute conversation qui a un point de contrôle mais aucune ligne. Il est idempotent et se lance après chaque pull. `make db-check` vérifie que le schéma est à la tête et synchronisé avec les modèles.

## À lire aussi

- [Graphes et exécutions](/fr/core/graphs/) : les tables `run` et `llm_call` en usage.
- [Le graphe d'analyse](/fr/core/analysis/) : ce qui écrit besoins, demandes et thèmes.
- [Index de connaissance](/fr/core/knowledge/) : la table `knowledge_chunk`.
- [Modèles et fournisseurs](/fr/core/models/) : les embeddings derrière les vecteurs.
