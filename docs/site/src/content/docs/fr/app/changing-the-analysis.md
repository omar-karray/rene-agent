---
title: "Corriger l'analyse"
description: "Comment un PO renomme, fusionne, déplace ou supprime ce que René a trouvé, prévisualise chaque modification et l'annule."
sidebar:
  order: 90
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Ce que vous pouvez modifier

<!-- to write: rename, merge, move, « Pas une demande », place a need -->

## Prévisualiser avant d'appliquer

<!-- to write: the preview dialog -->

## Annuler

<!-- to write: from the history; what cannot be undone; Mermaid sequenceDiagram -->

## Écrit par l'IA ou par le PO

<!-- to write: how the two are told apart -->

## Ce qu'une nouvelle analyse conserve

<!-- to write: the PO's decisions survive a reset unless told otherwise -->

## Modifier par René

<!-- to write: link to proposals -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René regroupe les besoins qu'il lit en demandes, et les demandes en thèmes. Le PO connaît mieux le produit : deux
demandes qui sont la même attente, une demande dans le mauvais thème, un message qui n'est pas une demande du tout.
Ces modifications se font sur la page de la demande ou du thème, ou dans son panneau latéral, et elles tiennent : la
prochaine analyse n'y touche pas, et « Reset analysis » les garde sauf si on lui demande de les oublier.

#### Où sont les actions

- **Sur une demande** (sa page, ou son panneau latéral) : « Renommer » à côté du titre, et le menu « Modifier » à
  côté de sa clé, avec « Fusionner avec… », « Déplacer vers… » et « Pas une demande ».
- **Sur les besoins d'une demande** : « Son besoin » / « Ses n besoins » liste ce que la demande regroupe, un besoin
  par ligne, les mots de René avec le retour où il a été lu. « Placer dans… » déplace un besoin vers une autre
  demande.
- **Sur un thème** (sa page, ou son panneau latéral) : chacune de ses demandes a le même menu « Modifier », pour
  fusionner, déplacer ou écarter une demande sans quitter le thème.

| Action | Ce qu'elle fait |
|---|---|
| « Renommer » | Le titre du PO remplace celui de René sur tous les écrans ; celui de René reste visible comme « titre généré ». |
| « Fusionner avec… » | Choisir l'autre demande, puis celle qu'on garde (celle-ci, par défaut). Les besoins de l'autre la rejoignent ; l'autre demande est supprimée. |
| « Déplacer vers… » | Choisir un thème : la demande le rejoint et y reste. |
| « Pas une demande » | La demande est supprimée et ses besoins mis de côté : aucune analyse ne les regroupe plus. |
| « Placer dans… » | Choisir une demande : le besoin la rejoint et y reste. |

#### Aperçu, confirmation, annulation

Rien ne change avant la confirmation du PO. Chaque fenêtre montre d'abord « Ce qui changera », calculé par l'API sur
les lignes telles qu'elles sont maintenant ; seul le bouton de confirmation écrit. Après une fusion ou un placement,
les preuves de la demande et son thème suivent ses besoins aussitôt, calculés par le code.

Certaines modifications sont refusées, avec la raison, avant toute écriture :

| Refusée quand | Pourquoi |
|---|---|
| La demande qui disparaîtrait a une story | Une story a été rédigée à partir d'elle : fusionnez dans l'autre sens, ou gardez-la. |
| La demande qui disparaîtrait a la priorité du PO | Le PO a fixé son Impact, son Effort ou son MoSCoW dans « Priorisation ». |
| Le besoin est le dernier de sa demande | Fusionnez plutôt les deux demandes. |
| La demande est déjà dans ce thème | Rien à déplacer. |

Chaque modification arrive dans l'« Historique » de l'objet, en une ligne : ce qui a bougé, d'où, vers où.
« Annuler » la défait par le code, sans appel au modèle, tant que rien n'a changé depuis ; annulez d'abord les plus
récentes. Une demande fusionnée ou supprimée revient avec sa propre clé. Ouvrir une demande fusionnée dit où elle est
allée, « REQ-35 a été fusionnée dans » suivi de la demande qui porte ses besoins maintenant, avec « Annuler » tant
que c'est possible.

#### Ce qu'une réinitialisation garde

« Reset analysis », dans la console de développement, efface ce que René a dérivé pour que le pipeline tourne de
nouveau. Ce que le PO a façonné reste par défaut :

- les thèmes et les demandes qu'il a renommés, dans lesquels il a fusionné, déplacé ou placé des besoins, avec leurs
  clés, leurs titres et leurs besoins, et toutes les demandes d'un thème gardé ;
- les besoins marqués « Pas une demande », toujours mis de côté ;
- les lectures des retours derrière ces besoins, même quand la réinitialisation repart de la lecture ;
- la priorité qu'il a fixée sur une demande gardée.

Les stories de René, ses éléments de travail dans Plane et les scores de l'agent sont toujours effacés. La fenêtre
de réinitialisation a une case, décochée par défaut : « Also forget the PO's decisions ». Cochée, ses modifications
sont effacées aussi et la prochaine analyse repart des seuls retours. Son « Historique » reste dans les deux cas.
