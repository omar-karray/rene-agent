---
title: "Modèles et fournisseurs"
description: "Les deux fournisseurs de modèles, le modèle par graphe, les embeddings calculés en interne et la sortie structurée."
sidebar:
  order: 130
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer, reviewer) -->

## Deux fournisseurs

<!-- to write: self-hosted and cloud API -->

## Le modèle par graphe

<!-- to write: setting -->

## Le modèle de discussion par navigateur

<!-- to write: setting -->

## Embeddings

<!-- to write: in-house, never a cloud API -->

## Sortie structurée

<!-- to write: validation and retry -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Un seul module de l'API parle aux modèles de langage : `app/core/llm.py`. Le reste du code ne sait jamais quel modèle
répond. Une étape demande un objet d'un type donné et reçoit cet objet, validé, avec les mesures de l'appel
([ADR-024](/fr/core/#les-modèles-de-langage)).

#### Un fournisseur à la fois, interchangeable

| Fournisseur | Ce que c'est | Aujourd'hui |
|---|---|---|
| `local` (par défaut) | **N'importe quel serveur compatible OpenAI que nous hébergeons.** Aujourd'hui LM Studio sur un Mac mini dédié ; demain Ollama, vLLM ou un serveur GPU loué, en changeant une URL et un identifiant de modèle | `google/gemma-4-26b-a4b-qat`, le modèle qu'enregistrent les évaluations |
| `mistral` | L'API cloud de Mistral | `mistral-medium-2604`, un identifiant daté et épinglé ; **verrouillé pour René** (plus bas) |
| `replay` | Aucun modèle : les réponses enregistrées lors d'appels précédents, retrouvées par schéma et messages | Mis de côté avec le fournisseur cloud pour l'instant ([ADR-043](/fr/core/#la-confiance-et-la-démo)) |

Le fournisseur se change à l'exécution, sans redémarrage. Un changement vers un fournisseur qui ne peut pas
fonctionner est refusé (HTTP 409). La frontière qui compte n'est pas « local ou distant » mais **un serveur que nous
faisons tourner contre une API cloud** : le serveur auto-hébergé peut changer de machine ; l'API cloud est l'endroit
où le texte client sortirait de notre contrôle, c'est donc là qu'est le verrou
([ADR-004](/fr/core/#les-modèles-de-langage), [ADR-019](/fr/core/#les-modèles-de-langage)).

Des réglages appris pendant l'essai du modèle sont inscrits dans la couche : le mode « réflexion » coupé pour les
appels structurés (activé, le modèle tournait en boucle dans le JSON), un plafond de 2 000 jetons en sortie, 3 s pour
se connecter afin qu'un serveur injoignable échoue vite, et une seule requête à la fois vers le serveur auto-hébergé.
Une panne de transport lève une erreur tout de suite, sans nouvelle tentative cachée : c'est l'appelant, ou le PO,
qui décide de la suite.

#### Chaque appel est structuré

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Chaque appel au modèle est structuré
  accDescr: Un schéma Pydantic et les messages partent au modèle en mode json_schema. Un objet valide qui passe aussi la vérification du code de l'appelant est le résultat, avec ses jetons et son temps. Un objet invalide, ou refusé par la vérification du code, a droit à une seule nouvelle tentative, l'erreur étant renvoyée au modèle ; valide, il est le résultat ; de nouveau invalide, l'appel échoue avec une erreur explicite et l'appelant décide.
  request[Schéma + messages]
  first[Appel au modèle<br/>mode json_schema]
  check{Valide et accepté<br/>par la vérification du code ?}
  retry[Une nouvelle tentative<br/>l'erreur renvoyée]
  again{Valide cette fois ?}
  result[Résultat<br/>+ jetons et temps]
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

<figcaption>Un schéma, une nouvelle tentative avec l'erreur, puis un échec net : jamais de texte libre analysé par une regex.</figcaption>
</figure>

- **Le schéma est le contrat.** Les descriptions des champs sont en français, puisque le modèle les lit ; l'ordre des
  champs est l'ordre dans lequel le modèle doit réfléchir (pour une lecture : les citations d'abord, puis l'énoncé).
- **La vérification du code de l'appelant partage la nouvelle tentative.** Ce qu'un schéma ne sait pas dire est vérifié
  par le code contre l'entrée : une citation doit être une copie mot pour mot du texte du client, un chiffre dans une
  justification doit être un chiffre calculé par le code. Un refus est renvoyé comme une erreur de schéma.
- **Une exception, voulue :** le bac à sable de la console développeur diffuse du texte libre, lu par une personne et
  analysé par aucun code ([ADR-026](/fr/core/#les-modèles-de-langage)).
- **L'assistant ajoute deux formes d'appel** derrière la même porte : un tour d'outil, où le modèle choisit un outil par
  l'appel d'outils natif, et une réponse structurée diffusée en continu, vérifiée par le code avant d'être définitive
  ([ADR-045](/fr/core/#lagent)).
- **Chaque appel est journalisé** : les messages tels que le fournisseur les a reçus, la réponse, les jetons et le temps,
  par passage et par étape (`llm_call`). La console lit ce journal ; il ne quitte jamais la machine.

#### Les prompts sont des fichiers

Chaque prompt est un fichier Markdown dans `api/app/prompts/`, en français, avec un en-tête de version et un historique
en commentaires HTML retirés avant l'envoi. Un prompt a une **partie système** (les instructions et le contexte de
confiance rempli par le code, comme le catalogue des modules de Cadenza) et une **partie utilisateur** (le texte client,
toujours délimité). Les valeurs sont remplies en une seule passe : le texte d'un client n'est jamais parcouru à la
recherche de champs à remplir.

La version accompagne chaque passage d'évaluation : un écart dans les chiffres se rattache à un changement de prompt.
Le dépôt compte 19 fichiers de prompt aujourd'hui ; par exemple `read_feedback` (version 4 : un retour lu en ses
besoins), `assess_impact`, `propose_moscow`, `explain_ranks`, `draft_story`, `invest_critic`, `estimate_story`, et ceux
de l'assistant, `assistant_system` et `assistant_answer`.

#### Les embeddings

Les vecteurs servent au regroupement, au rapprochement avec le backlog et à toute recherche par le sens. Un seul
modèle, **EmbeddingGemma** (`google/embeddinggemma-300m`, 768 dimensions, multilingue), choisi pendant l'essai des
modèles pour la meilleure pureté des thèmes au plus proche voisin sur le jeu de données français
([ADR-020](/fr/core/#les-modèles-de-langage)).

- **Où il tourne** ([ADR-055](/fr/core/#les-modèles-de-langage)) : par défaut sur le même serveur de modèles
  auto-hébergé que le modèle de conversation, par son point d'accès `/embeddings`, 32 textes par requête. Le repli,
  choisi exprès par un réglage, est le même modèle dans le processus de l'API (`fastembed`, ONNX sur CPU). Jamais une
  API d'embeddings cloud, quel que soit le fournisseur de conversation.
- **Jamais mélangés.** Les vecteurs des deux moteurs ne sont pas interchangeables : mesuré le 2026-12-07, le cosinus
  entre les vecteurs d'un même texte calculés par les deux moteurs est d'environ 0. Chaque ligne garde l'identifiant du
  modèle qui a fait son vecteur, un passage refuse d'ajouter des vecteurs à côté de ceux d'un autre moteur, et changer
  de moteur, c'est un recalcul délibéré de tout (`make embeddings-reembed`). Sur le serveur de modèles, ce recalcul a
  pris 41,6 s pour 539 retours, 36 centroïdes de thèmes et 918 sections de documentation ; la première construction
  dans le processus des 827 sections indexées alors avait pris 17 min 31 s.
- **Quand le serveur est éteint**, rien ne casse en silence : l'analyse enregistre ce qu'elle a lu sans vecteurs et
  s'arrête avant le regroupement (le passage suivant les calcule), et les outils de recherche de René disent au PO que
  la recherche par le sens est indisponible.

#### Les données personnelles et le cloud

Règle stricte 12 : aucune donnée personnelle brute ne part vers un modèle cloud. Elle est appliquée par le code, pas
laissée à une consigne.

- **Un client cloud ne peut pas exister sans pseudonymiseur.** `LLMClient` refuse d'être construit pour un fournisseur
  cloud sans pseudonymiseur, et fait passer chaque message envoyé par lui, arguments des appels d'outils compris. Des
  tests le prouvent (`test_cloud_client_cannot_exist_without_a_redactor`, `test_cloud_client_sends_only_redacted_text`).
- **René n'a pas encore de pseudonymiseur**, donc les graphes de René et son assistant refusent le fournisseur Mistral.
  Le pseudonymiseur est prévu juste après l'analyse v2 : e-mails, numéros de téléphone, URL et noms des comptes et
  contacts connus remplacés par des marqueurs stables avant l'appel et restaurés dans la réponse, avec une vérification
  sur le journal des appels que rien de ce que le cloud a reçu ne contient un vrai nom ou un vrai e-mail.
- **Une exception, hors de René.** Le générateur de retours du développeur, qui écrit d'autres retours fictifs pour les
  essais, tourne sur Mistral. Son pseudonymiseur est un garde « canon seulement » : il refuse tout texte qui n'est pas
  construit à partir du canon de l'entreprise fictive ou des propres réponses du passage, puis retire quand même les
  adresses e-mail et les numéros de téléphone. Ce garde ne déverrouille que le client du générateur ; un test prouve
  que le routeur de René refuse toujours le modèle cloud
  ([ADR-050](/fr/core/#lenvironnement-simulé)).
