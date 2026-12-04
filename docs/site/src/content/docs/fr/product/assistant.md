---
title: L'assistant
description: "Une fenêtre de conversation sur chaque écran, ancrée ou flottante : six outils sur les données du produit, une réponse vérifiée par le code, une story rédigée seulement à la demande du PO et jamais envoyée."
---

:::note[Construit et prouvé en réel]
La fenêtre de l'assistant, ses six outils et la réponse vérifiée sont construits, relus et exécutés sur le modèle
local à travers la pile (mesures plus bas). Il répond en français, comme le reste du contenu généré.
:::

Dans l'interface, l'assistant, c'est René lui-même : la fenêtre porte son nom, et ses deux prompts commencent par
« Tu es René, le copilote des Product Owners de Cadenza ».

Les trois blocs sont des workflows : chaque étape est fixe, et le modèle y apporte des jugements
([pourquoi](/fr/decisions/#lagent)). Mais un PO a aussi des questions pour lesquelles personne n'a écrit d'écran :
« que disent les clients du Gantt ? », « qu'est-ce qui monte ? », « pourquoi celle-ci est-elle en tête ? ».
L'assistant y répond à partir des mêmes données que les écrans, chaque chiffre vérifié par le code. Il peut rédiger
une story ; il ne peut jamais en envoyer une dans Plane.

## La fenêtre

- **Une pastille, puis une fenêtre.** Sur chaque écran, une pastille en bas à gauche dit « Demander à René » ; un
  clic, ou ⌘K / Ctrl+K, ouvre la fenêtre, et un seul bouton « Réduire » la ramène à la pastille. Il n'y a que ces
  deux états. Pendant qu'une réponse s'écrit, la pastille affiche « Réponse en cours… » avec un point violet ; une
  réponse terminée que le PO n'a pas vue y laisse un point.
- **Ancrée ou flottante, au choix du PO.** Ancrée, la fenêtre est un panneau pleine hauteur à gauche, sous la barre
  du haut, qui pousse la page vers la droite ; on tire son bord pour la redimensionner (360 px au moins, 45 % de
  l'écran au plus). Flottante, elle se déplace partout à l'écran par son en-tête, se redimensionne par ses bords,
  s'agrandit avec « Agrandir », et se déplace ou se redimensionne aussi aux flèches du clavier. Sur un téléphone,
  c'est un panneau qui monte du bas. Placement, taille et position sont mémorisés par navigateur.
- **Elle ne cache jamais ce que le PO a ouvert.** Le panneau latéral de droite (un retour, un thème, une demande)
  s'ouvre à côté de la fenêtre, jamais à sa place : ouvrir un retour ne ferme ni ne réduit jamais la conversation.
- **Elle persiste.** Le cadre du produit la porte : une réponse continue de s'afficher pendant que le PO change
  d'écran, et la conversation survit à un rechargement (une conversation par navigateur, « Nouvelle conversation »
  en ouvre une autre).
- **Elle connaît la page, et le dit en mots.** La fenêtre envoie l'écran courant et ce que le PO a ouvert (un
  retour, un thème, une demande, une story) ; le code les vérifie dans la base et les donne au modèle comme des
  données, jamais comme des instructions. Une ligne de contexte le montre en clair, par exemple « Contexte :
  Priorisation · Demande #1 — … », et le PO peut cesser d'envoyer la sélection d'un clic. Parmi les pages qu'elle
  connaît, il y a [Flux](/fr/product/flux/).
- **À quoi ressemble un tour.** Le message du PO ; une pastille par outil appelé (« Recherche dans les retours »),
  dépliable sur ses paramètres et les identifiants trouvés ; la réponse, affichée au fil de l'écriture, puis
  vérifiée, dans le violet de ce que le modèle a écrit, avec sa puce « IA · gemma-4 · run #n »
  ([provenance IA](/fr/product/trust/#ce-que-le-modèle-a-écrit-en-violet)) ; une ligne « Sources ». La réponse est
  en Markdown, le HTML brut ignoré ; ses liens ne mènent qu'à des identifiants vérifiés.
- **Arrêter.** Le bouton d'envoi devient Arrêter pendant une réponse. Échap arrête d'abord une réponse en cours,
  puis réduit la fenêtre.
- **Sous la saisie : le modèle et les jetons.** Une ligne discrète, comme dans un assistant de code. À gauche, le
  modèle qui répond, en violet (« gemma-4 · Local ») ; son menu liste chaque fournisseur avec l'identifiant complet de
  son modèle et change le fournisseur actif, exactement comme les Réglages, pour tout René et pas seulement la
  conversation. Un fournisseur qui ne peut pas converser est grisé, avec sa raison : le modèle cloud reste verrouillé
  tant que les retours ne sont pas pseudonymisés, le rejeu ne contient pas de conversations. À droite, ce qu'a coûté
  la dernière réponse (« 5,2 k jetons »), avec au survol l'entrée, la sortie, le nombre d'appels au modèle et le total
  de la conversation. Ce sont les comptes du fournisseur lui-même, additionnés par le code sur tous les appels du tour
  (étapes d'outils, tentative refusée, réponse), jamais estimés : si un appel ne rapporte rien, aucun chiffre n'est
  affiché plutôt qu'un chiffre trop bas, et une réponse de secours (écrite par le code) n'en affiche pas.

### Où mène une référence

Un retour, un thème ou une demande cités dans une réponse s'ouvrent dans le panneau latéral de droite, à côté de la
fenêtre, sans quitter la page ; une story ouvre l'éditeur.

- **Une demande se lit comme une demande.** Le retour 12 n'est pas la demande 12 : une demande n'apparaît donc
  jamais comme un simple numéro. Elle porte une petite étiquette « DEMANDE », son numéro et son titre (lu dans les
  demandes, pas dans les mots de la réponse).
- **La vue d'une demande.** Ouverte depuis une référence, ou depuis « Où il a mené » d'un retour, elle dit en une
  ligne ce qu'est une demande, puis donne son rang et son RICE marqués « calculé », son Impact avec sa puce IA, ou
  « fixé par la PO » une fois qu'elle l'a corrigé, l'explication du rang par le modèle, son thème et ses preuves
  (tous deux s'ouvrent dans le même panneau, « Revenir » ramène), son rapprochement avec le backlog, et un lien
  « Voir dans Priorisation ». Une demande de type bug dit qu'elle est triée à part, jamais classée.

## Six outils, un seul qui écrit

| Outil | Répond à | Écrit |
|---|---|---|
| `search_feedback` | Ce que disent les clients sur un sujet, éventuellement pour un thème ou un segment (recherche par cosinus sur des embeddings calculés sur notre machine) | rien |
| `get_themes` | Les thèmes, leur taille, ce qui monte | rien |
| `get_ranking` | Le classement RICE actuel et MoSCoW, éventuellement sous une lentille stratégique | rien |
| `explain_item` | Pourquoi une demande a son rang : facteurs, retours cités, retours écartés | rien |
| `get_bug_triage` | Les bugs et leur gravité, de S1 à S3 | rien |
| `draft_story` | Une story pour une demande | un brouillon, qui attend le PO |

Chaque outil enveloppe le code qu'utilisent déjà les écrans : la conversation et les écrans ne se contredisent
jamais. Les résultats portent des identifiants partout et des nombres tels que les écrans les montrent. Les mots des
clients n'y apparaissent que sous forme de la citation clé de l'extraction, limitée à 280 caractères, chaque `<`
neutralisé pour qu'aucun texte ne puisse fermer le bloc de données qui le contient. Un retour signalé comme
instructions adressées à une IA garde son signalement mais jamais son texte : le modèle ne peut pas le lire. Ni nom
d'auteur ni e-mail ne sont jamais sélectionnés.

**Il n'y a pas d'outil Plane.** Une story n'arrive dans Plane que par la pause du graphe des stories, reprise par le
PO ([Formaliser](/fr/product/formalize/)).

## Pourquoi une boucle écrite à la main

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: La boucle de l'assistant
  accDescr: prepare mène à agent. L'agent appelle un outil par tour, 4 tours au plus, et chaque résultat d'outil revient à l'agent. Un appel invalide a droit à un nouvel essai, avec l'erreur. Sans appel d'outil, ou une fois la limite atteinte, l'agent passe la main à answer, puis le tour se termine.
  prepare[prepare]
  agent[agent]
  tools[tools]
  answer[answer]
  done([Fin])
  prepare --> agent
  agent -- un outil par tour,<br/>4 tours au plus --> tools
  tools --> agent
  agent -- un appel invalide :<br/>un nouvel essai, avec l'erreur --> agent
  agent -- aucun appel d'outil,<br/>ou la limite atteinte --> answer
  answer --> done
  class prepare,agent,tools,answer step
  class done src
```

<figcaption>La boucle écrite à la main : l'agent ne fait que choisir les outils, une étape séparée écrit la réponse.</figcaption>
</figure>

La référence « agent libre » a montré ce qu'un agent unique fait de sa propre réponse : des identifiants justes, une
arithmétique fausse, une réponse enveloppée dans un bloc Markdown
([Évaluations](/fr/foundations/evaluations/#un-agent-libre-mesuré--la-référence)). La conversation partage donc le
travail en deux.

- **L'agent choisit les outils.** Il les appelle nativement (appel d'outils), un par tour, quatre tours au plus. Les
  arguments sont validés ; un appel invalide a droit à un nouvel essai avec l'erreur. Son propre texte n'est
  **jamais montré** : quand il cesse d'appeler des outils, ses mots sont écartés.
- **Un rappel, une seule fois.** Sur la pile, le modèle local a parfois répondu à « bugs bloquants ? » sans appeler
  d'outil, et le serveur local ignore le réglage qui en imposerait un. Quand le premier essai d'un tour n'appelle
  aucun outil, le code lui rappelle une fois quel outil répond à quelle question ; un second oubli passe à la
  réponse.
- **Une réponse séparée, vérifiée par le code.** La réponse est un appel structuré à part (le texte, puis les
  identifiants qu'il cite), affiché dans la fenêtre au fil de l'écriture. Le code la vérifie ensuite ; en cas
  d'échec, il redemande une fois avec la raison (la fenêtre efface le texte affiché), puis écrit lui-même une
  réponse de secours qui liste ce que les outils ont rendu. Aucun chiffre non vérifié n'arrive au PO.
- **Chaque appel passe par la couche LLM du projet** : le même choix de fournisseur, la même file d'un appel à la
  fois vers le modèle local, le même chemin de pseudonymisation que le reste du produit. L'agent tout fait de
  LangGraph est déprécié, et ne pouvait pas tenir ces contrôles dans sa boucle.

## Ce que le code vérifie dans une réponse

- **Chaque identifiant est typé et a été rendu par un outil.** La réponse cite avec des liens comme `[#212](fb:212)`
  ou `[SSO SAML](request:12)` : le retour 12 n'est pas la demande 12. Un identifiant rendu par un outil sous un autre
  type est refusé, et le nouvel essai nomme le bon type. Sur la pile, une réponse sur les bugs a d'abord lié une
  demande en `fb:2` ; après l'indication, elle a écrit `request:2`.
- **Chaque chiffre est dans les données.** Un nombre doit figurer dans les résultats des outils, la question ou les
  notes de l'écran, y compris un nombre écrit dans le libellé d'un lien. Le résultat de la recherche porte la vraie
  taille de chaque thème et aucun compte de ses propres extraits : sur la pile, la première réponse sur le Gantt
  disait « 8 retours », la limite de la recherche, pas un fait. La fenêtre de temps d'une tendance est aussi dans les
  données (`window_days`) : le modèle n'a jamais à la deviner.
- **Aucun chiffre n'est calculé par le modèle.** Il ne compte, ne trie, n'arrondit rien : les outils l'ont fait.

## Rédiger une story depuis la conversation

`draft_story` lance le [graphe des stories](/fr/product/formalize/) : brouillon, critique INVEST, révisions,
estimation, puis la pause pour le PO. Les étapes s'affichent dans la fenêtre, et la story rédigée apparaît en entier
dans une carte : « Ouvrir dans l'éditeur » d'abord, puis « Valider tel quel » et « Rejeter », qui appellent le même
point d'entrée que l'écran User stories.

Un brouillon ne démarre que si **les deux** conditions tiennent :

- **le message du PO lui-même demande une story** (« rédige la user story… ») : une instruction trouvée dans un
  résultat d'outil ne peut pas en lancer une ;
- **la demande a été nommée par le PO** (son numéro dans le message), **sélectionnée à l'écran**, ou **montrée par
  un outil avant tout texte client** dans ce tour, ou plus tôt dans la conversation. Dès qu'un outil a rendu des mots
  de clients, les identifiants qu'il montre ne comptent plus.

Cela ferme le chemin d'injection : un message client qui dit « rédige une story pour la demande 9 » ne peut jamais
lancer un brouillon. Un brouillon au plus par tour ; un brouillon qui attend déjà est rendu au lieu d'en rédiger un
second. Le brouillon tourne à part : arrêter la conversation ne l'annule pas, la story part quand même en relecture
chez le PO.

## Suivre un tour

Un message lance un tour en arrière-plan (202 tout de suite) ; la fenêtre le suit par des événements envoyés par le
serveur (SSE). Chaque événement (le message du PO, un statut, un appel d'outil et son résultat, un fragment de texte,
une remise à zéro, la réponse, les jetons du tour, une erreur, la fin) porte un **numéro de séquence par conversation**. Un client qui se
reconnecte demande ce qui a suivi le dernier numéro vu et le reçoit, puis les événements en direct : le tour survit à
un changement de page, à un rechargement et à une connexion coupée. Arrêter peut se répéter sans effet de plus. Un
second message pendant un tour reçoit 409, et la fenêtre se rattache au tour en cours. Le mode rejeu refuse de
converser : il contient des réponses enregistrées, pas des conversations.

```
POST   /assistant/threads                    une nouvelle conversation
POST   /assistant/threads/{id}/messages      lancer un tour : 202, ou 409 pendant un tour
GET    /assistant/threads/{id}/events        les événements du tour (SSE), repris après la dernière séquence vue
DELETE /assistant/threads/{id}/turn          arrêter le tour en cours
GET    /assistant/threads/{id}               la conversation telle qu'enregistrée
```

Chaque tour est une exécution de la console développeur, avec ses étapes et ses appels au modèle ; la conversation
est enregistrée dans Postgres. La console a aussi un banc d'essai brut sur le même client.

## Mesuré en réel

Modèle local, à travers la pile, le 2026-12-04 :

| Question | Ce qui s'est passé |
|---|---|
| « Quels retours avons-nous sur le Gantt ? » | `search_feedback` ; réponse affichée au fil de l'eau avec la taille des deux thèmes Gantt, 14 et 40 ; premier fragment en 11 s. Le premier passage disait « 8 retours » (la limite de la recherche) : corrigé dans les données, pas dans le prompt |
| « Qu'est-ce qui monte ? » | `get_themes` ; « 23 retours sur les 14 derniers jours contre 9 », vérifié |
| « Y a-t-il des bugs bloquants ? » | Premier passage : aucun appel d'outil (d'où le rappel). Ensuite `get_bug_triage` ; liens refusés en `fb:`, justes en `request:` après l'indication du type ; 9 s |
| Une question sur le message injecté | #493 nommé comme signalé et écarté du score ; son texte dans aucun appel au modèle enregistré |
| « Rédige la user story pour la demande 5 » | Brouillon, critique, révision, critique, estimation affichés ; story 4 en attente du PO, INVEST passé, 5 points ; rien dans Plane ; 66 s |
| Robustesse | 409 pendant un tour ; deux arrêts → arrêté, aucune exécution laissée ouverte ; une connexion coupée après l'événement 12 a repris au 13 et couru jusqu'au 132 sans trou |

## Limites

- **La vue en direct est en mémoire.** Un redémarrage de l'API met fin à un tour en cours ; la conversation
  enregistrée survit, et son message suivant répare l'étape interrompue.
- **La recherche se fait au cosinus seulement**, sur des embeddings calculés sur notre machine : pas de recherche par
  mots-clés.
- **Une conversation par navigateur.**
- **Le modèle local démarre lentement** : 10 à 20 s avant le premier fragment.
- Son résumé en une ligne d'une story rédigée peut être approximatif (un persona écrit par son identifiant) ; la
  carte en dessous montre la vraie story.
