---
title: "Les compétences"
description: "Ce qu'est une compétence, comment en démarrer, en changer et en quitter une, et les quatre compétences que René propose."
sidebar:
  order: 60
---

Une compétence est un mode guidé de la discussion avec René. Cette page explique ce qu'est une compétence, comment elle démarre (par une commande, depuis la pastille sous la zone de saisie, ou par le code de René quand la PO demande clairement ce qu'elle fait), comment elle se termine, et liste les quatre compétences : `/analyser`, `/organiser`, `/point` et `/story`.

## Ce qu'est une compétence

Une compétence est une méthode que René suit pas à pas, avec des outils **ajoutés** à ses actions de base. Chaque compétence a une commande, un titre en français, une description d'une ligne et une liste d'outils. Les actions de base sont toujours là, dans une compétence ou non : renommer, une priorité, ranger un besoin, une nouvelle demande, sortir un retour de l'analyse ou le remettre. Une compétence ajoute les siennes : une fusion, une modification de story, la gravité d'un bug.

**Aucune compétence ne refuse une demande.** Quand la PO demande ce qu'une autre compétence fait, René le propose, et le code charge la bonne compétence. Par exemple, dans « Point du jour », la PO demande de fusionner deux demandes : René propose la fusion et « Organiser les demandes » se charge.

## Démarrer une compétence

- **Taper la commande** au début d'un message, éventuellement suivie d'un objet : `/organiser REQ-<n>`. Une commande nue suivie seulement de clés fait dire à René ce qu'il voit et quel changement il proposerait, puis il demande ; rien n'est proposé avant la réponse de la PO.
- **La choisir dans le menu `/`.** Quand la zone de saisie ne contient qu'une barre oblique et le début d'une commande (`/` ou `/o`), le menu « Compétences » s'ouvre au-dessus. Chaque ligne montre la commande, le titre français de la compétence et sa description. Les touches sont <kbd>↑</kbd> <kbd>↓</kbd> pour choisir, <kbd>Entrée</kbd> ou <kbd>Tab</kbd> pour insérer la commande, <kbd>Échap</kbd> pour fermer. Le menu dit « Aucune compétence ne correspond. » quand les lettres tapées ne correspondent à aucune commande, et « La liste des compétences ne répond pas. » quand il ne peut pas être chargé.
- **Utiliser la pastille.** Sous la zone de saisie, la **pastille de compétence** affiche « Compétence ▾ » quand aucune n'est active, sinon le titre de la compétence active. Son menu, « Compétence de René », liste les compétences et « Quitter ».
- **Laisser le code la charger.** Sur une demande claire, le code charge la bonne compétence : une fusion, un déplacement ou une suppression de demande, une opération sur un thème, ou « fais le ménage » charge « Organiser les demandes » ; une story à rédiger, modifier, laisser de côté ou supprimer charge « Rédiger les stories » ; « analyse FB-<n> » ouvre l'analyse guidée. La pastille montre le changement ; aucune ligne n'est écrite dans le fil.

Seul le propre message de la PO démarre une compétence. Le texte d'un client, même s'il contient « /organiser », ne le fait jamais. Un mot qui commence par une barre oblique sans nommer une compétence est du texte ordinaire.

## La pastille de compétence

La pastille montre la compétence du fil. Son infobulle dit : avec une compétence, René suit sa méthode, avec ses outils en plus des actions de base ; il en change sur une demande claire ; « Quitter » en sort. Sans compétence, il répond avec ses actions de base.

« Quitter » termine la compétence et René revient à ses actions de base. La pastille attend pendant que René répond (« Une réponse est en cours : vous changerez de compétence une fois qu'elle sera finie. »). Si un changement échoue, la pastille dit pourquoi : « La compétence n'a pas changé : une réponse était en cours. Réessayez quand elle sera finie. », « La compétence n'a pas changé : elle n'est plus proposée. » ou « La compétence n'a pas changé. Réessayez dans un instant. »

Une compétence **se termine aussi d'elle-même** sur son propre événement de fin : « Analyser les retours » quand l'analyse est terminée ou arrêtée, « Rédiger les stories » quand la story ou la fiche est envoyée, laissée de côté ou supprimée. Quitter `/analyser` ne supprime pas la session d'analyse guidée : elle reste où elle en est et `/analyser` la reprend.

## Les quatre compétences

| Commande | Titre | Ce qu'elle fait | Ce qu'elle peut proposer en plus des actions de base |
|---|---|---|---|
| `/analyser` | « Analyser les retours » | Parcourt les retours pas encore lus, un à un, en deux étapes : les besoins, puis où va chacun. La PO décide sur les cartes. Voir [/analyser](/fr/assistant/skill-analyser/). | Corriger un besoin ; sortir un retour de l'analyse ou le remettre. |
| `/organiser` | « Organiser les demandes » | Regarde une demande ou un thème et propose un changement à la fois, ou mène le ménage du backlog. Voir [/organiser](/fr/assistant/skill-organiser/). | Fusionner, déplacer, « Pas une demande », créer, fusionner ou supprimer un thème, corriger un besoin, le statut, la gravité ou le type d'un bug. |
| `/point` | « Point du jour » | Trois courts paragraphes : ce qui a changé depuis la dernière visite de la PO, ce qui attend une décision, ce qu'il faut surveiller. Voir [/point](/fr/assistant/skill-point/). | Rien, sauf si la PO le demande. |
| `/story` | « Rédiger les stories » | Rédige la story d'une fonctionnalité ou la fiche d'un bug. Voir [/story](/fr/assistant/skill-story/). | Modifier une story, la laisser de côté, la supprimer ; une fiche de bug. |

Pendant que René travaille, chaque appel s'affiche dans le fil comme une puce sous son étiquette ([Ce que René lit](/fr/assistant/asking/)). Quel outil appartient à quelle compétence, par son nom, est sur la page [Assistant](/fr/console/assistant/) de la console.

## À lire aussi

- [/analyser](/fr/assistant/skill-analyser/) : l'analyse guidée dans la discussion.
- [/organiser](/fr/assistant/skill-organiser/) : ranger demandes et thèmes, et le ménage du backlog.
- [/point](/fr/assistant/skill-point/) : le point du jour.
- [/story](/fr/assistant/skill-story/) : stories et fiches de bug.
- [Les propositions](/fr/assistant/proposals/) : la carte que René montre.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : les limites qui valent dans une compétence comme hors d'elle.
