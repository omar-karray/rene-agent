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

## Jeu d'outils de l'assistant

René a un seul jeu d'outils de lecture. La variable d'environnement `ASSISTANT_TOOLS` prend une seule valeur, `v2` (le défaut). Une exécution de l'assistant enregistre le jeu qu'elle a utilisé.

| Sorte | Outils |
|---|---|
| Lecture | `get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity`, `simulate_ranking` (une simulation sur le plan, jamais enregistrée) et `draft_story`. |
| Propositions de base (écritures activées, dans tout tour qui demande un changement et dans chaque compétence) | `propose_rename`, `propose_priority`, un besoin rangé ou mis de côté, une nouvelle demande à partir d'un besoin, un retour sorti de l'analyse ou remis. |

Une compétence ajoute ses outils à ceux de base ; elle n'en retire aucun. Le Bench peut lancer une question avec son propre jeu d'outils ; la page Assistant utilise le réglage global.

## Compétences listées dans l'assistant

Une **compétence** (« skill ») est un mode guidé avec sa méthode et ses outils en plus. La PO en démarre une par sa commande comme premier mot d'un message, depuis la puce de compétence, ou par une demande claire en mots : le routeur de René lit la demande et le code charge la compétence qui convient, donc aucune compétence ne refuse une demande. Une compétence se termine d'elle-même sur son événement de fin. L'API les liste à `GET /assistant/skills` (nom, titre, description, commande, version).

| Commande | Titre | Ce qu'elle fait | Outils qu'elle ajoute aux outils de lecture |
|---|---|---|---|
| `/analyser` | "Analyser les retours" | Le code lit un à un les retours pas encore lus en deux étapes (les besoins, puis où va chacun) et la PO décide sur chaque carte ; René répond aux questions entre deux décisions. Chargée aussi par « analyse FB-<n> » en mots. Se termine quand l'analyse est finie ou arrêtée. | `propose_need_change`, `propose_feedback_change` |
| `/organiser` | "Organiser les demandes" | René regarde une demande ou un thème et propose un changement à la fois, et mène le ménage du backlog (« fais le ménage »). Chargée par une fusion, un déplacement, une suppression, un ménage, ou un thème à créer, fusionner ou supprimer. | `propose_merge`, `propose_move`, `propose_delete`, `propose_theme`, `propose_need_change`, `propose_bug_change` |
| `/point` | "Point du jour" | Ce qui a changé depuis la dernière visite de la PO et ce qui attend sa décision, en trois paragraphes courts, chaque chiffre venant d'un outil. Ne propose un changement que si on le lui demande. | `get_activity`, `list_items`, `count_items`, `get_items` (lecture seule) |
| `/story` | "Rédiger les stories" | Une user story pour une demande, ou une fiche de bug pour un bug ; puis modifier, laisser de côté ou supprimer une story sur une carte. Chargée par un brouillon, une modification, une mise de côté ou une suppression de story en mots. Se termine quand la story ou la fiche est envoyée, laissée de côté ou supprimée. L'envoi dans Plane reste le clic de la PO. | `draft_story`, `draft_bug_sheet`, `propose_story_edit`, `propose_story_set_aside`, `propose_story_delete` |

Un mot précédé d'une barre oblique qui ne nomme aucune compétence est du texte ordinaire. Seul le message de la PO peut démarrer une compétence ; un texte client ne le fait jamais. Une compétence se démarre avec `POST /assistant/threads/{id}/skill` et se quitte avec `DELETE /assistant/threads/{id}/skill` ; les deux sont refusés (409) pendant qu'un tour tourne. La puce sous la zone de saisie affiche "Compétence ▾" quand aucune n'est active, sinon le titre de la compétence.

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

Un fil enregistre son **origine** : `product` pour la fenêtre de René dans l'application, `console` pour cette page. Les deux sortes figurent dans la même liste, pour retrouver une conversation d'où qu'on vienne. Les conversations sont par personne : l'historique ne liste que celles de la personne connectée, et le fil d'une autre personne répond 404. Le chat est stocké par l'API : un redémarrage de l'API au milieu d'un tour termine le tour, et le message suivant répare le fil.

Écrit : renommer et supprimer modifient le fil enregistré.

Points d'accès : `POST /assistant/threads` avec `{origin}` (201), `POST /assistant/threads/{id}/messages` (202), `GET /assistant/threads/{id}/events` (événements serveur), `DELETE /assistant/threads/{id}/turn` (arrête le tour), `GET /assistant/threads/{id}`, `GET /assistant/threads?q=&limit=`, `PATCH /assistant/threads/{id}` avec `{title}`, `DELETE /assistant/threads/{id}` (204), et `GET /console/runs/{id}/calls` pour les appels au modèle.

## Interrupteur d'écritures de l'assistant

L'**interrupteur d'écritures** décide si René peut proposer des changements dans le chat. C'est un réglage, pas un contrôle de cette page : la variable d'environnement `ASSISTANT_WRITES` vaut `false` par défaut. Il lie ensemble les propositions de chaque compétence et le ménage du backlog.

| Valeur | Comportement |
|---|---|
| `false` | René ne dispose d'aucun outil de changement et ne mène aucun ménage. Il lit, rédige des stories et des fiches de bug, et ne propose rien. Renommer sur les pages de l'application et annuler un changement fonctionnent dans les deux cas. |
| `true` | René peut proposer les changements de base dans tout tour qui en demande un, les propositions de chaque compétence dans la compétence, et mène le ménage. Une proposition ne change rien tant que la PO ne l'a pas décidée sur sa carte. |

La **lecture de l'intention** est aussi un réglage : `ASSISTANT_INTENT` vaut `true` par défaut. Le routeur de René lit chaque message d'abord (les règles du code, sinon une lecture du modèle) et nomme l'une de cinq intentions : une simulation (le code la lance), une question sur la documentation de René (le code la cherche), un changement (le code charge la bonne compétence ou ouvre l'analyse guidée), une question (l'agent lit avec des outils), ou un accusé de réception d'une carte qui vient d'être décidée (le code répond « C'est noté »). Mettez `false` pour envoyer chaque tour directement à l'agent. Dans une compétence, la compétence mène ses outils.

Le Bench a une option sous "Run options", "Ask the <n> questions that write", pour les questions qui proposent ou rédigent ; elles changent des données, donc elles ne tournent que si les écritures de la cible sont activées, et sont sautées sinon. Voir [Bench](/fr/console/bench/).

Source : `web/app/console/assistant/bench.tsx`, `web/app/console/assistant/page.tsx`, `web/app/(produit)/_components/chat/chat-history.tsx`, `web/components/bench/words/workbench.ts`, `api/app/assistant/routes.py`, `api/app/assistant/tools/sets/names.py`, `api/app/assistant/tools/sets/toolset.py`, `api/app/assistant/tools/writes/tools.py`, `api/app/assistant/skills/*/SKILL.md`, `api/app/assistant/threads.py`, `api/app/assistant/dependencies.py`, `.env.example`
