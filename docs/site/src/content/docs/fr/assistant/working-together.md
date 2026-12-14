---
title: "René et vous, sur les mêmes objets"
description: "Les règles de chaque tour : le sujet suit l'écran, une seule voix dans le fil, les cartes se referment sur place, vous et René utilisez les mêmes opérations."
sidebar:
  order: 25
---

La Product Owner (la PO) et René travaillent sur les mêmes objets : retours, besoins, demandes, thèmes, stories et fiches de bug. Cette page liste les règles que la PO ressent à chaque tour de la discussion. Chaque règle est courte et se lit seule. Comment poser une question est sur [Poser une question à René](/fr/assistant/asking/) ; les cartes que René écrit sont sur [Les propositions](/fr/assistant/proposals/).

## Le sujet suit l'écran

Les puces au-dessus de la zone de saisie disent de quoi parle la conversation.

- « Sujet » est la puce pleine : l'unique objet dont parle la conversation. Sa croix le retire.
- « À l'écran » est la puce en pointillés : l'objet que montre le panneau ouvert, quand il n'est pas le sujet. Sa croix empêche René de le recevoir avec les messages suivants, jusqu'à l'ouverture d'un autre objet.

Quand la PO ouvre un objet dans le panneau latéral pendant qu'une conversation tourne, cet objet devient le sujet, dès qu'aucun tour n'est en cours. Un objet écrit comme une clé dans un message, ou choisi avec `@`, devient aussi le sujet. Fermer le panneau efface « À l'écran » ; le sujet reste jusqu'à ce que la PO le retire avec sa croix. René ne change jamais le sujet lui-même, et aucune compétence ne le retient ni ne le verrouille.

## Une seule voix dans le fil

Ce que fait la PO reçoit une réponse de René dans le fil, de sa propre voix, au moment de l'action.

- **Un clic sur une carte ne dessine pas de bulle.** Le clic de la PO (« Appliquer », « Valider tel quel », « Retour suivant · FB-<n> », « Arrêter là ») n'apparaît pas comme un message. La carte se referme sur place et la ligne de René apparaît dessous.
- **Une carte décidée se referme sur place.** Elle se réduit à son en-tête : le titre, le résultat et, tant que le changement peut être annulé, « Annuler ».
- **La ligne de René est écrite par le code.** Après un changement appliqué : « C'est fait : … ». Après un changement ignoré : « Entendu, je laisse tout en l'état : rien n'a changé. » Après l'envoi d'une story : « C'est envoyé : la story US-<n> est dans Plane … ». Chaque ligne nomme les objets par leurs clés seulement.
- **Le code écrit la phrase de la proposition.** Quand René fait une proposition, la première phrase de la réponse est celle du code : « Je vous propose de … ». Le modèle ajoute seulement pourquoi. Un texte du modèle qui nie la carte (« rien n'a changé ») ou la propose de nouveau est refusé.
- **Un accusé de réception reçoit une confirmation.** Quand la PO répond « ok » ou « merci » après une carte décidée, le code répond « C'est noté : … » d'après le journal des modifications, sans appel au modèle.

Ce que la PO a fait ailleurs, hors de la conversation ouverte, apparaît une fois en haut du fil sous « Pendant ce temps », le plus récent d'abord. Chaque ligne a « Masquer cette ligne ». Aucune ligne n'est écrite quand une compétence se charge ou se termine : la pastille de compétence le montre.

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Un clic sur une carte
  accDescr: La PO clique sur un bouton d'une carte du fil. Le code applique le changement et l'enregistre. La ligne de René apparaît dans le fil au moment du clic, et le panneau montre le changement aussitôt.
  participant PO
  participant Card as Carte du fil
  participant Code
  participant Thread as Ligne de René
  participant Panel as Panneau latéral
  PO->>Card: clic, pas de bulle
  Card->>Code: décision
  Code->>Code: applique et enregistre le changement
  Code->>Thread: C'est fait : …
  Code->>Panel: rafraîchit l'objet
  Card-->>PO: se referme sur place, Annuler
```

<figcaption>Le clic est celui de la PO ; la réaction de René et le panneau rafraîchi viennent du code, pas d'un appel au modèle.</figcaption>
</figure>

## Le panneau est l'établi, la discussion est la conversation

Le panneau latéral est l'endroit où l'on lit et modifie un objet ; la discussion est l'endroit où René en parle et propose.

- « Modifier » sur une carte de story ouvre la story dans le panneau latéral, avec le focus sur le crayon du titre. Les mots s'y modifient partie par partie, jamais dans la carte ([Stories](/fr/app/stories/)).
- Une fiche de bug se modifie dans sa carte : « Modifier » y édite les champs sur place.
- Une carte de changement se décide sur la carte elle-même.

Tant qu'une carte du fil attend la PO (une proposition, une carte d'étape de l'analyse guidée, une carte du ménage), « Envoyer » et Entrée sont désactivés, avec la raison « Répondez d'abord à la carte » à côté du bouton. Une story ou une fiche de bug en attente de validation ne bloque pas la zone de saisie : la PO peut demander à René de la corriger dans ses mots.

## Tout reste en phase

La discussion, le panneau et les pages montrent un seul état. Un changement fait sur une page, dans le panneau latéral, dans la discussion (une carte décidée, une étape guidée) ou par René se voit partout aussitôt, sans rechargement : les listes, la ligne d'état et les routes du panneau, le plan, l'historique et les cartes de la discussion relisent les données. Il en va de même d'un changement fait par un traitement ou par une autre personne. Quand René rédige une story, son brouillon se voit dans le panneau de la demande et dans « Demandes » pendant qu'il écrit. Les mots d'un besoin changés par la PO sont aussitôt recherchés de nouveau : la prochaine réponse de René et la carte des routes les lisent déjà.

## Vous et René utilisez les mêmes opérations

Un changement que René propose et un changement que la PO fait à la main sur une page passent par le même service. Les deux sont écrits dans le journal des modifications (« Historique »), les deux peuvent être annulés, et les deux survivent à une nouvelle analyse. Quand la PO change un objet à la main, René l'apprend à son tour suivant : le changement fait partie de ce qu'il lit avant de répondre, donc il ne propose pas ce que la PO vient de faire. Une proposition que le changement de la PO a rendue inutile est marquée « déjà fait par vous ».

## Qui a écrit quoi

Les mots de René sont en violet et portent une puce qui nomme le modèle et l'exécution. Les modifications de la PO elle-même s'affichent dans la couleur de la PO, avec la marque d'une modification faite à la main. Les nombres calculés par le code restent neutres. Voir [Vos modifications et celles de René](/fr/app/your-edits/).

## René en direct sur les objets

Pendant que René travaille sur un retour, une exécution ou un brouillon, les écrans le montrent : une ligne, une bande sur le panneau, une marque dans la navigation. Voir [René au travail](/fr/app/rene-at-work/).

## À lire aussi

- [Poser une question à René](/fr/assistant/asking/) : le sujet, les mentions `@`, comment une réponse est vérifiée.
- [Les propositions](/fr/assistant/proposals/) : la carte, ses boutons, ce qui se passe après la décision.
- [La fenêtre de discussion](/fr/assistant/window/) : la zone de saisie, « Pendant ce temps », la pastille de compétence.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : ce qui demande le clic de la PO.
