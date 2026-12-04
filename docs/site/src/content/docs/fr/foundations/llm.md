---
title: Couche LLM
description: Un modèle local par défaut, un modèle cloud derrière pseudonymisation, un mode rejeu, des sorties toujours structurées.
---

Un seul module de l'API parle aux modèles de langage. Le reste du code ne sait pas quel modèle répond : il demande
un objet d'un type donné et reçoit cet objet, validé, avec les mesures de l'appel.

## Trois fournisseurs, une bascule à chaud

| Fournisseur | Ce que c'est | Modèle |
|---|---|---|
| `local` (par défaut) | **N'importe quel serveur compatible OpenAI que nous hébergeons** : LM Studio sur un Mac mini aujourd'hui ; Ollama, vLLM ou un serveur GPU loué demain, en changeant une URL | `google/gemma-4-26b-a4b-qat` (mélange d'experts, 4 milliards de paramètres actifs) |
| `mistral` | L'API cloud de Mistral, pour comparer local et cloud | `mistral-medium-2604`, identifiant daté et épinglé |
| `replay` | Aucun modèle : les réponses enregistrées lors d'appels précédents sont rejouées | aucun |

- **Bascule à l'exécution**, sans redémarrage (l'écran Réglages s'en servira). Une bascule vers un fournisseur qui ne
  peut pas fonctionner est refusée.
- **Le cloud exige la pseudonymisation**, par construction : le client cloud ne peut pas être créé sans un composant
  qui retire les données personnelles. Ce composant arrive avec le bloc [Confiance](/fr/product/trust/) ; d'ici là, le
  cloud reste verrouillé dans l'application.
- **Le rejeu** est le premier recours si le Mac mini ou le réseau tombe pendant la démo. La clé d'un enregistrement
  est une empreinte du schéma et des messages : un appel enregistré sur un fournisseur se rejoue partout.

## Chaque appel est structuré

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Chaque appel au modèle est structuré
  accDescr: Un schéma Pydantic et les messages partent au modèle en mode json_schema. Un objet valide donne le résultat et ses mesures. Un objet invalide a droit à une seule nouvelle tentative, l'erreur de validation étant renvoyée au modèle ; valide, elle donne le résultat et ses mesures ; de nouveau invalide, une erreur explicite.
  schema[Schéma Pydantic<br/>+ messages]
  model[Appel au modèle<br/>en mode « json_schema »]
  retry[Une seule nouvelle tentative<br/>l'erreur de validation est renvoyée au modèle]
  result[Résultat + mesures]
  error[Erreur explicite]
  schema --> model
  model -- objet valide --> result
  model -- objet invalide --> retry
  retry -- valide --> result
  retry -- invalide --> error
  class schema,result,error src
  class model,retry step
```

<figcaption>Un schéma, un appel, au plus une nouvelle tentative qui montre au modèle sa propre erreur.</figcaption>
</figure>

- Jamais d'analyse de texte libre : le modèle répond dans un schéma, le code valide.
- Une **panne de transport** (serveur injoignable) n'est pas retentée en silence : elle remonte immédiatement, pour
  que l'application ou le PO change de fournisseur.
- Chaque appel renvoie le fournisseur, le modèle, le nombre de tentatives, la durée et les jetons consommés : la base
  de la comparaison local / cloud.
- Les prompts sont des fichiers versionnés, en français pour ce que le PO lira.

## Ce que le spike a appris, et que le code applique

- **Réflexion désactivée** pour les appels structurés : avec la réflexion active, la grammaire JSON faisait boucler
  le modèle local, qui laissait fuiter son raisonnement dans les champs.
- **Plafond de 2 000 jetons** en sortie, contre les boucles dégénérées.
- **Délai de connexion de 3 s** : un serveur injoignable échoue vite au lieu de bloquer.
- **Une requête à la fois** vers le Mac mini, qui ne doit jamais traiter deux requêtes en parallèle.

## Santé

Un point de contrôle interroge chaque fournisseur (liste des modèles servis, sans jamais envoyer de texte client) et
indique le fournisseur actif et le nombre d'enregistrements de rejeu. `make llm-check` lance ce contrôle plus un vrai
appel structuré depuis le conteneur de l'API.

| Mesure (depuis le conteneur) | Résultat |
|---|---|
| Appel structuré réel sur le modèle local | 1,0 s |
| Serveur sur une adresse qui ne répond pas | échec propre, contrôle complet en 7,0 s |
| Port fermé | échec propre en 1,7 s |
| Avant ces réglages (pendant le spike) | trois blocages de 120 s |

## Embeddings : en local, indépendants du modèle de conversation

Les embeddings sont calculés **dans le processus de l'API** (bibliothèque `fastembed`, sur CPU) avec
`google/embeddinggemma-300m` (768 dimensions), choisi sur mesure ([spikes](/fr/foundations/spikes/)). Aucun texte client
n'est envoyé à une API d'embeddings, et changer de modèle de conversation ne demande pas de tout recalculer.

## Pas de LlamaIndex

La recherche se fait en SQL sur Postgres et pgvector, l'orchestration avec LangGraph. Pour quelques centaines de
documents, un second framework ajouterait des concepts sans ajouter de capacité.

## Tests

Les tests tournent **hors ligne**, sur des modèles factices scriptés : nouvelle tentative, erreur de sortie, panne de
transport non retentée, limite de concurrence, enregistrement puis rejeu sans modèle, santé (ok, modèle absent,
injoignable, clé refusée). Un test vérifie aussi qu'aucun autre module n'importe une classe de modèle.
