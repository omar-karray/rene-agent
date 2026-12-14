---
title: "Vos modifications et celles de René"
description: "Comment René distingue les mots de la PO des siens : les deux couleurs et marques, la modification marquée, où modifier, « C'est fait » et « Annuler », et comment René entend un changement."
sidebar:
  order: 35
---

Deux auteurs se partagent chaque écran de René App : René, qui écrit les titres, les lectures, les explications et les brouillons, et la PO, qui les corrige. Les écrans ne les confondent jamais. Cette page explique comment savoir qui a écrit quoi, comment modifier, et ce qu'il advient d'une modification ensuite. Les libellés sont ceux du produit.

## Deux couleurs, deux marques

| Auteur | Couleur | Marque | Pastille |
|---|---|---|---|
| René | violet | la marque de René, le huit | « René » |
| La PO | un vert-jaune pâle | un pictogramme de personne | « Vous » |

Les mots de René sont violets et portent la marque de René. Les mots de la PO portent la couleur de la PO et la marque de personne, et la pastille dit « Vous ». Une info-bulle sur la marque dit ce qui a été fait : « Renommé par vous » sur un titre que la PO a renommé, « Modifié par vous », « Reformulé par vous » sur un besoin que la PO a reformulé.

La marque va à celui qui a écrit les **mots finaux**. Un texte de René reste à René. Une proposition de René dans la conversation que la PO a acceptée telle quelle reste à René. La marque passe à la PO seulement quand la PO a tapé les mots elle-même, ou a modifié la proposition de René avant de l'appliquer. Un changement fait par la PO ne ressemble jamais à du René.

La même règle marque une valeur que la PO a fixée, comme l'Impact d'une demande dans le plan : « fixé par la PO » s'affiche à côté, et à côté d'un titre généré par René, « titre généré : … » rappelle les mots de René ([Ajuster le plan](/fr/app/adjusting-the-plan/)).

## La modification marquée

Quand la PO modifie un texte écrit par René, les mots des deux auteurs restent lisibles dans un seul texte. Les mots de René gardent leur violet. Les mots ajoutés par la PO sont posés sur la couleur de la PO. Les mots que la PO a retirés restent visibles comme retirés. Les technologies d'assistance disent la même chose : « ajouté par vous », « retiré », « fin », et un résumé comme « Écrit par vous. » quand il ne reste aucun mot de René, ou « n mots de vous » sur un texte que les deux se partagent.

On le voit sur la phrase d'un besoin reformulé, et sur chaque partie de story que la PO a modifiée, où les changements de la PO apparaissent dans le texte de René.

## Où modifier

**Les modifications se font dans le panneau latéral**, jamais dans une ligne de tableau ni dans une carte. Une ligne ou une carte ouvre l'objet dans [le panneau latéral](/fr/app/side-panel/) ; les commandes de modification s'y trouvent.

- **Un titre.** Le titre d'une demande ou le nom d'un thème a un crayon à côté dans le titre du panneau (« Renommer la demande », « Renommer le thème »). Cliquez : le titre devient un champ. L'indication sous le champ dit « Entrée enregistre · Échap annule » : Entrée enregistre, Échap laisse le titre comme il était. Un titre ne peut pas être vide et a une longueur maximale ; le champ le dit.
- **Un besoin.** Un crayon « Reformuler » le reformule ; le menu « ⋯ » le scinde, le fusionne, le met de côté ou le supprime, et « Ajouter un besoin » en ajoute un que René n'a pas lu.
- **Une demande, un thème, un retour, un bug.** Changer le type d'une demande, fusionner ou supprimer un thème, créer un thème, sortir un retour de l'analyse, fixer la gravité et le statut d'un bug. [Corriger l'analyse](/fr/app/changing-the-analysis/) liste chaque opération et ses refus, et [Bugs et fiches de bug](/fr/app/bugs/) traite d'un bug.
- **Une story.** Chaque partie d'une story (titre, phrase, chaque critère, chaque élément de liste, points) a un crayon ; le champ prend la place du texte, avec la modification marquée. <kbd>Entrée</kbd> enregistre cette partie, <kbd>Échap</kbd> l'annule ([Stories](/fr/app/stories/)). « Modifier » sur la carte de René dans la conversation ouvre la story dans le panneau, sur le crayon du titre.

## « C'est fait » et « Annuler »

Après une modification faite dans le panneau, une ligne discrète apparaît en haut du panneau : « C'est fait : … », qui dit en mots ce qui a changé, par exemple qu'un thème a été fusionné et combien de demandes ont été déplacées. À côté, « Annuler » remet tout comme avant : la ligne dit alors « C'est annulé : tout est revenu comme avant. » « Masquer » cache la ligne. La ligne reste au-dessus de l'objet parce que la modification a pu retirer ce sur quoi elle portait, comme un besoin supprimé ou un thème fusionné.

Chaque modification est aussi dans l'historique de l'objet, sous « Détails », dans « Historique », où « Annuler » reste disponible. L'historique dit qui a fait chaque changement (la PO, René avec l'accord de la PO, ou une analyse) et où (à l'écran, dans la conversation, par un traitement). Le compte dit « aucune modification » ou « n modifications ».

## La PO et René utilisent les mêmes opérations

Une modification faite à la main et une proposition de René dans la conversation sont la même opération : mêmes vérifications, même historique, même annulation. La proposition de René ne s'applique que si la PO accepte la carte. La PO peut annuler l'une comme l'autre.

## René entend votre changement

Quand la PO change quelque chose hors de la conversation avec René, René le remarque. À son tour suivant, il lit le changement comme une note et, si la conversation est ouverte, une courte ligne de lui apparaît dans le fil, écrite par le code à partir de clés et de nombres seulement, jamais de mots de clients. Il peut alors répondre sur le nouvel état sans qu'on le lui dise. Voir [Travailler avec René](/fr/assistant/working-together/).

## À lire aussi

- [Lire un écran](/fr/app/reading-a-screen/) : les marques, les pastilles et les identifiants de preuve.
- [René au travail](/fr/app/rene-at-work/) : ce que l'on voit pendant que René écrit.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : toutes les opérations sur les besoins, demandes, thèmes et retours.
