---
title: "Atelier de l'assistant"
description: "Comment lancer un jeu de questions sur René, lire les scores et comparer des modèles."
sidebar:
  order: 160
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Lancer un jeu

<!-- to write: the action -->

## Lire les scores

<!-- to write: scores -->

## Comparer des modèles

<!-- to write: how -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

La page « Assistant » (`/console/assistant`) met le chat de René sur un banc d'essai. À gauche, René lui-même : le
même composant de chat que la fenêtre du produit, dans la langue du produit, sur un fil à lui. À droite, ce que le PO
ne voit jamais : ce qui part avec chaque question, chaque événement que le serveur renvoie en flux, et les appels au
modèle du tour.

Il existe parce qu'une réponse du chat est le bout d'une chaîne (un contexte de page, jusqu'à quatre tours d'outils,
une réponse vérifiée) et qu'une mauvaise réponse peut venir de n'importe quel maillon. Le banc montre tous les
maillons d'un tour côte à côte.

#### À gauche : René tel que le PO le voit

La conversation fonctionne comme dans le produit : questions, réponses en flux avec les objets qu'elles citent,
historique des fils, « New thread », et Échap pour arrêter une réponse en cours. René parle la langue du produit (le
français par défaut), pas l'anglais de la console : le banc montre exactement ce que lirait le PO. Son fil est tenu à
part de ceux du produit, et marqué comme ouvert depuis la console.

#### À droite : ce que le PO ne voit jamais

- **« Page context ».** Dans le produit, chaque question emporte l'écran où se trouve le PO et l'objet ouvert, s'il y
  en a un. Ici, on le règle à la main : une page (accueil, insights, priorisation, stories, flux, réglages, état) et
  une sélection (un retour, une demande, un thème ou une story, par son identifiant). Le contexte exact envoyé
  s'affiche dessous, avec l'identifiant du fil de la conversation.
- **« Events ».** Chaque événement du tour tel que le serveur l'envoie, numéroté, avec son temps depuis le début du
  tour, son type et son contenu : la question, chaque état, chaque appel d'outil et son résultat (un appel que le code
  a fait avant le modèle, pour un objet que le PO a nommé, est signalé comme tel), une remise à zéro quand le
  brouillon en flux est retiré (la vérification du code l'a refusé, ou un recours l'a remplacé), la réponse, la
  consommation de tokens, une erreur, la fin. Les tokens en flux peuvent s'afficher ou se masquer. La liste suit
  l'événement le plus récent, sauf si l'on remonte.
- **« Model calls ».** Une fois le tour fini, les appels de ses deux étapes qui appellent le modèle, `agent` (qui
  choisit l'outil de lecture suivant) et `answer` (qui écrit la réponse), lus dans le journal des appels tels
  qu'envoyés et tels que répondus, comme sur la page [Passages](/fr/console/runs/).

En dessous, le banc utilise le même hook client et la même API que le chat du produit
(`web/app/console/assistant/bench.tsx`) : un tour est un passage du graphe `assistant` (voir
[Graphes](/fr/console/runs/)), suivi par événements serveur (SSE), ses appels rangés dans le journal sous ce
passage. Pour évaluer René sur beaucoup de questions plutôt qu'une, voir [Jeux de questions](/fr/console/question-sets/).
