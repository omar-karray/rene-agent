---
title: "Données"
description: "La base de données, ses tables et clés principales, les backends de stockage et les migrations."
sidebar:
  order: 110
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Base de données et extensions

<!-- to write: engine -->

## Tables principales

<!-- to write: table -->

## Clés et poignées

<!-- to write: use placeholders such as FB-<n> -->

## Stockage

<!-- to write: s3 and local -->

## Migrations

<!-- to write: how -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René garde tout dans **une seule base Postgres 16 avec pgvector** : les retours et ce que René en tire, les vecteurs,
l'historique des passages, et l'état des graphes en pause pour le PO. À quelques milliers de lignes, une base
vectorielle séparée serait disproportionnée ([ADR-007](/fr/core/#les-données)). Le schéma est géré par
Alembic (14 migrations à ce jour, dans `api/app/db/migrations/`) ; les tables de checkpoint de LangGraph sont
versionnées par LangGraph lui-même. Les fichiers vivent à part, dans un stockage compatible S3.

#### La chaîne de preuves

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: D'un retour à une story
  accDescr: Un compte client envoie des retours. La lecture transforme un retour en 0 à 6 besoins, chacun avec ses citations mot pour mot. Un besoin appuie une demande ; la table des preuves, tirée des besoins, relie chaque demande aux retours qui la justifient, avec une citation. Les demandes sont regroupées en thèmes. Un score appartient à une demande, de même qu'une story, qui devient un work item Plane une fois validée par le PO.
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
  story -- validée --> plane
  class account,feedback,need,request,evidence,theme,score,story src
  class plane ext
```

<figcaption>Chaque objet dérivé renvoie, par des clés étrangères, aux retours qui le justifient.</figcaption>
</figure>

| Table | Contient |
|---|---|
| `account` | Les entreprises clientes de Cadenza : segment, offre, MRR, sièges, le domaine e-mail sur lequel la collecte les reconnaît |
| `feedback` | Un message client : canal, identifiant de source, compte, texte, date de réception ; puis ce que la lecture en a tiré, son vecteur et le modèle qui l'a calculé |
| `feedback_need` | Un besoin lu dans un retour : type, énoncé, citations mot pour mot, module, vecteur, la demande qu'il appuie, le passage qui l'a lu |
| `request` | Une demande client (« Demande ») : titre, description, type, thème, rapprochement avec le backlog |
| `evidence` | Pourquoi une demande existe : une ligne par retour qui l'appuie, avec la citation montrée au PO |
| `theme`, `feedback_theme` | Les thèmes et leurs membres |
| `score` | Une notation d'une demande : les facteurs calculés par le code, le jugement du modèle, les corrections du PO en lignes à part |
| `story` | Une user story, son verdict INVEST, son estimation, son statut, son identifiant Plane et le fil LangGraph où elle attend |
| `run`, `llm_call` | Chaque passage de graphe, avec ses statistiques, et chaque appel au modèle qu'il a fait |
| `chat_thread` | Les conversations du PO avec René, telles que l'historique les liste |
| `knowledge_chunk` | Les sections des deux sites publics, pour la recherche (plus bas) |

**L'intégrité vit dans le schéma.** Un retour est unique par `(channel, source_ref)` : la collecte ne crée jamais de
doublon. Les preuves et l'appartenance aux thèmes sont des clés étrangères : une preuve ne peut pas pointer dans le
vide (règle stricte 5). Les vocabulaires fermés sont des colonnes texte avec des contraintes CHECK : une nouvelle
valeur, c'est une simple migration. Les vecteurs sont des `vector(768)`, la dimension du modèle d'embeddings, avec des
index HNSW en cosinus. En v2, `evidence` est tirée des besoins : un retour à deux besoins peut appuyer deux demandes,
mais une demande compte chaque retour une seule fois, si bien que la Reach ne compte jamais un message deux fois.

**Les thèmes gardent leur identité.** Un thème, c'est son identifiant de ligne. Un nouveau retour rejoint le thème
existant où la règle de regroupement l'aurait placé, et seul le reste est regroupé à neuf : identifiants, noms et liens
survivent aux nouvelles données ([ADR-022](/fr/core/#les-données),
[ADR-041](/fr/core/#les-données)).

**Les données dérivées sont jetables.** Les retours sont l'entrée fixe ; tout ce que René en tire peut être effacé et
reconstruit, à mesure qu'on essaie modèles et prompts. La « Reset analysis » de la console le fait, work items Plane
de René compris, comme un outil d'opérateur hors du produit ([ADR-049](/fr/core/#la-confiance-et-la-démo)).

#### Les passages, et s'ils sont vivants

Chaque passage de graphe ouvre une ligne `run` et la ferme avec ses statistiques. Son début et sa fin viennent de
l'horloge de Postgres : c'est le journal de ce qui s'est vraiment passé. La logique temporelle du produit (les deux
dernières semaines, un thème en hausse) lit une autre horloge, l'horloge de démo `DEMO_NOW`, figée pour que la démo
calcule les mêmes résultats quel que soit le jour ([ADR-022](/fr/core/#les-données)).

**Un passage est vivant tant que son processus tient un verrou consultatif de Postgres**
([ADR-056](/fr/core/#la-confiance-et-la-démo)). La ligne du passage et le verrou sont créés dans une même
transaction, sur une connexion propre au passage. Quoi qui arrête le processus (un redémarrage, un plantage, un
`kill`), Postgres ferme la connexion et libère le verrou aussitôt. Les passages morts sont alors clos comme
interrompus, en gardant ce qu'ils contenaient ; l'API le fait au démarrage et avant de lister les passages ouverts.
Les commandes qui réécrivent les données dérivées (une remise à zéro, un recalcul des vecteurs, une restauration de la
démo) refusent de tourner à côté d'un passage vivant.

*Pourquoi :* l'ancienne règle comptait comme en cours tout passage inachevé de moins d'une heure. Un passage tué par un
redémarrage bloquait toutes les commandes protégées jusqu'à une heure, et un vrai passage de plus d'une heure semblait
planté. Une ligne ne peut pas savoir si son processus vit ; Postgres, si.

#### Les fichiers : le stockage objet

Un bucket, trois préfixes : `drops/` (les retours in-app, le quatrième canal), `raw/` (une copie de chaque contenu
collecté, gardée comme preuve, au mieux) et `exports/` (la copie Markdown de chaque story validée). Deux moteurs
derrière une petite interface asynchrone : `s3` (le silo auto-hébergé aujourd'hui ; Cloudflare R2 n'est qu'un autre
point d'accès et d'autres clés) et `local` (un dossier, pour les tests hors ligne et comme repli), interchangeables à
l'exécution. Les fichiers de Plane vivent dans un autre bucket du même silo, auquel René ne touche jamais
([ADR-023](/fr/core/#le-stockage)).

#### L'index de connaissances

René peut chercher dans le wiki de Cadenza et dans ce site de documentation
([ADR-052](/fr/core/#les-données)).

- **Seulement des pages publiques.** Exactement deux dossiers sont indexés, tous deux publiés : les pages du wiki et
  celles de ce site, en anglais et en français. Les documents internes du projet, le jeu de données et les prompts ne
  le sont jamais ; un test prouve qu'ils sont hors d'atteinte.
- **Des sections.** Les pages sont coupées à leurs titres `##` (les longues sections à `###`, puis par paragraphe) ;
  le journal des décisions, à raison d'un morceau par ADR. Chaque morceau renvoie à son titre sur le site public.
- **Tenu à jour par empreinte.** Une section dont le texte a changé reçoit un nouveau vecteur, une section seulement
  déplacée est réécrite sans nouveau vecteur, une section disparue est supprimée, en une seule transaction. L'index se
  met à jour au démarrage de l'API quand ses sources ont bougé.
- **Une recherche par le sens.** Une source et une langue par recherche. Le cosinus seul est le réglage par défaut,
  parce qu'il a été mesuré le meilleur sur les requêtes de référence : un rappel@5 de 100 % pour le cosinus contre 95 %
  pour un hybride avec le plein texte (2026-12-07 ; voir [Tests et évaluations](/fr/core/quality/)).

#### L'état de démo

`make demo-bake` fige la stack en marche comme état de démo de référence : les deux bases (celle de René et celle de
Plane), Mailpit, le stockage et `DEMO_NOW`. `make demo-reset` le restaure, et refuse si un passage est en cours ou si
les images ou l'horloge diffèrent de celles du figeage ([ADR-017](/fr/core/#la-confiance-et-la-démo)). Tout
ce qu'on ajoute à René et qui garde un état doit être couvert par les deux (règle stricte 13).
