---
title: "Les compétences"
description: "Ce qu'est une compétence, comment en démarrer une et la quitter, et les trois compétences que René propose."
sidebar:
  order: 60
---

Une compétence est un mode guidé de la discussion avec René que la Product Owner (la PO) démarre avec une commande. Cette page explique ce qu'est une compétence, comment la démarrer depuis le menu `/` ou en tapant la commande, comment la quitter, et présente les trois compétences : `/analyser`, `/organiser` et `/point`.

## Ce qu'est une compétence

Une compétence est une méthode que René suit pas à pas, avec un jeu d'outils plus restreint que dans une conversation libre. Chaque compétence a une commande, un titre français, une description d'une ligne et la courte liste des outils qu'elle peut utiliser. Tant qu'une compétence est active, René n'utilise que ces outils et suit sa méthode, jusqu'à ce que la PO la quitte.

Seule la PO démarre une compétence. La commande doit se trouver au début de son propre message : René ne démarre jamais une compétence de lui-même, et le texte d'un client, même s'il contient « /organiser », ne peut pas en démarrer une. Un mot qui commence par une barre oblique sans nommer de compétence est du texte ordinaire.

## Démarrer une compétence

Il y a deux façons de démarrer une compétence.

- **Taper la commande** au début d'un message, éventuellement suivie d'un objet : `/organiser` suivi d'une demande, puis envoyer le message comme d'habitude.
- **La choisir dans le menu `/`.** Quand la zone de saisie ne contient qu'une barre oblique et le début d'une commande (`/` ou `/o`), le menu « Compétences » s'ouvre au-dessus de la zone. Chaque ligne montre la commande, le titre français de la compétence et sa description. Les touches sont <kbd>↑</kbd> <kbd>↓</kbd> pour choisir, <kbd>Entrée</kbd> ou <kbd>Tab</kbd> pour insérer la commande, <kbd>Échap</kbd> pour fermer ; le menu le rappelle : « ↑ ↓ pour choisir · Entrée ou Tab pour insérer · Échap pour fermer ». Choisir une compétence écrit sa commande et une espace dans la zone de saisie ; la PO peut ajouter un objet, puis envoie.

Le menu dit « Aucune compétence ne correspond. » quand les lettres tapées ne correspondent à aucune commande, et « La liste des compétences ne répond pas. » quand il ne peut pas être chargé.

## La barre de compétence

Tant qu'une compétence est active, une barre au-dessus de la zone de saisie montre le titre et la commande de la compétence, par exemple « Organiser les demandes · /organiser », avec un bouton « Quitter ». Au survol, la barre indique que René suit la méthode de cette compétence, avec ses seuls outils, jusqu'à ce que la PO la quitte. L'étiquette pour les lecteurs d'écran de la barre est « Compétence en cours ».

« Quitter » termine la compétence et René retrouve ses outils habituels. Le bouton attend pendant que René répond ; si la compétence ne peut pas être quittée, la fenêtre dit « La compétence n'a pas pu être quittée : réessayez une fois la réponse terminée. » Quitter `/analyser` ne supprime pas la session d'analyse guidée : elle reste où elle en est et `/analyser` (ou « Reprendre l'analyse » dans Flux) la reprend.

## Les trois compétences

| Commande | Titre | Ce qu'elle fait | Outils utilisables |
|---|---|---|---|
| `/analyser` | « Analyser les retours » | Parcourt les retours pas encore lus, un à un, et propose où ranger chaque besoin ; la PO décide chaque proposition. Voir [/analyser](/fr/assistant/skill-analyser/). | Outils de lecture seulement : get_items, list_items, search |
| `/organiser` | « Organiser les demandes » | Regarde une demande ou les demandes d'un thème et propose un changement à la fois : fusion, déplacement, renommage ou « Pas une demande ». Voir [/organiser](/fr/assistant/skill-organiser/). | get_items, list_items, search, et les outils de proposition : propose_rename, propose_merge, propose_move, propose_delete |
| `/point` | « Point du jour » | Trois paragraphes courts : ce qui a changé depuis la dernière visite de la PO, ce qui attend sa décision, ce qu'il faut surveiller. Voir [/point](/fr/assistant/skill-point/). | get_activity, list_items, count_items, get_items |

Pendant que René travaille, chaque appel apparaît dans la conversation comme une puce, sous son étiquette ([Ce que René lit](/fr/assistant/asking/)). Les outils de proposition n'existent que lorsque les propositions sont activées sur le déploiement ; sans elles, `/organiser` peut lire mais ne peut rien proposer.

## À lire aussi

- [/analyser](/fr/assistant/skill-analyser/) : l'analyse guidée dans la discussion.
- [/organiser](/fr/assistant/skill-organiser/) : ranger les demandes et les thèmes.
- [/point](/fr/assistant/skill-point/) : faire le point.
- [Les propositions](/fr/assistant/proposals/) : la carte que René montre et le fonctionnement de « oui » et « non ».
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : les limites qui valent dans une compétence comme en dehors.
