---
title: "Modèles et fournisseurs"
description: "Les deux fournisseurs de modèles, le modèle par graphe, les embeddings calculés en interne et la sortie structurée."
sidebar:
  order: 130
---

Cette page décrit comment René parle aux modèles de langage : les deux fournisseurs, la façon dont un graphe obtient son modèle, l'endroit où les embeddings sont calculés, et comment chaque appel renvoie un objet validé. Elle s'adresse aux développeurs et aux relecteurs techniques. Un seul module de l'API, `api/app/core/llm.py`, parle aux modèles de chat ; le reste du code ne sait jamais quel modèle répond. Une étape demande un objet d'un type donné et reçoit cet objet, validé, avec les mesures de l'appel.

## Deux fournisseurs

| Fournisseur | Ce que c'est | Modèle par défaut |
|---|---|---|
| `local` | Tout serveur compatible OpenAI que nous hébergeons : LM Studio sur un Mac mini dans la démo. Un autre serveur, c'est un changement de `LOCAL_LLM_URL` et `LOCAL_LLM_MODEL` | `google/gemma-4-26b-a4b-qat` |
| `mistral` | L'API cloud de Mistral, derrière le masquage décrit dans [Confidentialité](/fr/core/privacy/) | `mistral-medium-2604`, un id daté épinglé |

`LLM_PROVIDER` fixe le fournisseur par défaut (`local`). La ligne qui compte n'est pas local ou distant mais **un serveur que nous exploitons ou une API cloud** : le serveur auto-hébergé peut changer de machine, et l'API cloud est l'endroit où le texte client échapperait à notre contrôle, c'est donc là que se place le masquage. Un client cloud ne peut pas être construit sans masqueur, et le routeur de René lui donne le masqueur de données personnelles.

Deux périmètres partagent les fournisseurs. Le **produit** (le chat de René, les graphes d'analyse, de priorisation et de stories) tourne sur les modèles listés dans `MISTRAL_MODELS` et sur l'unique modèle du serveur auto-hébergé. Le **labo** (le générateur de retours, l'atelier de questions) peut aussi utiliser les modèles de `MISTRAL_LAB_MODELS`, essayés là et tenus hors du produit ; un travail du produit refuse un modèle du labo et dit pourquoi.

Réglages que la couche encode : la réflexion est désactivée pour les appels structurés (activée, le modèle bouclait à l'intérieur du JSON), la sortie est plafonnée à 2 000 tokens, un serveur injoignable échoue après 3 secondes de connexion au lieu de rester suspendu, et le serveur auto-hébergé reçoit une requête à la fois (`LLM_LOCAL_CONCURRENCY`, 1 par défaut ; la barrière du cloud est à 4 par défaut). Un échec de transport lève une erreur immédiatement, sans nouvel essai caché : l'appelant, ou la PO, décide de la suite.

## Le modèle par graphe

Le passage d'un graphe demande son modèle au routeur une seule fois, au démarrage, et le garde. Le choix, par ordre de priorité :

1. Le choix propre de la PO pour le chat, quand elle en a fait un.
2. Le choix de la console pour ce graphe (une ligne de `model_assignment`).
3. Le défaut de l'environnement, `LLM_PROVIDER`.

Au sein du fournisseur, le modèle suit le même ordre : le modèle de la PO, sinon celui de la console si son fournisseur est celui utilisé, sinon le défaut du fournisseur. Un modèle hors de la liste autorisée du fournisseur est refusé.

La console fixe le modèle des quatre graphes qui appellent un modèle de chat pour René : `analyze`, `prioritize`, `stories` et `assistant`, avec `PUT /console/models/{graph}`. Le choix s'applique au passage suivant ; un passage en cours garde le fournisseur et le modèle avec lesquels il a démarré, enregistrés dans `run.provider` et `run.model`. La requête est refusée (409, avec la raison) pour un graphe dont le modèle ne se choisit pas là, un fournisseur qui ne peut pas tourner maintenant, ou un modèle non autorisé. `GET /console/models` montre aussi le dernier score d'évaluation conservé de chaque graphe par fournisseur et par modèle, pour choisir sur des chiffres. Ne se choisissent pas là : `ingest` (aucun appel au modèle), le générateur de retours et le rédacteur de jeux de questions (Mistral d'abord, hors de René), et les embeddings.

## Le modèle de discussion par navigateur

Le navigateur de la PO retient son propre fournisseur et son propre modèle pour le chat et les envoie avec chaque message (`provider`, `model`). Un modèle vient avec son fournisseur. L'API refuse un choix que le fournisseur ne peut pas servir (409) ou un modèle sans fournisseur (422). Le choix remplace le défaut de `assistant` pour ses conversations seulement.

## Embeddings

Les vecteurs pilotent le regroupement, le rapprochement avec le backlog et chaque recherche par le sens. Un seul modèle, **EmbeddingGemma** (`google/embeddinggemma-300m`, 768 dimensions, multilingue), tourne à l'un de deux endroits, choisi par `EMBEDDINGS_BACKEND` :

| Backend | Où | Notes |
|---|---|---|
| `server` (défaut) | Le serveur de modèles auto-hébergé, par son endpoint `/embeddings`, 32 textes par requête | Par défaut le même serveur que le modèle de chat ; `EMBEDDINGS_URL` pointe vers un autre |
| `local` | Le processus de l'API, avec `fastembed` (ONNX sur CPU) | Un repli choisi délibérément ; ses fichiers viennent une fois de `make embeddings-pull` dans un volume et se chargent uniquement de là |

Les embeddings ne sont **jamais** calculés par une API cloud, quel que soit le fournisseur de chat. Le modèle est asymétrique : il attend un préfixe avant le texte, donc les textes stockés sont vectorisés comme documents et une phrase de recherche comme requête, avec les mêmes chaînes dans les deux environnements d'exécution. Chaque vecteur est de longueur unité, donc le cosinus est utilisé partout.

Les vecteurs des deux environnements sont proches mais non interchangeables. Chaque ligne enregistre l'id du modèle qui a fait son vecteur, un passage refuse d'ajouter des vecteurs à côté de ceux d'un autre environnement, et changer est un recalcul délibéré de tout (`make embeddings-reembed`). Il n'y a aucun repli silencieux d'un environnement vers l'autre.

Quand le serveur de modèles est arrêté, rien ne casse en silence : une analyse enregistre ce qu'elle a lu sans vecteurs et s'arrête avant le regroupement, le passage suivant les vectorise, et les outils de recherche de René indiquent à la PO que la recherche par le sens est indisponible.

## Sortie structurée

Chaque appel du produit demande un objet d'un type Pydantic en mode `json_schema`.

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Chaque appel au modèle est structuré
  accDescr: Un schéma et les messages vont au modèle. Un objet valide qui passe aussi le contrôle de code de l'appelant est le résultat, avec ses tokens et son temps. Un objet invalide, ou que le contrôle de code refuse, obtient exactement un nouvel essai avec l'erreur renvoyée au modèle ; valide alors, il est le résultat ; invalide de nouveau, l'appel échoue avec une erreur explicite et l'appelant décide.
  request[Schéma + messages]
  first[Appel au modèle<br/>mode json_schema]
  check{Valide et passe<br/>le contrôle de code ?}
  retry[Un nouvel essai<br/>l'erreur renvoyée]
  again{Valide maintenant ?}
  result[Résultat<br/>tokens et temps]
  fail[Erreur explicite<br/>l'appelant décide]
  request --> first --> check
  check -- oui --> result
  check -- non --> retry --> again
  again -- oui --> result
  again -- non --> fail
  class request,result,fail src
  class first,retry ext
  class check,again step
```

<figcaption>Un schéma, un nouvel essai avec l'erreur, puis un échec net : jamais du texte libre analysé par une regex.</figcaption>
</figure>

- **Le schéma est le contrat.** Les descriptions de champs sont en français, puisque le modèle les lit ; l'ordre des champs est l'ordre dans lequel le modèle doit réfléchir (pour une lecture, les citations d'abord, puis l'énoncé).
- **Le contrôle de code de l'appelant partage le nouvel essai.** Ce qu'un schéma ne peut pas dire est vérifié par le code contre l'entrée : une citation doit être une copie littérale du texte du client, un chiffre dans une justification doit être un chiffre que le code a calculé. Un refus est renvoyé comme une erreur de schéma.
- **Une exception, délibérée :** le bac à sable de la console diffuse du texte libre, lu par une personne et analysé par aucun code.
- **L'assistant ajoute deux formes d'appel** derrière la même barrière : un tour d'outil, où le modèle choisit un outil par l'appel d'outil natif, et une réponse structurée diffusée, vérifiée par le code avant d'être définitive.
- **Chaque appel est consigné** : les messages tels que le fournisseur les a reçus, la réponse, les tokens et le temps, par passage et par étape (`llm_call`). Les tokens sont ceux que le fournisseur a rapportés, jamais estimés.

## Prompts

Chaque prompt est un fichier Markdown dans `api/app/prompts/`, en français, avec un en-tête de version et un historique des changements dans des commentaires HTML retirés avant l'envoi. Un prompt a une **partie système** (les instructions et le contexte fiable remplis par le code, comme le catalogue des modules de Cadenza) et une **partie utilisateur** (le texte client, toujours délimité). Les valeurs sont remplies en une seule passe : le texte d'un client n'est donc jamais parcouru à la recherche d'espaces réservés. La version accompagne chaque passage d'évaluation, si bien qu'un changement de score peut être relié à un changement de prompt.

## À lire aussi

- [Confidentialité](/fr/core/privacy/) : le masquage devant le fournisseur cloud.
- [Graphes et passages](/fr/core/graphs/) : comment un passage enregistre son fournisseur et son modèle.
- [Index de connaissances](/fr/core/knowledge/) : ce que les embeddings indexent.
- [Qualité et évaluations](/fr/core/quality/) : les scores qui guident le choix d'un modèle.
