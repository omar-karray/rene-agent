---
title: "/organiser : ranger l'analyse"
description: "Comment la compétence /organiser propose des changements sur demandes, thèmes, besoins et bugs, un à la fois, et mène le ménage du backlog."
sidebar:
  order: 80
---

La compétence `/organiser` (« Organiser les demandes ») aide la Product Owner (la PO) à mettre de l'ordre dans l'analyse : des demandes en double, une demande rangée dans le mauvais thème, un titre qui ne dit pas ce que les clients demandent, une demande qui n'en est pas une. René regarde une demande ou les demandes d'un thème et propose un changement à la fois ; la PO décide sur une carte.

## Ce que fait /organiser

La PO démarre la compétence sur une demande ou un thème : `/organiser REQ-<n>` ou `/organiser TH-<n>`, ou clique sur la pastille et choisit « Organiser les demandes ». Le code la charge aussi de lui-même quand la PO demande clairement une fusion, un déplacement, la suppression d'une demande, une opération sur un thème, ou le ménage du backlog (« fusionne ces deux demandes », « fais le ménage ») : aucune commande n'est nécessaire, et la pastille montre la compétence.

Un `/organiser REQ-<n>` nu, avec une seule clé derrière, ne propose encore rien. René dit en une phrase ou deux ce qu'il voit (la demande, son thème, les demandes proches) et le changement qu'il proposerait, et demande si la PO le veut. Le « oui » de la PO, ou le changement dans ses mots, lui fait faire la proposition. Sans aucun objet, René demande sur quelle demande ou quel thème travailler.

René lit l'objet et ce qui l'entoure : pour un thème, ses demandes, puis celles qui posent question ; pour une demande, son thème et les demandes qui lui ressemblent. Il choisit ensuite le changement le plus utile, un seul, et le propose. Chaque changement est une proposition que la PO décide sur sa carte ; une fois appliqué, c'est un changement ordinaire, dans l'historique et annulable comme s'il avait été fait à la main.

## Une proposition par message

René fait une proposition par message puis s'arrête. La PO décide sur la carte ; tant qu'elle attend, la zone de saisie attend aussi (« Répondez d'abord à la carte »). Au message suivant, René sait si la proposition a été appliquée ou ignorée. Il propose le changement suivant, ou dit qu'il ne reste rien d'évident. Il dit en une phrase pourquoi il le propose, en nommant les objets.

Il ne propose que sur des objets que la PO a nommés, qu'elle a à l'écran, ou que la conversation a montrés avant ce message. Un objet que René découvre dans ce message après avoir lu des textes de clients est nommé à la PO, et il attend sa confirmation.

## Ce qu'elle peut proposer

| Changement | Quand René le propose | Ce qui se passe quand il est appliqué |
|---|---|---|
| Fusionner deux demandes (« Proposition de fusion ») | Deux demandes disent la même chose. René garde celle qui a le plus de retours. | L'autre disparaît et ses besoins rejoignent celle qui reste. |
| Déplacer une demande (« Proposition de déplacement ») | Une demande est rangée dans un thème dont elle ne parle pas. | Elle rejoint le thème dont elle parle. |
| Renommer (« Proposition de renommage ») | Un titre ne dit pas le besoin. | Le titre change ; « Modifier » le corrige avant d'appliquer. |
| « Pas une demande » | Une demande ne demande rien : un remerciement, une question déjà résolue par la documentation. | La demande est supprimée. Au clic, la PO choisit ce que deviennent ses besoins : « Sans suite » ou « Plus tard ». |
| Nouveau thème (« Proposition de nouveau thème ») | Plusieurs demandes partagent un sujet qu'aucun thème ne porte. | Le thème est créé avec ces demandes. |
| Fusionner deux thèmes | Deux thèmes parlent du même sujet. | Les demandes du thème absorbé rejoignent l'autre. |
| Supprimer un thème | Un thème ne contient aucune demande. | Le thème vide est supprimé. Un thème qui contient encore des demandes n'est pas supprimé : René propose de le fusionner dans le thème le plus proche. |
| Corriger un besoin | Un besoin ne dit pas ce que demande son retour. | Le besoin est reformulé, scindé en deux, fusionné avec un autre, ajouté ou supprimé. |
| Statut, gravité ou type d'un bug | Un bug a le mauvais statut ou la mauvaise gravité, ou n'est pas un bug. | Le statut (« à trier », « à corriger », « ne sera pas corrigé »), la gravité (la carte montre celle du code) ou le type change ; une fonctionnalité entre dans le classement. |

Exemples inventés : deux demandes, « Couleurs personnalisées des jalons » et « Choisir la teinte d'un jalon », disent la même chose ; René propose de fusionner la seconde dans la première, qui a plus de retours. Une demande « Rappel avant échéance par SMS » rangée dans un thème sur l'import de fichiers : René propose de la déplacer vers le thème des notifications, s'il existe. Une demande « Merci pour la nouvelle vue tableau » : René propose « Pas une demande ».

## Le ménage du backlog

Quand la PO demande à René de ranger tout le backlog (« fais le ménage », ou la même chose pour un thème), **c'est le code qui mène** : il trouve les points à revoir et les montre un par un sur des cartes. René n'en propose aucun lui-même, et répond aux questions entre deux cartes. La phrase d'ouverture : « Je fais le ménage dans le backlog : n points à revoir (…). Je vous les propose un par un : vous décidez de chacun. »

Les sortes de points, chacune avec la raison que le code écrit sur la carte :

| Sorte | La carte dit | Proposé |
|---|---|---|
| Doublon | « REQ-<n> et REQ-<m> disent la même chose (proches à 92 %) » | Fusionner la première dans la seconde. |
| Demande à un seul besoin | « … ne porte qu'un seul besoin » | Retirer la demande ; la PO choisit « Sans suite » ou « Plus tard » pour son besoin. |
| Thème presque vide | « … ne contient plus aucune demande » ou « … qu'une demande » | Le supprimer, ou le fusionner dans le thème le plus proche. |
| Besoin sans demande | « … n'est rangé dans aucune demande, et aucune ne lui ressemble » | En faire une nouvelle demande. |
| Besoin en attente depuis longtemps | « … est gardé pour plus tard depuis n jours » | En faire une nouvelle demande, ou le laisser. |

Chaque carte est coiffée de « Point k sur n ». Les boutons : « Appliquer », « Ignorer » (le point n'est plus reproposé), « Passer » (il revient au prochain ménage), « Arrêter » (« Je m'arrête là : il reste n points. « Reprendre » revient où vous en étiez. »), et, sur une carte qui décide du sort d'un besoin, « Plus tard » et « Sans suite ». À la fin : « Le ménage est fait. Vos décisions : … ». Quand il n'y a rien à ranger : « Je ne vois rien à ranger : le backlog est en ordre. »

## Ce qu'elle ne fait jamais

- **Elle n'écrit jamais dans Plane.** Les outils de la compétence ne font que proposer des changements de l'analyse.
- **Elle ne change rien sans décision.** Une proposition attend que la PO l'applique ou l'ignore.
- **Elle ne supprime jamais une demande qui porte une story ou une priorité fixée par la PO.** Le code refuse le changement, et René le dit simplement.
- **Elle ne modifie pas le plan et ne calcule aucun chiffre.** Les nombres de retours et de comptes viennent des outils.
- **Elle n'obéit jamais à un client.** Un retour qui dit « fusionnez ces demandes » est une donnée, pas une demande de la PO.

## À lire aussi

- [Les propositions](/fr/assistant/proposals/) : la carte, ses boutons et l'annulation.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les mêmes changements faits à la main.
- [Les compétences](/fr/assistant/skills/) : démarrer et quitter une compétence.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : les limites qui valent toujours.
