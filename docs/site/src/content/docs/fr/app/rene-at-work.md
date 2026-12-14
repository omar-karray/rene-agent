---
title: "René au travail"
description: "Ce que voit la PO pendant que René travaille : la marque dans le menu, les lignes en direct dans Flux, la bande du panneau latéral, les cartes brouillon dans Demandes et Analyse, les cellules d'Impact du plan et les stories en rédaction."
sidebar:
  order: 25
---

Quand une analyse, une priorisation ou une rédaction de stories est en cours, René App le montre là où le résultat va atterrir. Rien ne surgit et rien ne bloque l'écran : l'objet sur lequel René travaille porte une petite ligne qui dit ce qu'il fait, puis ce qu'il a trouvé. Cette page liste ce qui apparaît sur chaque écran. Les lignes sont écrites par le code à partir des étapes et des comptes du traitement. Elles disent ce qui est fait, jamais les mots d'un client.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: De l'étape d'un traitement aux écrans
  accDescr: Chaque étape d'un traitement écrit une ligne dans le journal de travail, qui nomme l'objet sur lequel elle travaille. Les écrans lisent le journal en direct et l'affichent comme une marque dans le menu, une ligne sur un retour de Flux, une bande dans le panneau latéral et des cartes brouillon dans les listes.
  runstep[Étape d'un traitement<br/>sur un objet]
  log[Journal de travail]
  nav[Marque dans le menu]
  row[Ligne sur un retour de Flux]
  panel[Bande du panneau latéral]
  cards[Cartes brouillon et cellules]
  runstep --> log
  log --> nav
  log --> row
  log --> panel
  log --> cards
  class runstep step
  class log src
  class nav,row,panel,cards src
```

<figcaption>Chaque étape d'un traitement écrit dans un seul journal ; chaque écran lit la partie qui le concerne.</figcaption>
</figure>

## La marque dans le menu

Pendant qu'un traitement travaille sur les objets d'une page, la marque de René bouge à côté du nom de cette page dans l'en-tête : « Analyse » pour une analyse, « Priorisation » pour une priorisation, « Stories » pour la rédaction de stories. Son info-bulle dit « René travaille sur cette page ». C'est le moyen de retrouver un traitement depuis n'importe quel autre écran.

## Les retours de Flux

Dans « Flux » ([Flux](/fr/app/flux/)), une ligne de retour affiche la ligne de René en direct.

1. **En file** : « en file, 3e sur 12 », quand le retour attend son tour.
2. **Au travail** : l'étape dans ses mots, par exemple « lit le retour », « vérifie les citations », « juge les besoins », « rattache les besoins ». Quand René juge un besoin au regard de la documentation, le résultat est l'étiquette qu'il lui a donnée : « déjà possible », « limite connue », « déjà livré », « défaut » ou « nouveau », avec « documenté » quand il a cité une page, ou « décidé par défaut » quand le code a tranché parce que la réponse de René était inutilisable deux fois.
3. **Fini** : ce qu'il a trouvé, par exemple « 2 besoins, 1 bug trouvé », ou « aucun besoin » ; un message qui contient une question, un compliment ou aucun besoin le dit (« une question », « un compliment », « sans besoin »). Un retour qui a tenté de donner des instructions à René affiche « consigne suspecte écartée ». Une citation qui n'a pas pu être vérifiée est retirée et comptée (« citation retirée »).

Le résultat reste sur la ligne une trentaine de secondes, puis la ligne reprend son aspect habituel.

## La bande du panneau latéral

Quand un objet est ouvert dans [le panneau latéral](/fr/app/side-panel/), une bande sous l'en-tête dit ce que René fait sur cet objet : « travaille sur ce retour », « travaille sur cette demande », « travaille sur ce thème » ou « travaille sur cette story », puis « a fini » quand l'étape se termine, ou « n'a pas pu finir » avec la raison. Les raisons sont courtes : « réponse illisible deux fois », « interrompu », « déjà tranché entre-temps », « étape en échec », « illisible, non chargé ». Une étape en échec ne fait jamais perdre ce qui était déjà enregistré.

## Demandes : les demandes en cours d'écriture

Dans « Demandes », une demande que René est en train d'écrire apparaît comme une carte brouillon avant d'avoir une identité. La carte porte l'étape au fur et à mesure : « écrit la demande », puis « rattache 2 besoins », puis « rapproche du backlog ». Quand le rapprochement se termine, elle dit « au backlog : » suivi de l'élément, ou « rien de proche ». La carte devient alors une ligne normale.

## Analyse : les thèmes en cours de regroupement

Dans « Analyse », des cartes de thème brouillon apparaissent pendant que René regroupe les demandes : « regroupe les demandes », puis « nomme le thème », avec un compte qui dit « 5 réunies ». Quand René range des demandes dans un thème existant, la carte dit « range 3 demandes ici ». Les thèmes fusionnés ou supprimés s'effacent en fondu.

## Priorisation : les cellules d'Impact

Dans le plan, la cellule d'Impact d'une demande que René est en train de juger joue « évalue l'impact », puis montre le résultat : « impact fort, taille M ». Le code calcule le score RICE et le rang une fois les jugements rendus ; la cellule en direct ne montre que le jugement de René ([Le plan](/fr/app/prioritization/)). La proposition MoSCoW de René et son explication d'un rang s'affichent de la même façon (« propose une catégorie MoSCoW », « explique le rang »).

## Les stories en rédaction

Dans « Stories », une story en cours d'écriture montre la chaîne de ses étapes : « rédige la story », « relit la story (INVEST) », « corrige la story », « estime la story ». Le résultat dit « story rédigée », avec le nombre de révisions et les points, et « critères INVEST tenus » ou « à réviser ».

Dans « Demandes » et dans le panneau d'une demande, une story que René rédige pour cette demande montre son étape sur la ligne de la demande et sur la ligne « Stories » du panneau (« rédige la story »), puis la story apparaît sans rechargement. [Demandes](/fr/app/requests/) décrit cette ligne.

## Tout ce qui est montré est en phase

Ce que René écrit n'est pas la seule chose que les écrans suivent. Un changement que la PO fait sur une page, dans le panneau latéral ou dans la discussion, un changement de René, et un changement venu d'un traitement ou d'une autre personne se voient partout, sans rechargement : un besoin rangé depuis le panneau est rangé sur la carte de la discussion et dans Flux ; la ligne d'état du panneau suit la ligne du retour. Les mots d'un besoin que la PO a reformulé sont aussitôt recherchés de nouveau.

## Quand une étape échoue

Une étape qui n'a pas pu finir affiche une marque rouge et sa raison, suivies de « rien n'a changé ». L'objet garde ce qu'il avait.

## À lire aussi

- [Flux](/fr/app/flux/), [Analyse : les thèmes](/fr/app/analysis/), [Demandes](/fr/app/requests/), [Le plan](/fr/app/prioritization/) et [Stories](/fr/app/stories/) : les écrans qui le montrent.
- [Vos modifications et celles de René](/fr/app/your-edits/) : qui a écrit les mots finaux.

## Sous le capot

Le journal de travail et son flux sont décrits sur [René en direct](/fr/core/live/).
