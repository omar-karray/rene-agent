---
title: "Rédiger une story dans la discussion"
description: "Comment demander une user story ou une fiche de bug à René dans la discussion, ce que montrent les cartes, et où va le brouillon ensuite."
sidebar:
  order: 50
---

La PO peut demander une user story à René sans quitter l'écran où elle se trouve. René la rédige, le fil la montre dans une carte, et elle attend la décision de la PO comme toute story rédigée sur l'écran « Stories ». Un bug reçoit à la place une fiche de bug. Cette page s'adresse à la PO : comment demander, ce que montrent et offrent les cartes, et où va le brouillon ensuite. Une **story** est une user story rédigée à partir d'une demande, vérifiée avec INVEST et estimée ([Stories](/fr/app/stories/)). La compétence `/story` qui fait le travail est sur [/story](/fr/assistant/skill-story/).

## Demander une story

Écrivez un message qui demande une story et nomme la demande. Des formulations qui marchent : « Rédige une story pour la demande … », « Prépare-moi une user story pour … », « Fais un brouillon de story pour … », `/story REQ-<n>`, la suggestion « Rédige une story pour la demande en tête du classement » sur l'écran « Stories », ou « Rédiger la story » dans le panneau d'une demande (il place la commande dans la zone de saisie ; la PO l'envoie). La demande peut être écrite avec sa clé (`REQ-<n>`), citée avec `@`, être le sujet de la conversation, ou être l'objet sélectionné à l'écran ([Poser une question à René](/fr/assistant/asking/#mentionner-un-objet)).

Règles que le code applique, quoi que veuille le modèle :

- **Le propre message de la PO doit la demander.** Un texte lu dans un message de client ne peut jamais déclencher un brouillon. Interroger sur les stories (« quelles stories attendent ? ») n'est pas en demander une.
- **Une story par message.**
- **La demande doit être une demande que la PO a nommée, qu'elle avait à l'écran, ou que René a trouvée dans le classement avant de lire un texte client.**
- **Un bug reçoit une fiche de bug, pas une story** (sections suivantes).
- **Une demande sans besoin exploitable n'a pas de story** : quand tous les retours qui la fondent sont signalés ou qu'elle n'en a aucun, René le dit et ne rédige rien.

Quand la PO nomme une demande sans demander de story, René peut en proposer une en une phrase. Une réponse courte ensuite, « oui » (ou « vas-y », « ok », « fais-le »), demande la story de cette demande, et rien d'autre.

**Un brouillon attend déjà.** René le montre de nouveau, avec la ligne « Une story attend déjà votre validation pour REQ-<n> : la voici. Souhaitez-vous plutôt que j'en rédige une autre ? ». Le « oui » de la PO, ou « une autre story », rédige une seconde story à côté, avec la ligne « Je rédige une autre story pour REQ-<n>… ».

Pendant que René rédige, la fenêtre affiche « Rédaction de la story… » avec les étapes « lecture de la demande », « premier jet », « relecture INVEST », « correction » et « estimation ». Cela prend environ une minute. Si le modèle est injoignable ou sa réponse invalide, René dit que la rédaction a échoué et rien n'est créé.

<!-- screen: app-chat-window.png -->

## La carte de story

La carte apparaît sous la réponse de René, qui présente la story en une phrase ou deux sans la récrire. Le code écrit une ligne au-dessus de la carte : « La story US-<n> est prête : elle attend votre validation. » La carte montre la story entière, telle qu'enregistrée, pour que la PO lise chaque ligne avant de décider :

- le titre, une puce qui nomme le modèle et l'exécution (les mots sont ceux de René, en violet), et un badge d'état ;
- la phrase « En tant que » … « je veux » … « afin que » … ;
- « Critères d'acceptation », chacun avec « Étant donné », « quand », « alors » ;
- « Hors périmètre », « Dépendances » et « Questions ouvertes » quand ils ont un contenu ;
- « Preuves (retours clients) » : les identifiants des retours qui fondent la story, chacun ouvrant le message dans le panneau latéral ;
- la ligne « Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » tant qu'elle attend, et une note de ce que l'envoi emporte (la story part avec ses critères et son estimation).

Le pied de carte tient en une rangée :

| Bouton | Ce qu'il fait |
|---|---|
| « Valider tel quel » ; « Envoi dans Plane… » pendant l'opération | Valide la story sans modification : elle devient un élément de travail dans Plane. C'est le clic de la PO elle-même ; René n'a aucun moyen de le faire. |
| « Modifier » | Ouvre la story dans le panneau latéral, à côté de la discussion, en mode modification, pour corriger ses mots, lire les contrôles (INVEST, estimation) et voir l'aperçu Plane. La discussion ne modifie jamais les mots dans la carte. |
| « Régénérer » | René récrit la story à partir des mêmes preuves ; la carte affiche « René la réécrit » et la ligne « Je réécris US-<n>… », et rien n'est envoyé d'ici là. |
| « ··· » | Ouvre deux autres choix : « Laisser de côté » (indication : « Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez. ») et « Supprimer » (indication : « Annulable depuis le fil ou Stories. »). |

Une carte que la PO a décidée se referme sur place et montre son état sur son en-tête :

| État | En-tête | Bouton |
|---|---|---|
| En modification | « En modification », avec la ligne « Je vous laisse la main sur US-<n>, dans le panneau. Je suis là si une phrase vous résiste. » | « Ouvrir le panneau » |
| Mise de côté | « De côté » | « Reprendre » (la reprendre : elle attend de nouveau sa validation) |
| Supprimée | « Supprimée » | « Annuler » (la remet) |
| Envoyée | son statut dans Plane | – |

La réaction de René est une ligne dans le fil au moment du clic : « US-<n> est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez. », « C'est fait : la story US-<n> est supprimée. Vous pouvez la remettre avec « Annuler ». », « C'est envoyé : la story US-<n> est dans Plane, CAD-<n>. », etc. Le clic sur la carte ne dessine pas de bulle.

Une seconde décision depuis un autre endroit est refusée avec « Cette story n'attend plus cette décision : elle a déjà été validée, laissée de côté ou envoyée. » La carte affiche « Chargement de la story… » pendant son chargement.

**Modifier, laisser de côté et supprimer en mots.** La PO peut aussi demander à René : « change le titre », « garde-la de côté », « supprime le brouillon ». René répond par une carte de proposition (« En attente de votre décision : modifier la story US-<n> (le titre). », « … laisser la story US-<n> de côté. », « … supprimer la story US-<n>. ») que la PO décide. Voir [/story](/fr/assistant/skill-story/).

## Un bug reçoit une fiche de bug

Une demande de bug n'a pas de user story : elle passe par le triage par gravité ([Bugs](/fr/app/bugs/)). Quand la PO demande sa story (« rédige la fiche du bug … », ou « Rédiger la fiche » dans le panneau de la demande), René rédige une **fiche de bug** et sa carte apparaît sous sa réponse : « La fiche du bug REQ-<n> est prête : elle attend votre validation. »

La carte de fiche montre les champs « Titre », « Impact », « Étapes pour reproduire » (« Étape 1 », … chacune avec une citation de client qui reste telle quelle : « Les mots des clients restent tels quels. »), « Attendu », « Constaté », « Module », « Comptes » et « Preuves ». Elle montre aussi la gravité en double quand la PO a fixé la sienne : « Gravité du code : S2 » et « La vôtre : S1 », et la priorité que l'élément de travail aura dans Plane (« Priorité haute »).

| Bouton | Ce qu'il fait |
|---|---|
| « Valider et envoyer dans Plane » | Envoie la fiche dans Plane comme élément de travail. Le clic de la PO seulement. Après un envoi échoué, « Réessayer l'envoi ». |
| « Modifier » | Modifie les champs de la fiche dans la carte elle-même (« Enregistrer », « Annuler »). Les mots des clients ne se modifient pas. |
| « ··· » | « Régénérer » (une nouvelle rédaction à partir des mêmes retours), « Laisser de côté » (puis « Reprendre »), « Supprimer » (puis « Annuler »). Une fiche déjà envoyée dans Plane ne se supprime pas. |

Les lignes de René reprennent celles de la story : « C'est envoyé : le bug REQ-<n> est dans Plane, CAD-<n> (priorité haute). », « La fiche du bug REQ-<n> est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez. ». Si la PO demande à René de l'envoyer, il répond que l'envoi est son clic sur « Valider et envoyer dans Plane ».

## De la carte à l'écran Stories

Une story ou une fiche de bug rédigée dans la discussion est le même objet qu'une story rédigée sur l'écran « Stories ». Elle apparaît aussitôt dans la vue « Pour vous » de « Stories », avec son verdict INVEST et ses points, et y attend la relecture. Les autres vues sont « Envoyées » (envoyées dans Plane), « De côté » et « Toutes ». La PO peut aussi ouvrir la story depuis la discussion dans le panneau latéral ou sur sa propre page. Modifier les mots, régénérer, laisser de côté, supprimer et valider fonctionnent de la même façon aux deux endroits, et la validation reste l'unique porte vers Plane : le workflow de la story se met en pause jusqu'à la réponse de la PO, et aucun outil de l'assistant ne crée d'élément de travail. Une fois que la demande a une story estimée, ses points remplacent la taille T-shirt de René comme Effort dans le plan.

## À lire aussi

- [/story](/fr/assistant/skill-story/) : la compétence derrière les brouillons.
- [Stories](/fr/app/stories/) : l'écran de relecture, les contrôles, l'aperçu Plane et que faire quand l'envoi échoue.
- [Bugs et fiches de bug](/fr/app/bugs/) : le triage et la fiche de bug.
- [Les stories : INVEST, estimation, approbation](/fr/method/stories/) : les règles derrière les contrôles.
- [Poser une question à René](/fr/assistant/asking/) : mentions, sujet et vérification d'une réponse.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : pourquoi une story n'atteint jamais Plane sans la PO.
