---
title: Modèles
description: Comment choisir, dans la console, le fournisseur et le modèle que chaque graphe appelle, ce qu'est le modèle du labo, et quand un changement s'applique.
sidebar:
  order: 170
---

La page Models de la console (`/console/settings/models`) choisit le modèle de chat que chaque graphe appelle. Un graphe est l'un des pipelines de René (un run LangGraph). La page s'ouvre depuis le menu Settings ; `/console/settings` y redirige. Un fournisseur est un endroit où tournent des modèles : le serveur de modèles auto-hébergé compatible OpenAI ou l'API Mistral (voir [Fournisseurs](/fr/console/providers/)).

<!-- screen: console-models.png -->

Le titre de la page est "Models". Son texte indique "Which model each graph calls. A change applies to the graph's next run; a run in progress keeps its model. Embeddings are not chosen here: they stay on the self-hosted server or in process." Un lien "Providers" mène à la page Providers, qui montre où tourne chaque fournisseur, ses clés et un test de connexion.

La page appelle `GET /console/models` (rafraîchi toutes les 30 secondes), `GET /health/llm` (toutes les 30 secondes) et `GET /console/runs` pour le dernier run de chaque graphe. Elle n'écrit que par le sélecteur de modèle.

## Modèle par graphe

La page liste quatre graphes, dans l'ordre du pipeline. Chaque ligne porte le nom du graphe et son identifiant technique à gauche, et sa pastille de modèle à droite.

| Ligne | Identifiant | Ce que fait le graphe |
|---|---|---|
| "Analysis" | `analyze` | Lit chaque retour, regroupe les thèmes et écrit les demandes de fonctionnalité. |
| "Prioritization" | `prioritize` | Évalue l'impact de chaque demande ; le code la note et la classe. |
| "Stories" | `stories` | Rédige une user story avec ses critères d'acceptation, puis l'estime. |
| "Chat" | `assistant` | Les réponses de René dans l'application : la valeur par défaut, que le choix de la PO remplace. |

Sous la pastille du graphe, la ligne montre :

- "default (env: `<fournisseur>` · `<modèle>`)" quand aucun modèle n'est choisi ici et que le graphe suit la valeur par défaut de l'environnement ;
- les derniers scores d'évaluation du graphe par fournisseur et par modèle, par exemple `<métrique> · <fournisseur> 95.0 %` ou "not measured". Un score nomme son modèle quand le fournisseur en liste plusieurs. Survoler un score montre le modèle, la taille d'échantillon, la date, la version du prompt et le fichier d'évaluation. Les scores viennent d'exécutions d'évaluation conservées ; la page n'en calcule aucun. Un graphe qu'aucune évaluation ne couvre n'affiche aucun score ;
- "Last run RUN-<n>: `<fournisseur>` · `<modèle>`" quand un run du graphe figure parmi les 50 derniers runs.

### La pastille de modèle et son menu

La pastille indique `<libellé du fournisseur> · <nom court du modèle>` (ou "not configured") et est violette, la couleur des marques de modèle. Une petite étiquette à côté indique "default" ou "set here". Cliquer la pastille ouvre un menu intitulé "Model of `<graphe>`" :

| Entrée du menu | Signification |
|---|---|
| "Environment default (`<fournisseur>`)" avec la note "LLM_PROVIDER in .env" | Supprime le choix fait ici : le graphe suit le fournisseur par défaut de l'environnement. |
| un titre de fournisseur, puis une entrée par modèle autorisé | Choisit ce fournisseur et ce modèle. L'entrée marquée "default model (.env)" est le modèle par défaut configuré du fournisseur ; la choisir ne stocke aucun modèle explicite. |

Un fournisseur qui ne peut pas tourner maintenant (par exemple Mistral sans sa clé) est affiché avec sa raison sous le titre, et ses entrées sont désactivées. Le menu se termine par le texte "Applies to the next run; a run in progress keeps its model. Every Mistral model goes through the PII masking." Pour le graphe de chat, il ajoute "The PO's own choice in the app overrides this default for them."

Writes: le choix est enregistré comme affectation de modèle du graphe (`PUT /console/models/{graph}`) et consigné comme événement « settings changed » dans le flux d'activité. L'API répond 409 avec la raison pour un graphe dont le modèle n'est pas choisi ici, un fournisseur qui ne peut pas tourner maintenant, un modèle qui n'est pas l'un des modèles autorisés du fournisseur, ou un modèle donné sans son fournisseur. La raison s'affiche sous la pastille.

Sur un déploiement avec connexion, seul un administrateur peut changer le modèle d'un graphe ; un relecteur voit les choix grisés ("Admins only: this account is read-only"). Voir [Comptes en lecture seule](/fr/console/#comptes-en-lecture-seule).

Le bloc des fournisseurs en haut de la page indique la valeur par défaut de l'environnement ("Environment default: `<fournisseur>` · `<modèle>` (LLM_PROVIDER)") et, pour chaque fournisseur, un point d'état, son libellé, ses modèles autorisés ("no model" quand il n'y en a pas), sa santé ("ok", "unreachable", "misconfigured" ou "model missing", avec la latence en millisecondes) et la raison quand il ne peut pas être choisi.

## Le modèle du labo

Le labo est l'ensemble des outils de développement : le générateur de jeu de données, le générateur de jeux de questions et l'atelier de l'assistant. Un travail du labo peut utiliser les modèles Mistral listés dans `MISTRAL_LAB_MODELS` en plus des modèles du produit (`MISTRAL_MODELS`). Les graphes du produit, le chat de René et les graphes d'analyse, de priorisation et de stories, refusent un modèle du labo et disent pourquoi : le message indique "`<modèle>` is a lab model (MISTRAL_LAB_MODELS): the generators and the question workbench may use it, not René's chat nor the analysis, prioritization and story graphs."

Les choix de modèle du labo ne se font pas sur cette page :

- Le générateur de jeu de données écrit avec le modèle cloud Mistral et affiche son nom dans la pastille "writes with". Son modèle se choisit sur cette page, dans la ligne « Dataset generator » (`seedgen`) : Mistral uniquement, avec les modèles du labo à côté de ceux du produit, pour qu'un modèle moins coûteux (small) écrive les lots de la console et le « Recevoir un retour client » de Flux. Sans choix : le modèle Mistral par défaut ; un modèle choisi qui sort des listes y revient.
- Le générateur de jeux de questions écrit avec Mistral quand sa clé est définie, et avec le fournisseur actif sinon. Son modèle Mistral se choisit aussi sur cette page, dans la ligne « Question generator » (`questiongen`), parmi les mêmes modèles.
- L'atelier choisit le modèle de chaque chat de René dans l'en-tête du chat. Son menu liste les modèles du produit et les modèles du labo des deux fournisseurs.

La page Providers montre les "Product models" et les "Lab models" de chaque fournisseur.

## Comment un changement de modèle s'applique

Un changement s'applique au prochain run du graphe. Un run en cours garde le fournisseur et le modèle avec lesquels il a démarré : chaque run enregistre son fournisseur et son modèle, que la ligne "Last run" et l'onglet Runs montrent. Le routeur lit l'affectation d'un graphe au démarrage du run de ce graphe, donc aucun redémarrage n'est nécessaire.

L'ordre de priorité est : le choix de modèle de la PO dans le chat de l'application, puis le modèle affecté ici au graphe, puis la valeur par défaut de l'environnement (`LLM_PROVIDER`). Le choix de la PO ne vaut que pour le chat de René et remplace la ligne "Chat" pour cette PO.

Deux éléments sont fixes et jamais choisis sur cette page : les embeddings (calculés en processus ou sur le serveur auto-hébergé, jamais par une API cloud) et le graphe d'ingestion, qui ne fait aucun appel de modèle. Chaque appel Mistral passe par le masquage des données personnelles, quel que soit le modèle Mistral qui répond.

Source: `web/app/console/settings/page.tsx`, `web/app/console/settings/models/models-settings.tsx`, `web/app/console/_components/model-picker.tsx`, `api/app/console/models.py`, `api/app/console/assignments.py`
