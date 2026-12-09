---
title: "Corriger l'analyse"
description: "Comment un PO renomme, fusionne, déplace ou supprime ce que René a trouvé, prévisualise chaque modification et l'annule."
sidebar:
  order: 90
---

René regroupe les besoins qu'il lit en demandes, et les demandes en thèmes. La PO connaît mieux le produit : deux demandes peuvent être la même, une demande peut se trouver dans le mauvais thème, un message peut ne pas être une demande du tout. Cette page s'adresse à la PO. Elle liste les modifications que la PO peut faire à l'analyse, comment chacune est prévisualisée, appliquée et annulée, et ce qu'une nouvelle analyse en conserve.

Une **demande** est une fonctionnalité ou un bug que réclament un ou plusieurs besoins. Un **besoin** est une chose qu'un retour demande. Un **thème** est un groupe de demandes voisines. Les modifications se font sur la page de la demande ou du thème, ou dans son [panneau latéral](/fr/app/side-panel/) ; René peut aussi les proposer dans la discussion ([Modifier par René](#modifier-par-rené)).

## Ce que vous pouvez modifier

| Action | Où | Ce qu'elle fait |
|---|---|---|
| « Renommer » | À côté du titre d'une demande ou d'un thème | Le titre choisi par la PO remplace celui de René sur tous les écrans ; celui de René reste visible sous la forme « titre généré » (demande) ou « libellé généré » (thème). |
| « Fusionner avec… » | Menu « Modifier » d'une demande | Choisissez l'autre demande, puis celle qui est gardée. Les besoins de l'autre la rejoignent, et l'autre demande est supprimée. |
| « Déplacer vers… » | Menu « Modifier » d'une demande | Choisissez un thème : la demande le rejoint et y reste. |
| « Pas une demande » | Menu « Modifier » d'une demande | La demande est supprimée et ses besoins sont mis de côté : aucune analyse ne les regroupera plus. |
| « Placer dans… » | À côté d'un besoin, dans la liste des besoins de la demande | Choisissez une demande : le besoin la rejoint et y reste. |

Le menu « Modifier » (« Modifier l'analyse de … ») se trouve à côté de la clé d'une demande, sur sa page et dans son panneau latéral, et sur chaque demande de la page et du panneau d'un thème : on peut donc fusionner, déplacer ou mettre de côté une demande sans quitter le thème. La liste des besoins s'intitule « Son besoin » ou « Ses n besoins » : elle contient les besoins que René a lus dans les retours et rangés dans la demande (texte d'aide : « Les besoins que René a lus dans les retours et rangés dans cette demande. »), un par ligne, avec le retour d'où chacun vient. Le bouton d'un besoin se nomme « Placer le besoin de … dans une autre demande » pour les technologies d'assistance.

**Renommer.** « Renommer » ouvre un champ, « Nouveau titre » pour une demande ou « Nouveau libellé » pour un thème, avec « Enregistrer » et « Annuler » (la touche <kbd>Échap</kbd> annule). Un titre compte 300 caractères au maximum pour une demande et 200 pour un thème ; le formulaire dit « Le titre est vide. » ou « 300 caractères au plus. » et laisse le bouton d'enregistrement inactif ; un titre identique à celui qui est affiché reçoit « C'est déjà le titre affiché. ». Les boutons se nomment « Renommer la demande » et « Renommer le thème » pour les technologies d'assistance, et « Enregistrement… » s'affiche pendant l'enregistrement du titre. Un renommage s'applique tout de suite et il est consigné ; il n'y a pas d'aperçu séparé.

Un thème peut être renommé, pas fusionné : la PO déplace ses demandes à la place.

## Prévisualiser avant d'appliquer

Fusionner, déplacer, « Pas une demande » et placer ouvrent d'abord une boîte de dialogue. Rien ne change tant que la PO n'a pas confirmé. Les titres des boîtes sont « Fusionner … avec une autre demande », « Déplacer … vers un autre thème », « … n'est pas une demande » et « Placer le besoin de … dans une demande ». Chacune porte une explication :

- fusion : « Les besoins de la demande retirée rejoignent celle que vous gardez ; la demande retirée est supprimée. Une nouvelle analyse garde ce regroupement. »
- déplacement : « La demande rejoint ce thème et y reste après une nouvelle analyse. »
- « Pas une demande » : « La demande est supprimée et ses besoins mis de côté : aucune analyse ne les regroupera plus. « Annuler » dans l'historique la rétablit. »
- rattachement : « Le besoin rejoint cette demande et y reste après une nouvelle analyse. »

La PO choisit l'autre objet avec « Choisir… » dans un menu nommé « Autre demande », « Thème » ou « Demande ». Pour une fusion, « Demande gardée » propose ensuite « Garder … » pour dire laquelle des deux reste. Dès que le choix est complet, la boîte dit « Calcul de ce qui changerait… » puis affiche « Ce qui changera » : une ligne calculée par l'API à partir des lignes telles qu'elles sont maintenant, par exemple une demande fusionnée dans une autre avec le nombre de besoins déplacés, une demande déplacée d'un thème vers un autre, une demande qui n'en est pas une avec le nombre de besoins mis de côté, un besoin qui passe d'une demande à une autre. Les boutons sont « Fusionner », « Déplacer », « Confirmer : pas une demande » et « Placer », et « Annuler » ferme la boîte ; pendant l'écriture ils disent « Application… ».

Certaines modifications sont refusées avant toute écriture, avec la raison dans la boîte :

| Refus | Raison |
|---|---|
| « C'est la même demande. » | Une demande ne peut pas être fusionnée avec elle-même |
| « La demande est déjà dans ce thème. » | Rien à déplacer |
| « C'est le seul besoin de sa demande : fusionnez plutôt les deux demandes. » | Un besoin seul dans sa demande ne peut pas être rangé ailleurs |
| « Une story a été rédigée à partir de cette demande : elle ne peut pas disparaître. » | La demande qui disparaîtrait a une story |
| « Vous avez fixé la priorité de cette demande : elle ne peut pas disparaître. » | La PO a fixé son Impact, son Effort ou son MoSCoW dans « Priorisation » |
| « C'est un bug : sa place vient de sa gravité, pas d'une priorité. » | Un bug a une gravité, pas une priorité |
| « C'est déjà la priorité de cette demande. » | La priorité proposée est la priorité actuelle |
| « Un de ses besoins a été rangé ou mis de côté entre-temps. » | Le besoin n'est plus ouvert |

Si l'analyse a changé entre l'aperçu et la confirmation, rien n'est appliqué : « L'analyse a changé entre l'aperçu et la confirmation : rien n'a été appliqué. » Après une fusion ou un rattachement, les preuves de la demande et son thème suivent ses besoins aussitôt, calculés par le code.

## Annuler

Chaque modification arrive dans l'« Historique » de l'objet touché, sur sa page et dans son panneau. L'introduction dit « Chaque modification faite à la main ou acceptée dans la conversation ; « Annuler » la défait, sans appel au modèle. » Un historique vide dit « Aucune modification pour l'instant. » Chaque entrée montre :

- qui l'a faite : « La PO », « René, accepté par la PO » ou « Une analyse » ;
- où : « à l'écran », « dans la conversation » ou « par un traitement » ;
- quoi : « Renommage », « Fusion », « Déplacement », « Pas une demande », « Rattachement », « Nouvelle lecture », « Priorité » ou « Nouvelle demande », avec la ligne de détail (le titre avant et après, la demande déplacée, le nombre de besoins) ;
- le bouton « Annuler » (« Annulation… » pendant l'opération).

Une annulation est elle-même une entrée : « annule la modification #n », et l'entrée qu'elle défait dit « annulée (#n) ». Le code défait la modification, sans appel au modèle, tant que rien n'a touché les mêmes objets depuis. Sinon l'historique dit pourquoi le bouton ne s'applique pas : « ne s'annule pas », « déjà annulée », « l'objet n'existe plus » ou « modifiée depuis : annulez d'abord les plus récentes ». Si l'historique a été rechargé sous le clic, le message est « Cette modification ne peut plus être annulée : l'historique a été rechargé. »

Une demande fusionnée ou supprimée revient avec sa propre clé. Ouvrir une demande fusionnée dit où elle est passée, « … a été fusionnée dans » suivi de la demande qui détient maintenant ses besoins ; une demande mise de côté dit « … n'est plus une demande : ses besoins sont mis de côté. » Les deux proposent « Annuler » tant que c'est possible, et sinon « « Annuler » ne s'applique plus : … ».

<figure class="diagram">

```mermaid
sequenceDiagram
  accTitle: Une modification, de l'aperçu à l'annulation
  accDescr: La PO demande une modification, l'écran montre ce qui changerait, calculé par l'API. La PO confirme, la modification est écrite et consignée dans l'historique. Plus tard la PO peut l'annuler depuis l'historique, tant que rien n'a touché les mêmes objets.
  actor PO
  participant Screen as Écran
  participant Log as Historique
  PO->>Screen: Choisir fusionner, déplacer, placer ou mettre de côté
  Screen-->>PO: Ce qui changera, calculé par le code
  PO->>Screen: Confirmer
  Screen->>Log: Écrire la modification
  Log-->>PO: Une ligne dans l'historique
  PO->>Log: Annuler depuis l'historique
  Log-->>PO: La modification est défaite, avec sa propre entrée
```

<figcaption>Rien n'est écrit avant la confirmation, et chaque modification écrite s'annule depuis l'historique.</figcaption>
</figure>

## Écrit par l'IA ou par le PO

Deux sortes de texte se côtoient sur ces écrans. Ce que René a écrit (le nom d'un thème, le titre et la description d'une demande) est en violet et porte une puce de provenance avec le modèle et le run. Quand la PO renomme un objet, le nouveau titre est en texte simple avec la marque « fixé par la PO », dont le texte au survol dit « Le titre choisi par la PO : une nouvelle analyse ne le remplace pas. » À côté, la ligne « titre généré : … » (ou « libellé généré : … ») garde l'original de René. [Lire un écran](/fr/app/reading-a-screen/) explique les couleurs.

## Ce qu'une nouvelle analyse conserve

Une nouvelle analyse, et la réinitialisation de l'analyse dans la console développeur ("Reset analysis"), laissent par défaut ce que la PO a façonné. Une réinitialisation garde :

- les thèmes et les demandes que la PO a renommés, dans lesquels elle a fusionné, vers lesquels elle a déplacé ou dans lesquels elle a rangé des besoins, avec leurs titres et leurs besoins, et chaque demande d'un thème gardé ;
- les besoins mis de côté avec « Pas une demande », qui restent de côté ;
- les lectures des retours qui sont derrière ces besoins ;
- la priorité que la PO a fixée sur une demande gardée.

Les stories de René, ses éléments de travail dans Plane et ses scores sont toujours effacés. Une demande gardée dans un thème qui ne l'est pas reste, sans thème, jusqu'à ce que la prochaine analyse la regroupe à nouveau. La boîte de réinitialisation a une case, décochée par défaut, "Also forget the PO's decisions" : cochée, les modifications de la PO sont effacées aussi et la prochaine analyse repart des seuls retours. L'historique reste dans les deux cas. Les boîtes de dialogue le disent en une ligne : « Gardé par « Réinitialiser l'analyse », sauf si la réinitialisation oublie vos décisions. » [Réinitialiser l'analyse](/fr/console/reset-analysis/) décrit le côté console.

## Modifier par René

La PO peut demander à René, dans la discussion, de renommer, fusionner, déplacer ou mettre de côté, et René répond par une carte de **proposition**. La modification n'est pas appliquée tant que la PO n'a pas dit « oui » (ou appuyé sur « Appliquer »). Elle est alors consignée comme « René, accepté par la PO », visible dans le même historique et annulée de la même façon. [Les propositions : « oui » / « non »](/fr/assistant/proposals/) décrit les cartes, et [/organiser : ranger l'analyse](/fr/assistant/skill-organiser/) la compétence qui les propose une à une.

## À lire aussi

- [Les propositions : « oui » / « non »](/fr/assistant/proposals/) : les modifications que René propose dans la discussion.
- [Réinitialiser l'analyse](/fr/console/reset-analysis/) : ce qu'une réinitialisation de la console efface et garde.
- [Analyse : les thèmes](/fr/app/analysis/) : les pages de thème et de demande où vivent ces actions.
- [Modifications et annulation](/fr/core/changes/) : comment fonctionne l'historique des modifications.
