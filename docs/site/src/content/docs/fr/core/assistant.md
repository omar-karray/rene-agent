---
title: "Le graphe de l'assistant"
description: "Comment le graphe de l'assistant déroule un tour : outils, compétences, propositions, vérification de la réponse et repli, fils et budget."
sidebar:
  order: 90
---

Cette page décrit le graphe `assistant` qui fait tourner le chat de René : ce que fait un tour, quels outils le modèle peut appeler, comment fonctionnent les compétences et les propositions, comment la réponse est vérifiée et où une conversation est stockée. Elle s'adresse aux développeurs et aux relecteurs techniques. Le modèle lit au travers d'outils et écrit la réponse ; le code calcule chaque chiffre, vérifie chaque citation et retient chaque écriture derrière la décision de la PO. Pour ce que l'assistant répond et la façon dont la PO l'utilise, voir [René, l'assistant](/fr/assistant/).

Un **tour** est un message de la PO et la réponse de René. Un **fil** est une conversation, sauvegardée par points de reprise dans Postgres sous `chat-<uuid>`.

## Le graphe d'un tour

Le chat est une petite boucle écrite à la main plutôt qu'un agent prêt à l'emploi : chaque appel au modèle passe ainsi par la même couche fournisseur, et les vérifications du code se trouvent dans la boucle.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Le graphe de l'assistant
  accDescr: Prepare s'exécute en premier et décide où va le tour. Une étape de l'analyse guidée va vers guide, et un numéro seul qui désigne plusieurs objets va vers clarify ; le code répond dans les deux cas, sans appel au modèle. Sinon l'agent choisit un outil, le nœud tools l'exécute et revient à l'agent, au plus 4 tours, un appel invalide ayant une nouvelle tentative. Quand l'agent n'a aucun appel d'outil à faire, ou que le plafond est atteint, le nœud answer écrit la réponse structurée, que le code vérifie.
  prepare[prepare<br/>code]
  guide[guide<br/>code]
  clarify[clarify<br/>code]
  agent[agent<br/>le modèle choisit un outil]
  tools[tools<br/>le code exécute l'outil]
  answer[answer<br/>modèle, vérifié par le code]
  prepare --> guide
  prepare --> clarify
  prepare --> agent
  agent --> tools
  tools --> agent
  agent --> answer
  class prepare,guide,clarify,tools step
  class agent,answer ext
```

<figcaption>Un outil par tour de boucle, au plus 4 tours ; `guide` et `clarify` répondent par le code seul.</figcaption>
</figure>

- **`prepare`** (code) fait tout ce qui précède le premier appel au modèle. Il ajoute le message de la PO et des notes de confiance (la page, la sélection, l'état de chaque story du fil, les propositions du fil), règle par le code un numéro seul comme « #382 », démarre la compétence qu'une commande nomme, résout ce que désignent les mots de la PO et récupère ces objets (3 au plus), et indique au modèle ce qui s'est passé depuis le dernier message de la PO.
- **`guide`** (code) exécute une étape de l'analyse guidée sans appel au modèle.
- **`clarify`** (code) demande quel objet un numéro seul désigne quand il en désigne plusieurs.
- **`agent`** (modèle) choisit un outil par appel d'outil natif. Ses arguments sont validés par le code ; un appel invalide a une nouvelle tentative, avec l'erreur pour réponse. Un tour compte au plus 4 tours d'outils et un nombre borné d'appels au modèle dans les tours d'outils.
- **`tools`** (code) exécute l'outil et enveloppe son résultat comme donnée délimitée dans `<donnees_outil>`. La même lecture faite deux fois dans un tour renvoie une courte note au lieu d'une seconde copie.
- **`answer`** (modèle) écrit une réponse structurée : le texte d'abord, pour qu'il s'affiche en premier, puis les références qu'il cite sous forme de clés.

Les noms de nœuds font partie de chaque point de reprise stocké : ils ne changent donc pas.

## Jeux d'outils

Les outils de lecture du jeu par défaut sont généraux : chacun prend un type, si bien qu'un seul outil couvre tous les objets.

| Outil | Lit |
|---|---|
| `get_items` | 1 à 8 objets par clé (demande, retour, thème, story, item du backlog, compte, section du wiki ou de la documentation, module), chacun en entier, avec les objets liés sur demande |
| `list_items` | Un type listé, filtré et trié par le code, avec son vrai total : le classement, le tri des bugs, les thèmes en hausse, les retours récents, les besoins, les stories, les items du backlog, les comptes, les modules |
| `count_items` | Un type compté avec les mêmes filtres, éventuellement groupé |
| `search` | Une recherche unique sur les retours, les demandes, les thèmes, le backlog, le wiki de Cadenza et cette documentation |
| `get_method` | La méthode telle que le code l'applique : règles, formules, seuils, avec un exemple chiffré |
| `get_activity` | Ce qui a changé depuis la dernière visite d'une conversation |
| `simulate_ranking` | Un scénario « et si » sur le plan, calculé par le code, jamais enregistré |
| `draft_story` | Démarre le graphe des stories, uniquement quand le propre message de la PO demande une story, au plus une fois par tour |

Trois outils de plus écrivent une proposition et rien d'autre : `propose_rename` et `propose_priority`, liés seulement quand le réglage `ASSISTANT_WRITES` est activé, et `propose_merge`, `propose_move` et `propose_delete`, liés seulement dans la compétence d'organisation. Le réglage `ASSISTANT_TOOLS` choisit entre ce jeu par défaut et un jeu nommé de treize outils ; les outils d'écriture sont les mêmes dans les deux.

Il n'y a **aucun outil Plane**. Une story n'atteint Plane que par la pause du graphe des stories.

Les outils qui lisent du texte client ou des pages publiées comptent comme non fiables pour deux garde-fous : le focus ne bouge que sur ce qu'un appel a choisi avant qu'aucun texte client soit lu, et une écriture ne peut nommer qu'un objet que la PO a nommé, qu'elle avait à l'écran ou qu'elle a vu dans la conversation avant qu'un tel texte soit lu.

## Compétences

Une **compétence** est une méthode guidée que la PO démarre, jamais le modèle. Chaque compétence est un dossier sous `api/app/assistant/skills/` avec un `SKILL.md` : un en-tête (nom, titre français, description d'une ligne, version, liste d'au plus 7 outils) et un corps écrit en français qui décrit la méthode.

| Compétence | Commande | Ce qu'elle fait |
|---|---|---|
| `analyser` | `/analyser` | Le code conduit l'analyse guidée ; René répond aux questions de la PO entre deux décisions avec des outils de lecture |
| `organiser` | `/organiser` | René propose un changement à la fois sur les demandes, chacun décidé sur sa carte |
| `point` | `/point` | René indique ce qui a changé depuis la dernière visite de la PO et ce qui l'attend, chaque chiffre venant d'un outil |

**Divulgation progressive.** Le prompt système liste le titre et la description de chaque compétence. Quand la PO en démarre une, par une commande dans son message ou un bouton (`POST /assistant/threads/{id}/skill`), le code enregistre son nom dans le focus du fil, charge son corps dans le prompt système et restreint les outils liés à sa liste. « Quitter » (`DELETE …/skill`) l'efface. Le modèle ne démarre, ne suggère ni ne quitte jamais une compétence : un texte client est donc incapable d'en démarrer une.

## Propositions et graphe des modifications

Quand un outil d'écriture est lié et que la PO a demandé le changement, l'outil écrit une ligne `change_proposal` et rien d'autre. Le graphe `changes` de cette proposition s'arrête à un `interrupt()`, et seule la décision de la PO l'applique : les boutons de la carte (`POST /proposals/{id}/decision`) ou un « oui » ou un « non » saisi que le code lit. Le modèle n'applique jamais rien. Le code indique au modèle où en est chaque proposition récente, sous forme de notes de confiance. Voir [Changements et annulation](/fr/core/changes/).

## Vérification de la réponse et repli

L'appel `answer` est vérifié par le code avant que la PO le lise. La vérification refuse une réponse qui :

- cite un objet qu'aucun outil n'a montré (une section du wiki ou de la documentation ne compte qu'une fois qu'un outil de ce tour l'a restituée) ;
- relie une clé à un autre objet, ou nomme une section par des mots qui ne sont pas son titre ;
- écrit un chiffre qui n'est pas dans les données lues pendant le tour ;
- réécrit une story que la PO voit déjà sur sa carte.

Avant chaque vérification, le code retire les liens vers les objets que le tour n'a jamais lus, en gardant leurs mots. Un refus est renvoyé en français pour une nouvelle tentative (la vue de la PO est réinitialisée). À la dernière tentative, le code corrige un lien de section dont les mots ne nomment pas la section. Si la réponse est refusée deux fois, le code écrit lui-même la réponse, sans appel au modèle : une courte question construite à partir des objets du tour (« Je ne suis pas sûr de ce que vous cherchez à propos de… »), avec ce que les outils ont renvoyé replié dessous. Quand la PO a demandé à René de calculer et que le refus portait sur un chiffre qu'aucune donnée ne fournit, le code dit que René ne calcule pas et liste les chiffres qu'il a lus.

## Fils et points de reprise

Le point de reprise d'un fil est la trace de la conversation. La table `chat_thread` en est une projection, écrite par le code au début et à la fin de chaque tour, pour que l'historique puisse lister et chercher les conversations sans ouvrir chaque point de reprise : le titre (la première question, coupée à une limite de mot, ou le nom donné par la PO), le nombre d'échanges et le texte, avec une copie normalisée pour une recherche qui ignore la casse et les accents. Supprimer une conversation efface le point de reprise, la ligne et le texte des appels au modèle de ses runs.

Un tour s'exécute dans une tâche de fond de l'API : un onglet fermé ne l'arrête donc jamais. Les événements sont publiés par un hub avec un numéro de séquence par fil, et `GET /assistant/threads/{id}/events` les diffuse en événements envoyés par le serveur ; un abonné reprend après le dernier numéro qu'il a vu. Chaque tour est un run du graphe `assistant`, enregistré avec ses étapes, ses appels d'outils et le budget de chaque appel au modèle. Un tour qui échoue après le démarrage de son run reste dans le fil comme une entrée d'erreur.

## Budget

Le code impose ce que chaque appel au modèle peut contenir et le rapporte par appel dans les statistiques du run. Les tokens sont estimés comme le nombre de caractères divisé par 4, arrondi au supérieur : une règle écrite, jamais un tokenizer.

| Bloc | Limite en tokens | Au-delà |
|---|---|---|
| Instructions et spécifications des outils | 1 500 | Seulement rapporté : le texte est fixe |
| Focus (l'ensemble de travail) | 400 | Les lignes au-delà de la limite deviennent « et N autres » |
| Historique | 1 200 | Les échanges les plus anciens sont omis ; le plus récent est toujours gardé |
| Résultats d'outils de ce tour | 4 000 | Le plus récent est gardé entier, les plus anciens abrégés à leurs faits, puis à leurs clés |
| Total | 8 000 | Rapporté |

L'historique contient les 6 derniers échanges, chaque question étant suivie d'une ligne par résultat d'outil de son tour. Avec un réglage `CONTEXT_WINDOW`, un appel qui atteint 80 % de la longueur de contexte du modèle est consigné comme un avertissement.

## À lire aussi

- [René, l'assistant](/fr/assistant/) : comment la PO utilise le chat.
- [Changements et annulation](/fr/core/changes/) : le graphe dans lequel une proposition attend.
- [Confiance](/fr/core/trust/) : le texte client dans les résultats d'outils, et pourquoi le modèle ne peut pas écrire.
- [Index de connaissances](/fr/core/knowledge/) : ce que l'outil `search` lit pour le wiki et la documentation.
