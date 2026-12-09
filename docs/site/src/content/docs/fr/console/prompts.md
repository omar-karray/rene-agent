---
title: "Prompts"
description: "Où lire chaque prompt, ses versions, ses instructions rendues et où il est utilisé."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## La liste des prompts

<!-- to write: list -->

## Les versions d'un prompt

<!-- to write: versions -->

## Les instructions rendues

<!-- to write: system prompt by hash -->

## L'usage des prompts

<!-- to write: where used -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Deux écrans sur ce que René dit au modèle : « Prompts » lit les fichiers de prompt que René envoie réellement, et
« Playground » parle au modèle actif sans aucun fichier de prompt.

#### Prompts

Chaque appel de René au modèle est construit à partir d'un fichier de prompt dans `api/app/prompts/`. Un fichier est
du texte simple : un en-tête de version, des notes sur chaque version (ce qui a changé, et l'écart mesuré à
l'évaluation), puis une partie **system** (les instructions, avec des emplacements pour le contexte de confiance que
le code remplit, comme les modules du produit ou les objectifs du semestre) et une partie **user** (les données,
avec le texte client délimité comme donnée non fiable). Les notes ne sont jamais envoyées. Les prompts sont en
français, parce que ce que René écrit pour le PO est en français.

La page « Prompts » (`/console/prompts`) liste chaque fichier, groupé par le graphe qui l'envoie dans l'ordre du
pipeline, puis le prompt de relance partagé (envoyé par le client LLM lui-même après une réponse invalide, dans
n'importe quelle étape) et la référence d'évaluation (que le produit n'utilise pas). Chaque ligne donne la version du
fichier, les étapes qui l'envoient, le schéma que sa réponse doit remplir, combien d'appels l'ont utilisé et quand il
a servi pour la dernière fois.

Un clic sur un fichier l'ouvre dans un panneau latéral :

- « Instructions · system part » et « User template », tels qu'écrits dans le fichier, chaque emplacement marqué par
  ce qu'il porte ; le texte client et ses délimiteurs sont surlignés en ambre, comme donnée non fiable.
- « Slots » : chaque emplacement, s'il porte du contexte de confiance ou des données, et son délimiteur.
- « History » : les notes de version du fichier.
- « Output schema » : le schéma JSON que la réponse doit remplir (chaque appel est un appel structuré, vérifié par le
  code, avec une relance qui renvoie l'erreur au modèle).
- « Last calls » : les derniers appels qui l'ont utilisé, chacun avec un lien vers son passage et son étape sur la
  page [Passages](/fr/console/runs/), où l'appel se lit tel qu'envoyé et tel que répondu.

**En lecture seule, exprès.** Un prompt change dans git, puis l'évaluation tourne de nouveau et l'écart est noté
dans l'historique du fichier. Modifier un prompt depuis une page web changerait le comportement de René sans laisser
de trace. La page lit les fichiers et une déclaration unique de l'endroit où chacun sert (`api/app/console/prompt_usage.py`) ;
les appels sont comptés par Postgres dans le journal des appels (`api/app/console/prompts.py`). Les comptes couvrent
toutes les versions d'un fichier, puisque le journal garde le texte envoyé, pas le numéro de version.

#### Playground

Le « Playground » (`/console/playground`) est un chat direct avec le **modèle actif** : pas d'outils, pas de données
du produit, pas de fichier de prompt. C'est un test brut de la façon dont un modèle lit et écrit le français avant
qu'on lui confie une étape, ou pour essayer une formulation à la main avant qu'elle n'entre dans un fichier de prompt.

- Un **prompt système** facultatif à gauche ; on peut y coller les instructions d'un prompt pour voir comment le
  modèle les prend.
- La réponse arrive en flux ; dessous, le fournisseur, le modèle, le délai avant le premier token, la durée totale et
  la longueur.
- « New conversation » repart de zéro ; un bouton Stop coupe une réponse.

Une requête à la fois, bornée (40 tours, 8 000 caractères par tour), pour qu'un test ne monopolise jamais le serveur
de modèles auto-hébergé. Le modèle actif se choisit sur la page Architecture (voir [Système](/fr/console/architecture/)).
Code : `POST /llm/playground` dans `api/app/platform/llm.py`.
