---
title: Modèles
description: Comment la page Models de la console liste le catalogue des modèles, comment un modèle est vérifié avant qu'un graphe puisse le prendre, comment on ajoute, modifie et retire des modèles, et comment le fichier de modèles transporte le catalogue d'une stack à l'autre.
sidebar:
  order: 170
---

La page Models de la console (`/console/settings/models`) est le catalogue : chaque modèle que René peut recevoir, quel fournisseur le sert, ce qu'il sait faire, s'il a passé sa vérification et quel graphe l'utilise. Le modèle que chaque graphe appelle se choisit sur [Affectations](/fr/console/assignments/) ; où tourne un fournisseur et sa clé sont sur [Fournisseurs](/fr/console/providers/). Un graphe ne peut prendre un modèle que si la vérification du modèle a réussi ce que le graphe demande.

La page a deux sections. "Inference" contient "The models a graph may be given". "Embeddings" contient "The model that turns text into vectors; not chosen per graph".

## Le tableau du catalogue

Des filtres au-dessus du tableau : "Search models", "Provider" ("All providers" ou un seul), "Verification state" ("All states", "Verified", "Not verified", "Failed") et "Clear filters". Une ligne compte les modèles affichés ("<n> of <m> models"). Quand le catalogue est vide, la page dit "No model in the catalog yet. « Add models » lists what a provider serves, or takes the ids you type."

| Colonne | Ce qu'elle montre |
|---|---|
| "Model" | Le libellé du modèle et son identifiant de catalogue, `<fournisseur>/<identifiant servi>`. |
| "Provider" | Le fournisseur qui le sert, et s'il le sert maintenant ("serves it now", "does not serve it", "not read"). |
| "Scope" | "product: René's graphs and the lab", ou "lab: the generators and the bench only". Un modèle de labo est refusé par les graphes produit. |
| "Capabilities" | Les pastilles "tools", "JSON", "vision", "reasoning", ou "none declared" ; sa fenêtre ("ctx <jetons>") et sa sortie maximale ("out <jetons>"), ou "provider defaults". |
| "Verification" | "verified <date>", "never verified", ou "failed" avec les étapes manquées ("missed a tool call"). |
| "Used by" | Les graphes qui lui sont affectés, ou "not assigned". |
| "Actions" | "Verify", "Edit", "Remove", et un lien vers la page du modèle. |

## Vérifier un modèle

"Verify" lance une sonde sur le modèle par le client propre à son fournisseur, de sorte que la porte du fournisseur, le masquage des données personnelles et les particularités du modèle s'appliquent : un appel d'outil, la boucle d'outils en deux tours et une réponse au schéma JSON. Le résultat est enregistré avec sa date. Un modèle ajouté n'est jamais vérifié, et un graphe ne peut pas le prendre tant qu'il n'a pas réussi ce que ce graphe demande (voir [Affectations](/fr/console/assignments/)). L'API répond 409 avec la raison quand le fournisseur ou le modèle ne peut pas tourner maintenant.

## La page d'un modèle

Un clic sur un modèle ouvre sa page ("Models" revient en arrière). Elle montre : "Provider", "Served id", "Capabilities", "Context", "Max output", "Price / M tokens", "Scope", "Enabled", "Quirks", "Parameters" ; "Verification" avec chaque étape ("Tool call", "Tool loop", "JSON schema") marquée "passed" ou "failed" ; "Used by", ou "No graph is assigned to it." ; et un lien vers "Assignments". Une fenêtre est "from the provider" ou "set by you" ; une fenêtre posée par la PO n'est jamais changée par un test.

## Modifier et retirer

"Edit" ouvre "Edit <id>" : "Name", "Context", "Max output" (en jetons), "Capabilities", "Quirks", "Price in" et "Price out" (par million de jetons) avec une "Currency" (trois lettres majuscules), "Scope", "Parameters" (un objet JSON envoyé avec chaque appel) et "Enabled". Écrit : `PATCH /console/llm/models/{id}`. Vider la fenêtre la fait relire au prochain "Test" du fournisseur.

"Remove" demande "Remove <id>?" et sort le modèle du catalogue. L'API répond 409 tant qu'un graphe lui est affecté, et pour un modèle que `.env` liste pour un fournisseur d'environnement : on le désactive plutôt.

## Add models

"Add models" ouvre une seule boîte, depuis la page ou depuis la carte d'un fournisseur. Un modèle ajouté n'est jamais vérifié.

- "From the provider" : les modèles que le fournisseur sert maintenant (lus sur son `/models`), avec recherche ("Search served models"), ceux déjà dans le catalogue marqués, "Select all new (<n>)", et la fenêtre que le fournisseur annonce pour chacun. Un fournisseur qui ne peut pas lister ses modèles dit "It cannot list its models now (<raison>): type their ids instead."
- "Type it" : "Model ids", un par ligne, tels que le fournisseur les sert.
- "Scope" : produit ou labo. 50 au plus à la fois ("At most 50 at a time").

Chaque modèle arrive avec les particularités connues de sa famille. Écrit : `POST /console/llm/models`.

## Le fichier de modèles

"Model file" transporte tout le catalogue en YAML d'une stack à l'autre. Il ne contient jamais de clé.

- "Export model file" télécharge `models.yaml` : les fournisseurs et les modèles.
- "Import a model file" prend un fichier ou du YAML collé, 256 ko au plus (l'API en refuse un plus gros). "Import file" ajoute et met à jour, ne supprime jamais ; les fournisseurs déclarés dans `.env` gardent leur définition de `.env`. Le résultat compte "Providers added", "Providers updated", "Providers kept as in .env", "Models added" et "Models updated" ; "Nothing to change: the catalog already holds this file." quand il correspond.

Les écritures de la page (vérifier, modifier, retirer, ajouter, importer) sont celles d'un administrateur ; un relecteur peut lire le catalogue et exporter le fichier de modèles, et voit les boutons d'écriture grisés ("Read-only: an admin changes this"). Les lectures sont `GET /console/llm/models`, `GET /console/llm/models/{id}` et `GET /console/llm/model-file`.

Source : `web/app/console/settings/models/`, `web/components/kit/console/models.tsx`, `web/components/kit/console/model-detail.tsx`, `web/components/kit/console/model-editor.tsx`, `web/components/kit/console/add-models.tsx`, `web/components/kit/console/model-file.tsx`, `web/components/kit/console/words.ts` (`MODELS`, `ADD_MODELS`, `MODEL_EDITOR`, `MODEL_FILE`, `MODEL_DETAIL`), `api/app/kit/console/routes.py`
