---
title: Assistant
description: La page Assistant de la console, où le chat de René s'essaie avec un contexte de page posé à la main, et les réglages qui décident de son jeu d'outils, de ses compétences et de ses écritures.
sidebar:
  order: 120
---

La page Assistant (`/console/assistant`) est le chat de René dans la console. À gauche, c'est le même chat que la fenêtre du produit, dans la langue du produit, sur un fil à part. À droite, elle montre ce que la PO ne voit jamais : le contexte de page envoyé avec chaque question, chaque événement du serveur à son arrivée, et les appels au modèle du tour. Un **tour** est une question et sa réponse. Un **fil** est une conversation, conservée par l'API. La page s'adresse à la personne qui pilote la console et veut voir comment René répond et ce qu'il a appelé pour le faire.

## Ce que montre la page Assistant

La page a un panneau de chat et trois panneaux à droite.

| Élément | Ce qu'il fait |
|---|---|
| Panneau de chat | Le composant de chat du produit, dans un panneau fixe, avec une pastille "product · fr" ou "product · en" qui indique la langue du produit (réglée par le sélecteur de l'en-tête des écrans du produit). Le fil est gardé dans le navigateur sous sa propre clé, à part de la fenêtre du produit. <kbd>Échap</kbd> arrête une réponse en cours. |
| Titre et identifiant du fil | Le titre du fil et son identifiant (`chat-<uuid>`), avec un bouton qui copie l'identifiant. |
| Bouton d'historique | Ouvre la liste des conversations passées (voir Fils plus bas). |
| Bouton "New thread" | Démarre un nouveau fil. Désactivé pendant un tour (info-bulle "Stop the running turn first") ; sinon l'info-bulle dit "Start a new thread". |
| Panneau "Page context" | Pose à la main ce qu'un écran du produit enverrait avec une question. |
| Panneau "Events" | Chaque événement du serveur pour ce fil, à son arrivée. |
| Panneau "Model calls" | Les appels au modèle du dernier tour. |

Écrit : envoyer un message crée un fil (origine `console`) et lance un tour sur le modèle choisi pour le graphe `assistant` ; le tour est enregistré comme une exécution du graphe `assistant`. Le tour ne peut modifier des données que si le réglage des écritures est activé (voir Interrupteur d'écritures plus bas).

### Contexte de page

| Champ | Ce qu'il fait |
|---|---|
| "page" | Liste : "(none)", `accueil`, `insights`, `priorisation`, `stories`, `flux`, `reglages`, `etat`. La page sur laquelle René croit que la PO se trouve. |
| "selection" | Liste : "(none)", `feedback`, `request`, `theme`, `story`. Le type d'objet ouvert sur cette page. Désactivée tant qu'aucune page n'est posée. |
| "selection id" | Champ numérique (texte indicatif "id"). L'identifiant de l'objet. Désactivé tant qu'aucun type n'est posé. |
| Ligne d'aperçu | Le JSON envoyé avec la prochaine question, ou "no context sent: the home starters show". |
| Ligne du fil | "thread <id>", ou "none yet (created on the first message, origin console)". |

### Événements

Le panneau "Events" liste chaque événement du fil tel que le serveur l'envoie : son numéro, son décalage en secondes dans l'exécution (`+0.42s`), son type et sa charge. Les types d'événements sont `user`, `status`, `tool_call`, `tool_result`, `token`, `reset`, `answer`, `usage`, `error` et `done`.

| Élément | Ce qu'il fait |
|---|---|
| "live" | Un point qui pulse pendant un tour. |
| "N received" | Le nombre d'événements gardés (les 500 derniers). |
| Case "tokens" | Affiche ou masque les événements `token` (le brouillon de la réponse diffusé au fil de l'eau). |
| Bouton "Clear" | Vide la liste. Désactivé quand elle est vide. |
| Bouton "Latest" | Apparaît après un défilement vers le haut ; revient au dernier événement. |
| État vide | "Each event of the thread shows here as the server sends it." |

### Appels au modèle

Le panneau "Model calls" affiche "after a turn has started" tant qu'aucun tour n'existe. Ensuite il montre la clé d'exécution du tour et deux boutons à bascule, `agent` et `answer`, les deux nœuds du graphe `assistant` qui appellent le modèle. En presser un ouvre le journal des appels de ce nœud : les appels tels qu'envoyés et tels que répondus, comme décrit dans [Exécutions et graphes](/fr/console/runs/#le-journal-des-appels-dune-étape-du-modèle). Pendant le tour, le panneau dit "Shown once the turn ends."

## Jeu d'outils de l'assistant (valeurs de réglage v1 et v2)

Le **jeu d'outils** est la liste des outils de lecture que René peut appeler. C'est un réglage, pas un contrôle de cette page : la variable d'environnement `ASSISTANT_TOOLS` prend `v1` ou `v2`, et `v2` est la valeur par défaut.

| Valeur | Outils |
|---|---|
| `v2` | Six outils de lecture généraux : `get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity` ; plus `simulate_ranking` (un « et si » sur le plan, jamais enregistré) et `draft_story`. |
| `v1` | Treize outils de lecture nommés : `search_feedback`, `count_feedback`, `get_themes`, `get_ranking`, `get_object`, `search_backlog`, `search_wiki`, `search_docs`, `get_product_modules`, `list_accounts`, `get_bug_triage`, `get_method`, `get_activity` ; plus `draft_story`. |

Les anciens noms `classic` et `six` sont lus comme `v1` et `v2`. Un message peut porter sa propre valeur `tools` ; seul l'[Assistant workbench](/fr/console/assistant-workbench/) l'envoie, pour comparer un modèle sur les deux jeux. La page Assistant elle-même utilise toujours le réglage global. Une exécution de l'assistant enregistre le jeu utilisé.

## Compétences listées dans l'assistant

Une **compétence** (« skill ») est un mode guidé que la PO démarre en tapant sa commande comme premier mot d'un message. L'API les liste à `GET /assistant/skills` (nom, titre, description, commande). Chaque compétence déclare les outils qu'elle peut utiliser.

| Commande | Titre | Ce qu'elle fait | Outils autorisés |
|---|---|---|---|
| `/analyser` | "Analyser les retours" | Le code lit un à un les retours pas encore lus et propose où ranger chaque besoin ; la PO décide chaque proposition, René répond à ses questions entre deux décisions. | `get_items`, `list_items`, `search` |
| `/organiser` | "Organiser les demandes" | René regarde une demande ou les demandes d'un thème et propose un changement à la fois (fusion, déplacement, renommage, « Pas une demande »), que la PO décide sur sa carte. | `get_items`, `list_items`, `search`, `propose_rename`, `propose_merge`, `propose_move`, `propose_delete` |
| `/point` | "Point du jour" | Ce qui a changé depuis la dernière visite de la PO et ce qui attend sa décision, en trois paragraphes courts, chaque chiffre venant d'un outil. | `get_activity`, `list_items`, `count_items`, `get_items` |

Un mot précédé d'une barre oblique qui ne nomme aucune compétence est du texte ordinaire. Seul le message de la PO peut démarrer une compétence ; un texte client ne le peut pas. Une compétence se démarre avec `POST /assistant/threads/{id}/skill` et se quitte avec `DELETE /assistant/threads/{id}/skill` ; les deux sont refusés (409) pendant un tour.

## Fils de l'assistant, y compris les fils de la console

Le bouton d'historique ouvre une liste de conversations passées, la plus récemment active d'abord. Les libellés viennent du dictionnaire du produit : ils s'affichent donc dans la langue du produit, français par défaut, anglais avec le sélecteur de l'en-tête.

| Élément (français / anglais) | Ce qu'il fait |
|---|---|
| « Conversations précédentes » / "Past conversations" | Le bouton qui ouvre la liste. |
| « Rechercher une conversation » / "Search conversations" | Cherche dans le texte des fils. |
| Groupes « Aujourd'hui », « Hier », « Cette semaine », « Plus ancien » | Les fils groupés par dernière activité. |
| Ligne | Le titre, l'âge, le nombre d'échanges, et une pastille « console » pour un fil commencé dans la console (info-bulle « Commencée dans la console de développement »). Les fils du produit n'ont pas de pastille. |
| « Renommer » | Renomme le fil ; <kbd>Entrée</kbd> enregistre, <kbd>Échap</kbd> annule. |
| « Supprimer » | Demande « Supprimer cette conversation ? Son texte est effacé partout. » puis, une fois confirmé, efface le texte partout ; les exécutions et leurs numéros restent. Refusé pendant que sa réponse tourne (« Arrêtez la réponse en cours avant de supprimer cette conversation. »). |
| États vide et d'erreur | « Aucune conversation pour l'instant. », « Aucune conversation ne contient « <requête> ». », « Les conversations ne peuvent pas être chargées. » |

Un fil enregistre son **origine** : `product` pour la fenêtre de René dans l'application, `console` pour cette page. Les deux sortes figurent dans la même liste, pour retrouver une conversation d'où qu'on vienne. Le chat est stocké par l'API : un redémarrage de l'API au milieu d'un tour termine le tour, et le message suivant répare le fil.

Écrit : renommer et supprimer modifient le fil enregistré.

Points d'accès : `POST /assistant/threads` avec `{origin}` (201), `POST /assistant/threads/{id}/messages` (202), `GET /assistant/threads/{id}/events` (événements serveur), `DELETE /assistant/threads/{id}/turn` (arrête le tour), `GET /assistant/threads/{id}`, `GET /assistant/threads?q=&limit=`, `PATCH /assistant/threads/{id}` avec `{title}`, `DELETE /assistant/threads/{id}` (204), et `GET /console/runs/{id}/calls` pour les appels au modèle.

## Interrupteur d'écritures de l'assistant

L'**interrupteur d'écritures** décide si René peut proposer des changements dans le chat. C'est un réglage, pas un contrôle de cette page : la variable d'environnement `ASSISTANT_WRITES` vaut `false` par défaut.

| Valeur | Comportement |
|---|---|
| `false` | René ne dispose d'aucun outil de changement. Il lit et rédige des stories, et ne propose rien. Renommer sur les pages de l'application et annuler un changement fonctionnent dans les deux cas. |
| `true` | René peut proposer le renommage d'une demande ou d'un thème et un changement de priorité. Une proposition ne change rien tant que la PO ne l'applique pas avec le bouton de sa carte. |

La **lecture de l'intention** est aussi un réglage : `ASSISTANT_INTENT` vaut `true` par défaut et fait lire à René ce que veut la PO avant que l'agent choisisse un outil (une simulation, une question sur la documentation de René, un changement, toute autre question). Mettez `false` pour envoyer chaque tour directement à l'agent. La lecture ne s'applique qu'au jeu de six outils, et pas dans une compétence que la PO a démarrée.

La compétence `/organiser` propose des changements avec ses propres outils, toujours décidés par la PO sur la carte. Le banc de questions a une option sous "Launch options" pour les questions qui écrivent ; elle exige `ASSISTANT_WRITES` activé, et les saute sinon.

Source : `web/app/console/assistant/bench.tsx`, `web/app/console/assistant/page.tsx`, `web/app/(produit)/_components/chat/chat-history.tsx`, `api/app/assistant/routes.py`, `api/app/assistant/tools/sets/names.py`, `api/app/assistant/tools/sets/v1.py`, `api/app/assistant/tools/sets/v2.py`, `api/app/assistant/skills/`, `api/app/assistant/threads.py`, `.env.example`
