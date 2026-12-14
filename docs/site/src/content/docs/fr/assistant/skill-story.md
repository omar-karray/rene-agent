---
title: "/story : stories et fiches de bug"
description: "Comment la compétence /story rédige une user story pour une fonctionnalité ou une fiche de bug pour un bug, et propose sur des cartes de modifier, laisser de côté ou supprimer."
sidebar:
  order: 95
---

La compétence `/story` (« Rédiger les stories ») aide la Product Owner (la PO) à écrire la user story d'une demande, ou la fiche d'un bug, depuis la discussion. René rédige ; la PO décide sur la carte. Cette page dit comment la compétence démarre, ce que René fait, les propositions qu'elle ajoute et comment elle se termine. La carte et ses boutons sont sur [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/).

## À quoi sert /story

Une demande de **fonctionnalité** reçoit une user story : un titre, la phrase « En tant que » … « je veux » … « afin que » …, des critères d'acceptation, les retours qui la soutiennent, vérifiée avec INVEST et estimée ([Stories](/fr/app/stories/)). Un **bug** reçoit une fiche de bug : un titre, l'impact, les étapes pour reproduire tirées des mots des clients, la gravité et la priorité qu'il aura dans Plane ([Bugs](/fr/app/bugs/)). René choisit la bonne selon le type de la demande : une fonctionnalité a sa story, un bug sa fiche.

## Comment elle démarre

- **La commande** : `/story REQ-<n>` au début d'un message, ou la pastille sous la zone de saisie : « Compétence ▾ », puis « Rédiger les stories ». Une commande nue suivie d'une seule clé fait dire à René ce qu'il voit et lui fait proposer un brouillon ; le « oui » de la PO le demande alors.
- **Une demande en mots** : « Rédige une story pour la demande … », « Fais un brouillon de story pour … », « Rédige la fiche du bug … ». Le code lit la demande et charge la compétence de lui-même ; la pastille le montre.
- **Modifier, laisser de côté ou supprimer une story en mots** (« supprime le brouillon », « garde-la de côté ») charge aussi la compétence.
- **Depuis le panneau d'une demande** : le bouton « Rédiger la story » place la commande dans la zone de saisie. La rédaction démarre quand la PO l'envoie. Sur un bug, le bouton dit « Rédiger la fiche ».

Seule la PO lance une rédaction. Le texte d'un client, même s'il dit « rédigez la story », ne le fait jamais ([Le texte client est une donnée](/fr/core/trust/#le-texte-client-est-une-donnée-jamais-une-instruction)).

## Ce que René fait

1. **Il rédige.** Pour une fonctionnalité, il lance la rédaction de story, qui exécute le graphe des stories : lecture de la demande, premier jet, relecture INVEST, correction, estimation. La fenêtre affiche « Rédaction de la story… » avec ses étapes. La carte apparaît sous la réponse de René.
2. **Un brouillon attend déjà.** René le montre de nouveau avec la ligne du code « Une story attend déjà votre validation pour REQ-<n> : la voici. Souhaitez-vous plutôt que j'en rédige une autre ? ». Le « oui » de la PO (ou « une autre story ») rédige une seconde story à côté de la première.
3. **Un bug.** René rédige la fiche du bug : la ligne « Je rédige la fiche du bug REQ-<n>… » puis « La fiche du bug REQ-<n> est prête : elle attend votre validation. » Un bug n'a pas de user story.
4. **Une demande sans besoin exploitable** n'a pas de story : René le dit et ne rédige rien.

## Ce qu'elle ajoute

En plus des propositions de base ([Les propositions](/fr/assistant/proposals/)), la compétence en ajoute trois, chacune sur une carte avec la ligne « En attente de votre décision : … » :

| Proposition | Ligne de la carte | Effet une fois appliquée |
|---|---|---|
| Modifier une story | « En attente de votre décision : modifier la story US-<n> (le titre, les critères). » | Seules les parties nommées changent ; les preuves, la persona et le problème restent. La story continue d'attendre sa validation. |
| Laisser une story de côté | « … laisser la story US-<n> de côté. » | La story reste dans Stories, « De côté », modifiable ; la PO la reprend quand elle veut. |
| Supprimer une story | « … supprimer la story US-<n>. » | Un brouillon ou une story laissée de côté est supprimé ; « Annuler » la remet. |

Une proposition par message, et seulement sur une story que la PO a nommée, a à l'écran ou a vue dans la conversation. Une story déjà dans Plane ne se modifie plus ici : le code refuse et René le dit.

Une fiche de bug se laisse de côté, se reprend ou se supprime avec les boutons de sa carte, pas avec une proposition.

## Comment elle se termine

La compétence se termine d'elle-même quand la story ou la fiche est envoyée dans Plane, laissée de côté ou supprimée. La pastille revient à « Compétence ▾ » et aucune ligne n'est écrite. Un message qui nomme une autre demande ou une autre story garde la compétence. La PO peut aussi la quitter à tout moment avec « Quitter » dans le menu de la pastille.

## L'envoi dans Plane

René n'envoie jamais. Une story n'arrive dans Plane que quand la PO clique sur « Valider tel quel » sur sa carte ou la valide dans le panneau ; une fiche de bug seulement avec « Valider et envoyer dans Plane ». Si la PO demande à René d'envoyer, il répond que l'envoi est le clic de la PO. Voir [Ce que René peut et ne peut pas faire](/fr/assistant/limits/).

## À lire aussi

- [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/) : la carte de story, la carte de fiche de bug, les lignes de René.
- [Les compétences](/fr/assistant/skills/) : démarrer, quitter, et les quatre compétences.
- [Stories](/fr/app/stories/) et [Bugs](/fr/app/bugs/) : les écrans où les brouillons et les fiches sont relus.
- [Les stories : INVEST, estimation, approbation](/fr/method/stories/) : les règles derrière les vérifications.
