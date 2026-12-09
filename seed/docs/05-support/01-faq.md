---
title: Questions fréquentes
book: Support
slug: faq
tags: [support, faq, utilisation]
sources: [product.tasks, product.kanban, product.gantt, product.sprints, product.comments, product.notifications, product.mobile, product.integrations, product.api, product.auth, product.admin, product.search, product.onboarding, product.spart_ai, product.automations, product.client_portal, company.plans, BL-01, BL-02, BL-03, BL-04, BL-05, BL-18, BL-20, BL-28, BL-29]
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

## Comment exporter une tâche ou un projet ?

Une tâche s'exporte en PDF depuis son menu (« Exporter en PDF ») : la fiche contient la description, les sous-tâches,
les commentaires et la liste des pièces jointes. Un projet s'exporte en Markdown depuis le menu du projet (« Exporter
en Markdown ») : toutes ses tâches, leur statut, leur description et leurs sous-tâches, sans les commentaires.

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

## Comment recevoir les notifications Cadenza dans Discord ?

Un administrateur du serveur Discord connecte l'intégration Discord depuis les paramètres de l'espace de travail
(depuis la version 4.11), puis chaque projet est relié à un salon. Les créations de tâches, changements de statut,
commentaires et mentions y sont publiés avec un lien vers la tâche.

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

## Combien de requêtes l'API autorise-t-elle ?

Le quota dépend de l'offre : 1 000 requêtes par jour (Gratuit), 10 000 (Team), 50 000 (Business), 200 000
(Enterprise), pour tout l'espace de travail. La consommation du jour est visible dans l'administration, rubrique API.
Au-delà, les requêtes sont refusées jusqu'au lendemain, sauf avec l'option API étendue.

## Comment fonctionne la facturation de l'option API étendue ?

L'option coûte 49 € par mois et par espace de travail. Avec elle, les requêtes au-delà du quota passent, et chaque
tranche entamée de 10 000 requêtes de dépassement, un jour donné, est facturée 3 €. Les dépassements d'un mois
apparaissent sur la facture du mois suivant, ligne « Dépassement API », détaillés par jour. Les requêtes refusées ou
en erreur, les appels du serveur MCP en bêta et Spart AI ne sont pas comptés.

## Comment connecter un assistant IA à Cadenza ?

Avec le serveur MCP, en bêta depuis la version 4.12 : connectez-y un assistant compatible avec le protocole MCP.
L'assistant lit vos projets et vos tâches, et crée ou met à jour des tâches à votre demande, avec vos droits.

## Comment activer Spart AI ?

Spart AI est en bêta pour les offres Business et Enterprise. Un administrateur l'active pour l'espace de travail dans
les paramètres de l'espace ; chaque membre l'ouvre ensuite depuis le panneau Spart AI d'un projet ou d'une tâche.

## Spart AI peut-il voir les projets auxquels je n'ai pas accès ?

Non. Spart AI agit avec les droits de la personne qui l'interroge et ne lit que ce qu'elle peut voir. Il ne lit pas le
contenu des pièces jointes, et les contenus qui lui sont transmis ne servent pas à entraîner de modèle.

## Comment créer une automatisation ?

Dans les paramètres du projet, rubrique Automatisations (offres Business et Enterprise) : choisissez un déclencheur,
des conditions facultatives, puis une ou plusieurs actions. L'historique des exécutions de chaque automatisation
montre ce qu'elle a fait sur les 30 derniers jours.

## Comment montrer l'avancement d'un projet à un client ?

Activez le portail client dans les paramètres du projet (offres Team, Business et Enterprise), cochez « Visible dans le
portail » sur les tâches à montrer, puis envoyez le lien au client. Il verra l'avancement, les jalons et ces tâches,
sans compte et en lecture seule. Le lien se révoque à tout moment et peut recevoir une date d'expiration.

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

Utilisez la recherche : elle porte sur le titre, la description et les sous-tâches des tâches, ainsi que sur les
commentaires, sans tenir compte des accents ni des majuscules.

## Comment découvrir Cadenza sans toucher à nos projets ?

Ouvrez le projet d'exemple, qui permet d'essayer les vues et les fonctions, et consultez le centre d'aide.
