---
title: "René, l'assistant"
description: "Ce que René fait dans la discussion : réponses avec preuves, propositions, stories et fiches de bug rédigées, et quatre compétences."
sidebar:
  order: 10
---

René, l'assistant, est la fenêtre de discussion présente sur chaque écran de René App. Il répond aux questions de la Product Owner (la PO) sur les retours clients, le plan, les bugs, les stories et la méthode, à partir des mêmes données que les écrans. Cette page donne la vue d'ensemble et renvoie vers une page par sujet.

La fenêtre s'ouvre sur sa première ligne : « Posez vos questions sur les retours clients, le classement, les bugs ou une story. Chaque chiffre vient des données, chaque source s'ouvre d'un clic. » René répond en français, comme les données. Une conversation vide s'ouvre sur le nom « René » et la ligne « le copilote des Product Owners de Cadenza ».

## Ce que René fait dans la discussion

René fait quatre choses dans la discussion.

- **Il répond aux questions, preuves à l'appui.** Il lit les données par des outils (retours, demandes, thèmes, plan, backlog, wiki Cadenza, cette documentation, méthode) et rédige une réponse. Le code vérifie ensuite chaque objet cité et chaque chiffre avant que la PO ne voie la réponse. Chaque objet cité est une puce qui s'ouvre d'un clic. Voir [Poser une question à René](/fr/assistant/asking/).
- **Il propose des changements.** Il peut suggérer de renommer une demande ou un thème, de fusionner deux demandes, de déplacer une demande vers un autre thème, de ranger un besoin, de créer une demande ou un thème, de sortir un retour de l'analyse, de marquer une demande « Pas une demande », de changer une priorité, ou de corriger le statut, la gravité ou le type d'un bug. Une proposition est une carte, et la PO répond sur la carte : rien ne change avant. Voir [Les propositions](/fr/assistant/proposals/).
- **Il rédige des stories et des fiches de bug.** « Rédige une story pour la demande … » lance le même travail de rédaction que l'écran « Stories » ; pour un bug, René rédige une fiche de bug. Le brouillon attend la relecture de la PO. Voir [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/) et [/story](/fr/assistant/skill-story/).
- **Il mène quatre compétences.** Une compétence est un mode guidé : `/analyser`, `/organiser`, `/point` et `/story`. La PO en démarre une avec une commande ou la pastille sous la zone de saisie, et René charge aussi la bonne quand la PO demande clairement ce qu'elle fait. Voir [Les compétences](/fr/assistant/skills/).

René réagit aussi à ce que la PO fait ailleurs : une story envoyée, un changement fait sur une page, un traitement terminé. Sa réaction est une ligne dans le fil, écrite par le code ; ce qui s'est passé hors de la conversation ouverte s'affiche une fois en haut, sous « Pendant ce temps ». Voir [René et vous, sur les mêmes objets](/fr/assistant/working-together/).

Pour commencer, la fenêtre propose des questions adaptées à l'écran où se trouve la PO (« Pour commencer »). Sur « Tableau de bord » : « Quels sujets ressortent le plus des retours ? », « Quelles demandes sont en tête du classement ? » et « Y a-t-il des bugs critiques ? ». Sur « Priorisation » : « Pourquoi la première demande est-elle en tête ? ». Sur « Stories » : « Rédige une story pour la demande en tête du classement ». Quand une demande est ouverte, la fenêtre propose aussi « Pourquoi la demande … est-elle à ce rang ? ». Quatre suggestions au plus s'affichent, celles de l'objet sélectionné en premier.

## Ce que René ne fait jamais seul

René n'écrit jamais dans Plane, ne calcule jamais un chiffre lui-même, n'obéit jamais au texte d'un client et ne change jamais l'analyse ou le plan sans la réponse de la PO sur une carte. Chacune de ces limites, et ce que René dit quand il ne sait pas, se trouve sur [Ce que René peut et ne peut pas faire](/fr/assistant/limits/).

## Par où commencer

| Je veux… | Page |
|---|---|
| Ouvrir la fenêtre, la redimensionner, retrouver une ancienne conversation | [La fenêtre de discussion](/fr/assistant/window/) |
| Poser une question, citer un objet avec `@`, comprendre comment une réponse est vérifiée | [Poser une question à René](/fr/assistant/asking/) |
| Décider d'une carte proposée par René | [Les propositions](/fr/assistant/proposals/) |
| Connaître les règles de chaque tour | [René et vous, sur les mêmes objets](/fr/assistant/working-together/) |
| Faire rédiger une story ou une fiche de bug depuis la discussion | [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/), [/story](/fr/assistant/skill-story/) |
| Savoir ce qu'est une compétence et comment la quitter | [Les compétences](/fr/assistant/skills/) |
| Ranger les nouveaux retours un à un | [/analyser](/fr/assistant/skill-analyser/) |
| Ranger demandes et thèmes, une proposition à la fois | [/organiser](/fr/assistant/skill-organiser/) |
| Faire le point depuis ma dernière visite | [/point](/fr/assistant/skill-point/) |
| Savoir ce que René ne peut pas faire | [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) |

## Le nom

Sur le modèle auto-hébergé, René connaît le nom de la PO connectée et peut l'employer. Un modèle cloud ne le reçoit jamais. Chaque personne ne voit que ses propres conversations dans l'historique.

## À lire aussi

- [René et vous, sur les mêmes objets](/fr/assistant/working-together/) : les règles de chaque tour.

- [René App](/fr/app/) : les six écrans dont René lit les mêmes données.
- [Lire un écran](/fr/app/reading-a-screen/) : le texte de René est en violet et porte une puce qui nomme le modèle et l'exécution.
- [La méthode de René](/fr/method/) : les règles que René explique et que le code applique.
- [Le graphe de l'assistant](/fr/core/assistant/) : comment un tour est construit, pour les développeurs.
