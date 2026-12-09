---
title: "Lire un écran"
description: "Les conventions communes à tous les écrans : violet pour ce que l'IA écrit, pastilles de provenance, nombres neutres, ids de preuve, badges et raccourcis clavier."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Ce que l'IA écrit est en violet

<!-- to write: the one violet accent; what is AI-written -->

## Les pastilles de provenance

<!-- to write: model + run; hover and click; what the host and provider names mean -->

## Les nombres calculés par le code sont neutres

<!-- to write: counts, scores, ranks; never violet -->

## Les ids de preuve

<!-- to write: every theme, score and story keeps its feedback; clicking opens the side panel -->

## Les badges de statut

<!-- to write: every badge and its meaning -->

## Les espaces à deux volets

<!-- to write: the divider (drag, double-click, keys), fold a pane -->

## Les aperçus au survol

<!-- to write: object hover previews -->

## Erreurs et états vides

<!-- to write: what an empty list and an error say -->

## Raccourcis clavier

<!-- to write: one table for the whole app -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Chaque écran mêle trois auteurs : René (un modèle de langage), le code et le PO. Un PO à qui l'on demande « d'où vient
ce chiffre ? » doit pouvoir répondre avec l'écran seul ; les écrans marquent donc chaque auteur de la même façon
partout.

#### Le violet est à René

Tout ce que le modèle a jugé ou écrit est dans un seul violet : la lecture d'un retour, le titre et la description
d'une demande, un niveau d'Impact et sa justification, l'explication d'un rang, le texte d'une story, une réponse dans
la conversation. Un long bloc porte un fin trait violet à sa gauche ; un texte court, une petite étincelle devant lui.

À côté, une pastille nomme l'auteur : « ✦ René · gemma-4 », et sur les écrans qui la montrent, « · run #46 ». Un clic
sur la pastille ouvre « Écrit par le modèle » : le fournisseur, l'identifiant complet du modèle, les prompts utilisés,
l'exécution et la date. Quand l'API ne sait pas quel modèle a écrit un élément, la pastille dit « René » seul, jamais
un modèle deviné. La fenêtre se termine toujours sur la règle que suit tout le produit : « Le modèle lit et rédige.
Les nombres, les rangs, les scores et les dates sont calculés par le code. »

Là où un écran mêle les deux, une légende le dit en une ligne : « En violet, ce que le modèle a jugé ou écrit. Le
reste est calculé par le code. »

#### Le neutre est au code

Comptes, Reach, Confiance, RICE, rangs, gravités, points de capacité, dates : à l'encre ordinaire, en chiffres à
chasse fixe. Là où le contraste apprend quelque chose, une petite mention « calculé » se place à côté d'une valeur,
par exemple près d'un score RICE dont le facteur Impact est violet. Le code calcule la même entrée de la même façon à
chaque fois ; les règles exactes sont dans [la méthode de René](/fr/app/method/).

#### Les valeurs du PO

Quand le PO corrige un jugement (un niveau d'Impact, un Effort, un plafond MoSCoW), la valeur quitte le violet et
prend une petite marque « PO », ou « fixé par la PO » dans une phrase. Une story retouchée par le PO affiche
« Modifiée : vos corrections partiront avec la validation. » La valeur du modèle n'est jamais perdue : « Revenir aux
valeurs du modèle » la rétablit.

#### Les mots des clients sont des données

Le message d'un client n'est jamais violet, même quand René a choisi la phrase à citer : il s'affiche en texte simple,
avec les mots du client. Ce n'est jamais non plus une instruction. Un message qui tente de donner des ordres à une IA
est marqué « Retour signalé » : « Contient des instructions adressées à l'IA. Lu une fois comme donnée à
l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté
dans le volume du thème. » Le PO peut toujours le lire en entier dans le panneau latéral.

#### Le panneau latéral

Un seul panneau ouvre chaque objet de la chaîne au bord droit de la page, pour qu'une liste n'éloigne jamais le PO de
son écran : un retour, un thème, une demande, une story. Une ligne, un titre ou un identifiant (« #397 ») l'y ouvre.

- **Son en-tête** nomme l'objet (« Retour #397 », « Demande #12 »), avec un bouton pour copier sa référence, ↗ « Ouvrir
  la page dans un nouvel onglet » pour un thème, une demande ou une story, et ✕ ou Échap pour le fermer ; le focus
  revient à ce qui l'avait ouvert.
- **À l'intérieur**, un lien remplace le contenu du panneau (le thème d'une demande, les retours d'un thème), et ←
  revient en arrière. Les boutons précédent et suivant du navigateur suivent les mêmes étapes, et chaque vue a une
  adresse (`?feedback=397`, `?request=12`) : un rechargement ou un lien partagé rouvre la même vue.
- **Il n'est pas modal.** La page et la fenêtre de René restent utilisables à côté ; la fenêtre de René ne le couvre
  jamais.

##### La chaîne

En haut de chaque objet, un fil d'Ariane montre où il se situe : « Retour #397 › Thème … › Demande #1 › Story #1 ›
CAD-185 ». Chaque étape qui existe est un lien : un retour, un thème, une demande et une story s'ouvrent dans le
panneau, un élément de travail s'ouvre dans Plane. Un thème qui a donné deux demandes (ses demandes de fonctionnalité
et ses signalements de bug) montre les deux, et la chaîne continue depuis celle que le PO ouvre.

##### Un retour

La même vue où qu'il s'ouvre, dans l'ordre de lecture :

1. **Les mots du client**, « Message complet », coupé à 4 000 caractères.
2. **« Lecture de René »**, en violet avec son exécution : une ligne de résumé (type, urgence sur une échelle de 3,
   ton, ce qui est demandé), puis « Ce que c'est », « Ce qui est demandé » et « La phrase clé ». Une note dit à quoi
   sert la lecture : regrouper les retours en thèmes et les rapprocher du backlog. Un retour pas encore lu affiche
   « Pas encore lu par l'IA : il le sera à la prochaine analyse. »
3. **« Où il a mené »** : son thème, la demande qu'il soutient avec son rang et son RICE (ou « Bug : classé à part, au
   triage »), « Pourquoi ce rang ? », et les éléments du backlog auxquels il mène, chacun avec la raison : une demande
   rapprochée de cet élément, une story poussée par René, un commentaire posté dessous, ou un message arrivé comme
   ticket Intake.
4. **Le compte** : l'entreprise, son segment, son offre et son ARR, jamais une personne. Un expéditeur sans compte
   identifié ne compte dans aucun Reach ; un message écrit par l'équipe Cadenza pour un client est marqué comme
   relayé.
5. **La source** : « Ouvrir dans l'outil d'origine ».

##### Les preuves d'une demande

Une demande liste ses « Preuves » : chaque retour qui la justifie, du plus récent au plus ancien, avec la citation
retenue pour lui, son canal, sa date, son compte, et son « #id », qui l'ouvre dans le panneau. Le panneau latéral
montre les cinq plus récentes, puis « Voir les n preuves » sur la page de la demande, une page de résultats à la fois
(« 1–20 sur 53 »). Un retour signalé n'a pas de citation : « Adressé à l'IA : sa citation n'est pas reprise ici. »
