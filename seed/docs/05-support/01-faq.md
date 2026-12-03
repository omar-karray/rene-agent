---
title: Questions fréquentes
book: Support
slug: faq
tags: [support, faq, utilisation]
sources: [product.tasks, product.kanban, product.gantt, product.sprints, product.comments, product.notifications, product.mobile, product.integrations, product.api, product.auth, product.admin, product.search, product.onboarding, BL-01, BL-02, BL-03, BL-04, BL-05, BL-18, BL-20]
---

# Questions fréquentes

Questions d'utilisation dont la réponse existe déjà dans le produit. Un retour client qui pose l'une de ces questions
est une demande d'aide, pas une demande de fonctionnalité : le support y répond avec la page correspondante.

## Comment exporter mes tâches dans un tableur ?

Depuis une liste, cliquez sur « Exporter en CSV ». Le fichier contient une ligne par tâche : titre, statut,
responsable, échéance, étiquettes. Si un filtre est actif, seules les tâches visibles sont exportées.

## Comment voir toutes mes échéances du mois ?

Ouvrez la vue calendrier (disponible depuis la version 4.10). Chaque tâche apparaît le jour de son échéance, colorée
par projet. Quand un jour compte plus de 4 tâches, cliquez sur le lien « +N » pour voir la liste complète.

## Comment changer rapidement l'échéance d'une tâche ?

Dans la vue calendrier, glissez la tâche sur le nouveau jour. L'échéance est mise à jour et le changement est tracé
dans l'historique de la tâche.

## Comment mentionner un collègue dans un commentaire ?

Tapez @ suivi des premières lettres de son nom, puis choisissez-le dans la liste des membres du projet. Il reçoit
une notification web et un e-mail avec un lien vers la tâche.

## Pourquoi un collègue mentionné ne voit-il pas mon commentaire ?

Il n'a probablement pas accès au projet. Cadenza affiche un avertissement au moment de la publication dans ce cas.
Ajoutez-le au projet pour qu'il puisse lire le commentaire.

## Comment exporter la vue Gantt pour un point client ?

Dans la vue Gantt, cliquez sur « Exporter en image ». Une image PNG de la zone affichée est téléchargée, avec le zoom
et les couleurs des jalons. Choisissez d'abord le zoom à la semaine ou au mois selon la période à montrer.

## Comment limiter le nombre de tâches en cours dans une colonne ?

Définissez une limite WIP sur la colonne du tableau Kanban.

## Comment afficher uniquement les cartes d'une personne ?

Dans le tableau Kanban, utilisez le filtre par responsable.

## Peut-on confier une tâche à plusieurs personnes ?

Oui. Une tâche accepte plusieurs responsables.

## Comment découper une tâche trop grosse ?

Ajoutez des sous-tâches à la tâche pour la découper en étapes.

## Comment suivre la vélocité de l'équipe ?

Estimez les tâches en points, planifiez-les dans des sprints de 2 semaines : la vélocité affiche les points terminés
par sprint.

## Comment recevoir un seul e-mail par jour ?

Activez le résumé quotidien par e-mail (depuis la version 4.11) dans vos préférences de notification. Il regroupe vos
notifications de la journée.

## Comment recevoir les notifications Cadenza dans Slack ?

Connectez l'intégration Slack depuis les paramètres de l'espace de travail. Les notifications sont alors envoyées dans
Slack.

## Comment joindre un fichier Google Drive à une tâche ?

Avec l'intégration Google Drive, ajoutez le fichier en pièce jointe depuis la tâche ou un commentaire.

## Comment migrer nos tableaux depuis Trello ?

Un administrateur de l'espace de travail importe le fichier d'export JSON du tableau Trello. Les listes deviennent des
colonnes, les cartes des tâches avec leurs commentaires. Un rapport final liste les membres à inviter.

## Comment migrer un projet depuis Jira ou Asana ?

Un administrateur de l'espace de travail lance l'import Jira ou Asana (depuis la version 4.11). Les tâches arrivent
avec leurs responsables, leurs échéances et leurs commentaires ; un rapport final liste les membres à inviter. Les
sous-tâches, les sprints, les pièces jointes et les statuts d'origine ne sont pas encore repris : voir « Limites
connues et contournements ».

## Comment brancher un outil interne sur Cadenza ?

Avec l'API publique (version 2) et un jeton d'API : chaque membre crée ses jetons depuis son profil, et un jeton agit
avec les droits de son créateur. Pour être prévenu d'un changement côté Cadenza, déclarez un webhook : Cadenza envoie
un événement signé à votre adresse quand une tâche est créée, change de statut ou reçoit un commentaire.

## Comment connecter un assistant IA à Cadenza ?

Avec le serveur MCP, en bêta depuis la version 4.12 : connectez-y un assistant compatible avec le protocole MCP.
L'assistant lit vos projets et vos tâches, et crée ou met à jour des tâches à votre demande, avec vos droits.

## Comment joindre des photos depuis le terrain ?

Avec l'application iPad (depuis la version 4.10) : prenez la photo depuis la tâche, ou joignez plusieurs photos de la
photothèque en une fois.

## Un invité n'a pas reçu son e-mail d'invitation : que faire ?

Demandez-lui de vérifier ses courriers indésirables, puis renvoyez l'invitation depuis la liste des membres de
l'administration. Le lien d'invitation est à usage unique et valable 7 jours : au-delà, renvoyez une nouvelle
invitation.

## Comment imposer la double authentification à toute l'équipe ?

Un administrateur peut rendre la double authentification obligatoire pour tout l'espace de travail, depuis les
paramètres de sécurité.

## Peut-on se connecter avec un compte Google ?

Oui. La connexion avec un compte Google est disponible, en plus de l'e-mail et du mot de passe.

## Où télécharger nos factures ?

Dans l'administration de l'espace de travail, rubrique facturation : les factures sont disponibles en PDF.

## Comment retrouver une ancienne discussion ?

Utilisez la recherche : elle porte sur le texte des tâches et des commentaires.

## Comment découvrir Cadenza sans toucher à nos projets ?

Ouvrez le projet d'exemple, qui permet d'essayer les vues et les fonctions, et consultez le centre d'aide.
