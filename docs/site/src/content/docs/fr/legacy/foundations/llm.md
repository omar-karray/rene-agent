---
banner:
  content: 'Page historique, gardée le temps de reconstruire la documentation en trois sections : <a href="/fr/core/">Core</a>, <a href="/fr/console/">Console</a> et <a href="/fr/app/">René App</a>.'
pagefind: false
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
  qui retire les données personnelles. Ce composant arrive avec le bloc [Confiance](/fr/legacy/product/trust/) ; d'ici là, le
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

## Embeddings : sur notre serveur de modèles, indépendants du modèle de conversation

René transforme chaque retour et chaque section de l'[index de connaissances](/fr/legacy/product/knowledge/) en un vecteur
de 768 nombres avec **EmbeddingGemma** (`google/embeddinggemma-300m`, multilingue, choisi sur mesure lors des
[spikes](/fr/legacy/foundations/spikes/)). Depuis l'[ADR-055](/fr/core/decisions/), le modèle tourne sur **le serveur de modèles
auto-hébergé**, celui qui sert déjà le modèle de conversation `local` : la même adresse (`LMSTUDIO_URL`), son point
d'accès `/embeddings` compatible OpenAI, et l'identifiant du modèle sur ce serveur en réglage (`EMBEDDINGS_MODEL`).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Où sont calculés les vecteurs de René
  accDescr: Les retours et les sections de connaissances passent par le client d'embeddings de René, qui ajoute la consigne du modèle et envoie 32 textes par requête au serveur de modèles auto-hébergé, où tourne EmbeddingGemma. Chaque vecteur est vérifié à 768 nombres et ramené à une longueur de un avant que Postgres le stocke. Le même modèle dans le processus est un repli choisi par un réglage, jamais automatiquement.
  texts[Retours<br/>sections de connaissances]
  client[Client d'embeddings<br/>consigne ajoutée, 32 par requête]
  server[Serveur de modèles<br/>auto-hébergé<br/>EmbeddingGemma]
  fallback[Même modèle dans le processus<br/>repli, par réglage]
  check[768 nombres<br/>longueur un]
  db[Postgres + pgvector]
  texts --> client
  client --> server --> check
  client -. EMBEDDINGS_BACKEND=local .-> fallback --> check
  check --> db
  class texts,fallback,db src
  class client,check step
  class server ext
```

<figcaption>Un modèle, un serveur par défaut, un format vérifié dans la base.</figcaption>
</figure>

- **Jamais une API cloud.** Même quand la conversation passe par Mistral, les vecteurs sont calculés sur notre
  propre serveur : aucun texte client ne part vers un service d'embeddings dans le cloud.
- **Indépendants du modèle de conversation.** Changer de fournisseur dans les Réglages ne change rien aux vecteurs :
  rien à recalculer.
- **Les mêmes chaînes, quel que soit le moteur.** EmbeddingGemma attend une courte consigne avant le texte, l'une
  pour les textes que René stocke, l'autre pour une question de recherche. René l'ajoute lui-même : tout moteur
  vectorise exactement les mêmes chaînes.
- **Vérifiés avant d'être stockés.** Jusqu'à 32 textes par requête ; chaque vecteur doit avoir 768 nombres (la taille
  de la colonne en base) et est ramené à une longueur de un. Un serveur qui répond une autre taille est refusé : rien
  n'est stocké.
- **Échec rapide et motivé.** 3 s pour se connecter, aucune nouvelle tentative cachée, et l'erreur ne donne jamais
  l'adresse du serveur.

**Quand le serveur est éteint**, chaque partie qui a besoin d'un vecteur fait ce qui surprend le moins :

| Ce qui a besoin d'un vecteur | Serveur éteint |
|---|---|
| L'ingestion | Rien ne change : l'ingestion ne calcule jamais de vecteur |
| L'analyse | Chaque lecture du modèle est enregistrée ; le retour attend son vecteur et le run s'arrête avant le regroupement, en disant pourquoi. L'analyse suivante vectorise d'abord les retours en attente, sans les relire |
| Le rapprochement avec le backlog | Traité comme un Plane injoignable : les demandes sont enregistrées non vérifiées et vérifiées à l'analyse suivante |
| Les recherches de René (retours, wiki, doc) | Une courte note au lieu de résultats, « la recherche par le sens est indisponible : le serveur de modèles ne répond pas » ; la conversation continue |
| La reconstruction de l'index de connaissances | Le run échoue avec la raison ; l'index reste tel quel |
| L'estimation d'une story | L'étape note son échec ; la story arrive quand même à la relecture de la PO |

**Deux moteurs, jamais mélangés.** Le même modèle tourne aussi dans l'API (`fastembed`, sur le processeur), comme
**repli délibéré** : `EMBEDDINGS_BACKEND=local`, jamais choisi tout seul. Des vecteurs de deux moteurs sont proches
mais pas identiques : chaque vecteur de retour note le moteur qui l'a produit. L'analyse refuse d'ajouter des
vecteurs à côté de ceux d'un autre moteur, et `make demo-bake` aussi. Changer, c'est une commande,
`make embeddings-reembed` : chaque vecteur de retour, chaque centre de thème et chaque section de connaissances est
recalculé, puis écrit en une seule transaction ; un serveur qui s'arrête en route ne change donc rien. Avant de se
fier à un changement, `make embeddings-parity` mesure l'écart entre les deux moteurs sur un échantillon fixe du jeu
de données : le cosinus entre leurs vecteurs d'un même texte, et si les plus proches voisins sortent dans le même
ordre.

Les tests utilisent un faux serveur HTTP et un faux modèle par hachage des mots : ni réseau, ni téléchargement de
modèle.

## Pas de LlamaIndex

La recherche se fait en SQL sur Postgres et pgvector, l'orchestration avec LangGraph. Pour quelques centaines de
documents, un second framework ajouterait des concepts sans ajouter de capacité.

## Tests

Les tests tournent **hors ligne**, sur des modèles factices scriptés : nouvelle tentative, erreur de sortie, panne de
transport non retentée, limite de concurrence, enregistrement puis rejeu sans modèle, santé (ok, modèle absent,
injoignable, clé refusée). Un test vérifie aussi qu'aucun autre module n'importe une classe de modèle.
