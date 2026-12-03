---
title: Comprendre les retours
description: "Bloc 1 (à venir) : regrouper les retours en thèmes, repérer les tendances, séparer bugs et demandes."
---

:::note[À venir]
Ce bloc n'est pas encore construit. Cette page décrit ce qui est prévu ; elle sera réécrite avec ce qui existe
réellement et les mesures obtenues.
:::

## Ce qui est prévu

1. **Collecte** des trois canaux, idempotente : un retour déjà lu n'est jamais importé deux fois.
2. **Extraction** par le modèle, en sortie structurée : type de retour (bug, demande, ergonomie, question,
   compliment, risque de départ), sentiment, urgence, demandes de fonctionnalité, citation clé.
3. **Embeddings** calculés sur notre machine (aucun texte client envoyé à une API cloud pour cela), puis
   **regroupement en thèmes** déterministe. Le modèle ne fait que **nommer** les thèmes à partir de retours
   représentatifs.
4. **Tendances** calculées par le code : nombre de retours par thème et par semaine, et un **pic** signalé quand la
   hausse dépasse +50 % avec au moins cinq retours.
5. **Rapprochement avec le backlog** : une demande qui existe déjà dans Plane doit être rattachée, pas recréée.
6. Les **bugs** partent vers un tri par sévérité, jamais dans le score RICE.

## Thèmes stables

Un nouveau retour est rattaché aux thèmes existants ; seuls les retours restants sont regroupés à nouveau. Sans cela,
injecter un retour en pleine démo renommerait et réordonnerait tous les thèmes.

## Comment on saura que ça marche

Le jeu de données contient des signaux plantés volontairement ([détail](/fondations/jeu-de-donnees/)). Cible : les
cinq thèmes principaux retrouvés, sur le modèle local comme sur le modèle cloud, avec le pic sur l'export PDF du
Gantt et le bug Android tenu hors du score.
