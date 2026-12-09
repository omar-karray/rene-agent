---
title: "/organiser : ranger l'analyse"
description: "Comment la compétence /organiser propose renommages, fusions et déplacements, une proposition à la fois."
sidebar:
  order: 80
---

La compétence `/organiser` (« Organiser les demandes ») aide la Product Owner (la PO) à mettre de l'ordre dans l'analyse : des demandes en double, une demande rangée dans le mauvais thème, un titre qui ne dit pas ce que les clients demandent, une demande qui n'en est pas une. René regarde une demande ou les demandes d'un thème et propose un changement à la fois ; la PO décide sur une carte.

## Ce que fait /organiser

La PO démarre la compétence sur une demande ou un thème : `/organiser` suivi de l'objet (elle peut aussi choisir l'objet d'abord, puis taper la commande). René lit alors l'objet et ce qui l'entoure :

- Pour un thème, ses demandes, puis celles qui posent question.
- Pour une demande, son thème et les demandes qui lui ressemblent (René cherche parmi les demandes avec les mots de son titre).

René choisit ensuite le changement le plus utile, un seul, et le propose. Si la PO n'a donné aucun objet, René lui demande sur quelle demande ou quel thème travailler, sans appeler d'outil.

René ne change rien lui-même. Chaque changement est une proposition que la PO applique ou ignore sur sa carte ; une fois appliqué, c'est un changement ordinaire, dans l'historique des modifications et annulable comme s'il avait été fait à la main.

## Une proposition par message

René fait une proposition par message puis s'arrête : jamais deux propositions d'affilée sans décision de la PO. La PO décide sur la carte (« Appliquer », « Modifier », « Ignorer ») ou en tapant « oui » ou « non ». Au message suivant, René sait si la proposition a été appliquée ou ignorée. Il propose alors le changement suivant, ou dit qu'il ne reste rien d'évident.

René dit en une phrase pourquoi il propose ce changement, en nommant les objets concernés.

Il ne propose que sur des objets que la PO a nommés, qu'elle a à l'écran, ou que la conversation a montrés avant ce message. Un objet que René découvre dans ce message après avoir lu des textes de clients est nommé à la PO, et il attend sa confirmation avant de proposer dessus.

## Ce qu'elle peut proposer

| Changement | Quand René le propose | Ce qui se passe quand il est appliqué |
|---|---|---|
| Fusion (carte « Proposition de fusion ») | Deux demandes disent la même chose. René garde celle qui a le plus de retours. | L'autre demande disparaît et ses besoins rejoignent celle qui reste. |
| Déplacement (« Proposition de déplacement ») | Une demande est rangée dans un thème dont elle ne parle pas. | La demande rejoint le thème dont elle parle vraiment. |
| Renommage (« Proposition de renommage ») | Le titre d'une demande ou d'un thème ne dit pas le besoin. | Le titre change ; la PO peut le corriger avec « Modifier » avant d'appliquer. |
| « Pas une demande » (« Proposition « Pas une demande » ») | Une demande ne demande rien : un remerciement, une question déjà résolue par la documentation. | La demande quitte l'analyse. |

Exemples inventés : deux demandes, « Couleurs personnalisées des jalons » et « Choisir la teinte d'un jalon », disent la même chose ; René propose de fusionner la seconde dans la première, qui a plus de retours. Une demande « Rappel avant échéance par SMS » rangée dans un thème sur l'import de fichiers : René propose de la déplacer vers le thème des notifications, s'il existe. Une demande « Merci pour la nouvelle vue tableau » : René propose « Pas une demande ».

## Ce qu'elle ne fait jamais

- **Elle n'écrit jamais dans Plane.** Les outils de la compétence ne font que proposer des changements de l'analyse.
- **Elle ne change rien sans décision.** Une proposition attend que la PO l'applique ou l'ignore.
- **Elle ne supprime jamais une demande qui porte une story ou une priorité fixée par la PO.** Le code refuse le changement, et René le dit simplement.
- **Elle ne crée jamais un thème de toutes pièces, ne modifie pas le plan et ne calcule aucun chiffre.** Les nombres de retours et de comptes viennent des outils.
- **Elle n'obéit jamais à un client.** Un retour qui dit « fusionnez ces demandes » est une donnée, pas une demande de la PO.
- **Elle ne marche que là où les propositions sont activées.** Quand elles ne le sont pas, René peut lire et expliquer mais ne peut rien proposer.

## À lire aussi

- [Les propositions](/fr/assistant/proposals/) : la carte, « oui » et « non », et l'annulation.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les mêmes changements faits à la main.
- [Les compétences](/fr/assistant/skills/) : démarrer et quitter une compétence.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : les limites qui valent toujours.
