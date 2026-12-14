---
title: "Modèles et fournisseurs"
description: "Les deux fournisseurs de modèles, le modèle par graphe, les embeddings calculés en interne et la sortie structurée."
sidebar:
  order: 130
---

Cette page décrit comment René parle aux modèles de langage : les fournisseurs et le catalogue de modèles, la façon dont un graphe obtient son modèle, l'endroit où les embeddings sont calculés, et comment chaque appel renvoie un objet validé. Elle s'adresse aux développeurs et aux relecteurs techniques. Un seul paquet de l'API, `api/app/core/llm/`, parle aux modèles de chat, et seuls ses `adapters/` importent une classe de modèle de chat ; le reste du code ne sait jamais quel modèle répond. Une étape demande un objet d'un type donné et reçoit cet objet, validé, avec les mesures de l'appel.

## Fournisseurs

Un **fournisseur** est une donnée, pas du code : une ligne du catalogue avec un protocole, une URL de base, une concurrence, une classe de confidentialité et, pour une API cloud, une clé scellée. Le code qui parle aux modèles est un paquet, `api/app/core/llm/` :

| Module | Rôle |
|---|---|
| `config` | La configuration d'un fournisseur et les lecteurs de `.env` |
| `adapters/` | Un constructeur de modèle de chat par **protocole** (`openai_compatible`, `mistral`) : les seuls modules qui importent une classe de modèle de chat |
| `calls` | Ce qu'un appel prend et renvoie : réponses structurées, tours d'outils, événements de flux, tokens |
| `client` | Les appels d'un fournisseur derrière sa barrière de concurrence ; un fournisseur tiers y est masqué |
| `quirks/` | Ce qu'un modèle fait que son protocole n'attend pas, défait par le code |
| `health`, `check`, `errors` | La sonde de vivacité du fournisseur (aucun texte client envoyé), `make llm-check`, les échecs |
| `router` | Les fournisseurs du processus, et le fournisseur et le modèle sur lesquels tourne chaque graphe |

Un fournisseur nomme son protocole, jamais son produit : un serveur qui parle un protocole connu est de la configuration, pas du code.

**Les deux fournisseurs de l'environnement**, `local` et `mistral`, sont importés une fois dans le catalogue et sont en lecture seule dans la console (ils se modifient dans `.env`).

| Fournisseur | Ce que c'est | Modèle par défaut |
|---|---|---|
| `local` | Tout serveur compatible OpenAI que nous hébergeons. Un autre serveur, c'est un changement de `LOCAL_LLM_URL` et `LOCAL_LLM_MODEL` (l'identifiant du modèle est laissé vide dans `.env.example` : il nomme le modèle que le serveur charge) | celui du serveur |
| `mistral` | L'API cloud de Mistral, derrière le masquage décrit dans [Confidentialité](/fr/core/privacy/) | un id daté épinglé |

**Les fournisseurs ajoutés dans la console.** Un administrateur ajoute un fournisseur avec son protocole, son URL de base et, s'il en faut une, sa clé. Un nouveau fournisseur est **tiers** sauf si un administrateur confirme qu'il est auto-hébergé, et chaque appel à un fournisseur tiers est masqué (règle stricte 12, selon la classe et jamais selon le nom). Le client cloud ne peut pas être construit sans masqueur. C'est la classe de confidentialité qui décide : le serveur auto-hébergé peut changer de machine, et une API cloud est l'endroit où le texte client échapperait à notre contrôle. Une clé est scellée en AES-GCM sous la clé maître `SECRETS_KEY`, liée à son fournisseur, en écriture seule (aucune route ne la renvoie) ; `make secrets-rotate` re-scelle chaque clé sous une nouvelle clé maître. Voir les pages de la console ([Fournisseurs](/fr/console/providers/), [Modèles](/fr/console/models/), [Affectations](/fr/console/assignments/)).

**Le catalogue et sa vérification.** Chaque modèle d'un fournisseur est une ligne du catalogue : son id servi, sa fenêtre de contexte, son plafond de sortie, ses capacités et ses particularités. Un modèle est **vérifié** par une sonde de ce qu'un graphe exige de lui : appels d'outils et JSON structuré pour l'assistant, JSON structuré pour les autres (`GET /console/llm/needs` liste les besoins, `POST /console/llm/models/{id}/verify` lance la sonde). Un modèle dont la dernière vérification n'a pas passé les besoins d'un graphe ne peut pas lui être affecté : la requête répond 409 avec la raison, et le sélecteur le grise.

Les **particularités** (quirks) sont ce qu'un modèle fait que son protocole n'attend pas, chacune défaite par un module et activée par modèle : `strip_thought` (retirer du flux le raisonnement visible d'un modèle) et `recover_tool_calls` (reconstruire un appel d'outil qu'un modèle a écrit en texte). Un modèle reçoit celles connues de sa famille en entrant dans le catalogue, et la console les modifie.

Deux périmètres partagent les fournisseurs. Le **produit** (le chat de René, les graphes d'analyse, de priorisation et de stories) tourne sur les modèles du catalogue marqués pour lui. Le **labo** (le générateur de retours, l'atelier de questions) peut aussi utiliser des modèles tenus hors du produit ; un travail du produit refuse un modèle du labo et dit pourquoi. Les deux générateurs, le générateur de retours et le rédacteur de jeux de questions, se choisissent dans la console et ne tournent que sur un fournisseur cloud, derrière le masquage et, pour le générateur de données, la garde du canon.

Réglages que la couche encode : la réflexion est désactivée pour les appels structurés (activée, le modèle bouclait à l'intérieur du JSON), la sortie est plafonnée à 2 000 tokens, un serveur injoignable échoue après 3 secondes de connexion au lieu de rester suspendu, et un fournisseur reçoit autant de requêtes à la fois que sa concurrence (1 par défaut pour le serveur auto-hébergé). Un échec de transport lève une erreur immédiatement, sans nouvel essai caché : l'appelant, ou la PO, décide de la suite. Les ids et fenêtres de contexte de modèles montrés dans la console sont des exemples de ce qu'un serveur sert ; aucun n'est une exigence.

## Le modèle par graphe

Le passage d'un graphe demande son modèle au routeur une seule fois, au démarrage, et le garde. Le choix, par ordre de priorité :

1. Le choix propre de la PO pour le chat, quand elle en a fait un.
2. L'affectation de la console pour ce graphe : une ligne de `model_assignment` qui nomme un fournisseur et un modèle du catalogue.
3. Le défaut de l'environnement, `LLM_PROVIDER`.

La console affecte le modèle des graphes qui appellent un modèle de chat : `analyze`, `prioritize`, `stories` et `assistant`, avec `PUT /console/models/{graph}`, ainsi que les deux générateurs. Le choix s'applique au passage suivant ; un passage en cours garde le fournisseur et le modèle avec lesquels il a démarré, enregistrés dans `run.provider` et `run.model`. La requête est refusée (409, avec la raison) pour un graphe dont le modèle ne se choisit pas là, un fournisseur qui ne peut pas tourner maintenant, un modèle absent du catalogue ou dont la vérification a échoué aux besoins du graphe. `GET /console/models` montre aussi le dernier score d'évaluation conservé de chaque graphe par fournisseur et par modèle, pour choisir sur des chiffres.

Certains graphes n'ont pas d'affectation propre. Les **fiches de bug** tournent sur le modèle choisi pour `stories`, et l'**analyse guidée** sur celui choisi pour `analyze`. Ne se choisissent pas là : `ingest` (aucun appel au modèle) et les embeddings.

La **fenêtre de contexte** d'un modèle, tirée du catalogue, alimente le budget de l'assistant : la place de chaque appel est la fenêtre moins le plafond de sortie et une marge ([Le graphe de l'assistant](/fr/core/assistant/#budget)).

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
