---
title: "Rédiger une story dans la discussion"
description: "Comment demander une user story à René dans la discussion et où va le brouillon ensuite."
sidebar:
  order: 50
---

La PO peut demander une user story à René sans quitter l'écran où elle se trouve. René la rédige, le fil la montre dans une carte, et elle attend la décision de la PO comme toute story rédigée sur l'écran « Stories ». Cette page s'adresse à la PO : comment demander, ce que la carte montre et propose, et où va le brouillon ensuite. Une **story** est une user story rédigée à partir d'une demande, contrôlée selon INVEST et estimée ([Stories](/fr/app/stories/)).

## Demander une story

Écrivez un message qui demande une story et nomme la demande. Des formulations qui marchent : « Rédige une story pour la demande … », « Prépare-moi une user story pour … », « Fais un brouillon de story pour … », ou la suggestion « Rédige une story pour la demande en tête du classement » sur l'écran « Stories ». La demande peut s'écrire avec sa clé (`REQ-<n>`), se citer avec `@`, être le sujet de la conversation ou l'objet sélectionné à l'écran ([Poser une question à René](/fr/assistant/asking/#mentionner-un-objet)) ; les suggestions d'une demande sélectionnée proposent « Rédige une story pour la demande … ».

Règles que le code applique, quoi que veuille le modèle :

- **Le propre message de la PO doit la demander.** Un texte lu dans un message de client ne peut jamais déclencher un brouillon. Interroger sur les stories (« quelles stories attendent ? ») n'est pas en demander une.
- **Une story par message.**
- **La demande doit être une demande que la PO a nommée, qu'elle avait à l'écran, ou que René a trouvée dans le classement avant de lire un texte de client.**
- **Un bug n'a pas de story.** Un bug passe par le triage par gravité ; René répond cela à la place.
- **Une demande sans besoin exploitable n'a pas de story** : quand tous les retours qui la fondent sont signalés ou qu'elle n'en a aucun, René le dit et ne rédige rien.
- **Une demande qui a déjà un brouillon en attente** renvoie ce brouillon, pas un second.

Quand la PO nomme une demande sans demander de story, René peut en proposer une en une phrase. Une réponse courte ensuite, « oui » (ou « vas-y », « ok », « fais-le »), demande la story de cette demande, et rien d'autre.

Pendant que René rédige, la fenêtre affiche « Rédaction de la story… » avec les étapes « lecture de la demande », « premier jet », « relecture INVEST », « correction » et « estimation ». Cela prend environ une minute. Si le modèle est injoignable ou sa réponse invalide, René dit que la rédaction a échoué et rien n'est créé.

<!-- screen: app-chat-window.png -->

## La carte de story

La carte apparaît sous la réponse de René, qui présente la story en une phrase ou deux sans la réécrire. Elle montre la story entière, telle qu'enregistrée, pour que la PO lise chaque ligne avant de décider :

- le titre, une puce qui nomme le modèle et le run (les mots sont ceux de René, en violet), et un badge d'état (« Brouillon : attend votre décision » tant qu'elle attend) ;
- la phrase « En tant que » … « je veux » … « afin que » … ;
- « Critères d'acceptation », chacun avec « Étant donné », « quand », « alors » ;
- « Hors périmètre », « Dépendances » et « Questions ouvertes » quand ils ont un contenu ;
- « Preuves (retours clients) » : les ids des retours qui fondent la story, chacun ouvrant le message dans le panneau latéral ;
- la ligne « Brouillon en attente de votre décision. Relisez-le en entier : la story ne part dans Plane qu'à la validation. » tant qu'elle attend.

Trois boutons se trouvent dessous :

| Bouton | Ce qu'il fait |
|---|---|
| « Ouvrir dans l'éditeur » | Ouvre la story dans le panneau latéral, à côté de la discussion, pour corriger ses mots, lire les contrôles (INVEST, estimation) et voir l'aperçu Plane. La page ne bouge pas. |
| « Valider tel quel » ; « Envoi dans Plane… » pendant l'envoi | Valide la story sans modification : elle devient un élément de travail dans Plane. La carte dit alors « Envoyée dans Plane : CAD-<n> ». C'est le propre clic de la PO ; René n'a aucun moyen de le faire. |
| « Rejeter » ; « Rejet… » pendant le rejet | Rejette la story : « Story rejetée : rien n'a été envoyé dans Plane. » |

La carte affiche « Chargement de la story… » pendant son chargement. Une seconde décision depuis un autre endroit est refusée par « Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée. »

## De la carte à l'écran Stories

Une story rédigée dans la discussion est le même objet qu'une story rédigée sur l'écran « Stories ». Elle apparaît aussitôt dans l'onglet « À valider » (les brouillons isolés sous « Rédigées une à une »), avec son verdict INVEST et ses points, et y attend la relecture. La PO peut aussi l'ouvrir depuis la discussion dans le panneau latéral ou sur sa propre page. Corriger les mots, régénérer, rejeter et valider fonctionnent de la même façon aux deux endroits, et la validation reste la seule porte vers Plane : le workflow de la story attend la réponse de la PO, et aucun outil de l'assistant ne crée d'élément de travail. Dès que la demande a une story estimée, ses points remplacent la taille en tee-shirt de René comme Effort dans le plan.

## À lire aussi

- [Stories](/fr/app/stories/) : l'écran de relecture, les contrôles, l'aperçu Plane et que faire quand l'envoi échoue.
- [Les stories : INVEST, estimation, approbation](/fr/method/stories/) : les règles derrière les contrôles.
- [Poser une question à René](/fr/assistant/asking/) : mentions, sujet et vérification d'une réponse.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : pourquoi une story n'atteint jamais Plane sans la PO.
