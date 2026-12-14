---
title: "Demandes"
description: "L'écran « Demandes » : le catalogue des demandes de fonctionnalités et des bugs, ses filtres et la page d'une demande."
sidebar:
  order: 80
---

« Demandes » répond à la question : quels besoins existent ? Il liste toutes les demandes que René a tirées des retours, fonctionnalités et bugs ensemble, et mène à la page de chaque demande. Cette page s'adresse à la PO. L'écran est à l'adresse `/demandes` ; l'ordre dans lequel construire se décide dans [Priorisation](/fr/app/prioritization/), pas ici.

Une **demande** est une fonctionnalité ou un bug que réclament un ou plusieurs **besoins**. Un **besoin** est une chose qu'un retour demande, telle que René l'a lue ; un retour peut en contenir plusieurs. Un **thème** est un groupe de demandes voisines ([Analyse](/fr/app/analysis/)).

<!-- screen: app-requests.png -->

Pendant qu'une analyse tourne, René écrit les demandes en direct : une demande qu'il est en train d'écrire apparaît d'abord en tête de la liste sous forme de carte brouillon avec son étape (« rattache 2 besoins » sur la ligne de ses besoins, « rapproche du backlog » sur la ligne du backlog), puis prend sa place dans le tri. [René au travail](/fr/app/rene-at-work/) le décrit. Un titre que la PO a écrit porte sa marque et sa couleur ([Vos modifications et celles de René](/fr/app/your-edits/)).

## Fonctionnalités et bugs

L'écran a trois onglets regroupés sous « Type de demande » : « Toutes », « Fonctionnalités » et « Bugs ». Chacun affiche son nombre ; dans les données de démonstration, 73 demandes se répartissent en 55 fonctionnalités et 18 bugs. L'onglet est gardé dans l'adresse sous la forme `?kind=feature` ou `?kind=bug` (sans paramètre : toutes), donc un lien rouvre le même onglet. Les anciens liens de la forme `/demandes?tab=…` ouvrent cet écran.

Une **fonctionnalité** est quelque chose que les clients demandent d'avoir. Un **bug** est quelque chose de déjà vendu qui ne fonctionne pas : les signalements de bug d'un thème forment une demande bug quand ils viennent d'au moins 2 comptes, ou quand le thème ne contient qu'eux. Un bug n'est jamais classé avec les fonctionnalités ; il est trié par gravité ([Bugs et gravité](#bugs-et-gravité)). Une zone de recherche, « Rechercher une demande… », filtre sur les mots des titres de demandes et des noms de thèmes ; une croix, « Effacer la recherche », la vide. Le nom accessible de la zone est « Rechercher dans les titres des demandes et les noms des thèmes ».

Une ligne au-dessus de la liste donne le décompte et le tri, par exemple « 12 sur 73 demandes · les plus de comptes d'abord, puis les plus de retours » (le premier nombre est ce que les filtres gardent). Avant toute analyse, l'écran dit « Aucune demande pour l'instant : les retours n'ont pas encore été analysés. » ; quand les filtres ne gardent rien, il dit « Aucune demande ne correspond. ».

## Cartes et tableau

Deux affichages montrent les mêmes demandes ; un sélecteur à côté des filtres choisit entre « Cartes » (par défaut) et « Liste ». Le navigateur retient le choix pour cet écran.

- **Les cartes** montrent pour chaque demande : sa clé, son type (« Fonctionnalité » ou « Bug », un bug avec sa gravité), son rang, son titre et sa description écrits par René (violet), et son thème (« Thème : »), l'état au backlog et le nombre de stories (« 1 story », « 2 stories »).
- **Le tableau** est une ligne compacte par demande, avec les colonnes « Type », « Demande », « Comptes », « Retours », « Backlog », « Stories » et « Rang ». Les en-têtes trient le tableau.

Le titre d'une demande l'ouvre dans le [panneau latéral](/fr/app/side-panel/) (`?request=`). Le rang se lit « n° 3 » pour une fonctionnalité du plan ; un clic dessus ouvre le panneau sur « Pourquoi ce rang ? » (le libellé du bouton est « Rang n° 3 : pourquoi « … » est à ce rang »). Son texte au survol dit « Son rang dans le classement, sans lentille : voir pourquoi, dans le panneau ». Une fonctionnalité que le plan ne peut pas placer dit « Pas encore classée ». Un bug n'affiche aucun rang ; son texte au survol dit « Un bug n'est jamais classé : il est trié par gravité, dans Priorisation › Bugs ». La cellule de backlog dit « Au backlog : CAD-<n> » pour une demande rapprochée d'un élément ou créée par une story validée, et « Pas encore au backlog » sinon.

## Tri et filtres

**Tri.** Dans le tableau, un clic sur l'en-tête « Demande », « Comptes », « Retours » ou « Rang » trie selon cette colonne ; un second clic inverse le sens. Dans les cartes, un menu « Trier les demandes » propose « Les plus de comptes », « Les plus de retours », « Par rang » et « Par titre (A → Z) ». Par défaut, les demandes de davantage de comptes viennent d'abord, puis celles qui ont le plus de retours. La ligne au-dessus de la liste nomme le tri actif : « par titre », « les plus de comptes d'abord, puis les plus de retours », « par nombre de retours » ou « par rang ».

**Filtres.** Un groupe nommé « Filtres » contient des menus, chacun resserre la liste :

| Menu | Choix |
|---|---|
| « Thème » | « Tous les thèmes », « Hors thème », puis chaque thème par son nom |
| « Backlog » | « Backlog : tout », « Au backlog », « Pas encore au backlog » |
| « Stories » | « Stories : toutes », « Avec stories », « Sans story », « Stories à relire » (une story attend la relecture de la PO) |
| « Gravité », bugs seulement | « Toutes gravités », « S1 », « S2 », « S3 », « Non trié » |

Le menu de gravité apparaît quand l'onglet « Bugs » est choisi ; quitter cet onglet le supprime. Un bouton « Réinitialiser » efface les filtres dès que l'un est actif ; l'onglet garde son choix.

## La page d'une demande

Une demande a une page complète, `/demandes/<id>`, atteinte avec la flèche du panneau latéral (« Ouvrir la page dans un nouvel onglet »). De haut en bas :

- **La chaîne** dans laquelle la demande se trouve : retour, thème, demande, story, élément du backlog ([Le panneau latéral](/fr/app/side-panel/#la-chaîne)).
- **L'en-tête** : l'étiquette « Demande », le type, « signal isolé » quand aucun thème ne la contient, le menu « Modifier » ([Corriger l'analyse](/fr/app/changing-the-analysis/)) et, dans le panneau, le bouton « Changer le type » à côté de l'étiquette de type : une fonctionnalité devient un bug et inversement (une fonctionnalité que la PO a priorisée ne le peut pas, et la boîte dit pourquoi). Puis le titre, avec « Renommer », et la description, écrite par René (violet) avec sa puce de provenance.
- **« Priorité »**. Pour une fonctionnalité du plan : sa place (« n° 2 sur 55 »), son rang RICE, sa catégorie MoSCoW, le badge « Prochain sprint » quand elle tient dans le prochain sprint, son mouvement depuis le run précédent, les puces de facteurs, le score RICE marqué « calculé », la phrase qui dit comment elle a été placée et sous quelle lentille (« Classement par défaut : sans lentille, à la capacité du sprint. » ou « Classement sous la lentille « … ». »), ses alertes et l'épingle du prochain sprint ([Ajuster le plan](/fr/app/adjusting-the-plan/#les-épingles)). Le bouton « Pourquoi ? » ouvre l'explication ; le lien « Voir dans Priorisation » ouvre le plan. Pour une fonctionnalité que le plan ne peut pas placer, la carte dit pourquoi, par exemple « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas classée : aucune preuve analysée ne la soutient pour l'instant. », ou « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. » ou « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. ». Pour un bug, elle montre la gravité et ses faits, et le panneau dit « Un bug n'entre jamais dans le classement : il est trié par gravité. »
- **« Son besoin » / « Ses n besoins »** : les besoins que René a lus dans les retours et rangés dans cette demande, un par ligne, avec le retour d'où il vient. Un besoin issu d'un retour signalé affiche « retour signalé : ses mots ne sont pas montrés ». « Placer dans… » déplace un besoin vers une autre demande. Quand une demande n'a aucun besoin (analyse antérieure), la liste dit « Aucun besoin lu pour cette demande (analyse antérieure). »
- **« Backlog »** : « Élément du backlog » avec l'élément quand le contrôle de René a rapproché la demande d'un élément existant (survol : « Le contrôle du backlog l'a rapprochée de cet élément existant de Plane. »), l'élément créé avec « Créé dans Plane à partir de la story …, après votre validation. » quand une story validée l'a créé, ou « Pas encore au backlog ».
- **« Stories »** : chaque story avec son état, ou « Aucune story pour cette demande. » et le bouton « Rédiger la story ». Le bouton n'envoie rien : il écrit la commande `/story REQ-<n>` dans la zone de saisie de René, sans quitter la page (aide : « Prépare la commande dans le chat, sans quitter la page ; la rédaction démarre quand vous l'envoyez. »), et la rédaction démarre quand la PO l'envoie ([Stories](/fr/app/stories/)). Pendant que René rédige la story, le panneau montre son étape sur cette ligne (« rédige la story », puis ses étapes de critique et d'estimation), avec sa marque, et l'aide sous le bouton disparaît ; la même étape remplace le nombre de stories sur la ligne de la demande dans « Demandes », puis la story apparaît sans rechargement. Un bug dit « Un bug part en triage, pas en user story. »
- **« Historique »** : les modifications faites à la demande, chacune avec « Annuler ».
- **« Preuves »**, avec le texte d'aide « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. » : chaque retour qui justifie la demande, du plus récent au plus ancien, avec la citation retenue pour lui, son canal, sa date et son compte, et un lien qui l'ouvre dans le panneau latéral. La liste s'affiche par pages (« 1–20 sur 53 »), avec « Précédents » et « Suivants ». Un retour sans compte connu dit « Sans compte identifié » ; un retour écrit par l'équipe de Cadenza pour un client dit « relayé par l'équipe » ; un retour signalé n'affiche aucune citation, « Adressé à l'IA : sa citation n'est pas reprise ici. ». Quand il n'y en a aucune, la liste dit « Aucune preuve pour cette demande. »

Une demande fusionnée dans une autre ou mise de côté par la PO n'a plus de page à elle : ouvrir son lien dit ce qu'elle est devenue, avec « Annuler » tant que la modification peut encore être annulée. Une demande introuvable affiche « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. »

Dans les données de démonstration, « Mettre en œuvre l'authentification unique via SAML » est demandée par 6 comptes dans 7 retours et se classe n° 2 du plan, avec l'effort tiré de sa story.

## Bugs et gravité

Une demande bug porte un badge de gravité, « Bug · S1 », « Bug · S2 » ou « Bug · S3 », avec un texte au survol qui nomme le niveau. Le code calcule la gravité à partir des signalements du bug, comptés en comptes, jamais en messages :

| Gravité | Libellé | Règle |
|---|---|---|
| S1 | « Bloquant et large » | Bloquant et large |
| S2 | « Bloquant ou large » | L'un des deux |
| S3 | « Ni bloquant ni large » | Aucun des deux |

**Bloquant** signifie qu'au moins 2 comptes l'ont signalé en urgence 3 (quelque chose est cassé). **Large** signifie au moins 5 comptes, ou un grand compte. L'ancienneté des signalements s'affiche mais ne change pas la gravité. La page énonce la règle avec les seuils en vigueur (« Bloquant : au moins 2 comptes en urgence 3 (quelque chose est cassé). Large : au moins 5 comptes, ou un grand compte. L'ancienneté s'affiche, elle ne change pas la gravité. ») et liste les faits : les comptes bloqués (« aucun compte bloqué », « 1 compte bloqué », « 9 comptes bloqués »), les comptes touchés dont les grands comptes, la date du signalement (« signalé du … au … »), les signalements des 14 derniers jours et « Voir les n signalements lus ». Un retour adressé à une IA est écarté et nommé : « Retour … écarté : il contient des instructions adressées à l'IA. »

Dans les données de démonstration, 18 bugs sont triés : 11 sont S1, un est S2 et 6 sont S3. Le plus grave, « Rétablir la fiabilité des réponses de l'assistant Spart AI », est S1 avec 18 comptes. [Le tri des bugs](/fr/method/bug-triage/) explique la règle ; les bugs sont listés par gravité dans le bloc « Bugs » de « Priorisation », sous les fonctionnalités ([Priorisation](/fr/app/prioritization/#fonctionnalités-et-bugs)).

### La gravité de la PO et la fiche de bug

La PO peut fixer une gravité à elle et un statut sur un bug (« à trier », « à corriger », « ne sera pas corrigé »). Le badge montre alors le niveau de la PO avec une marque de personne, et son texte au survol donne les deux : « Gravité du code : S2 · La vôtre : S1 ». La gravité calculée reste visible et « Celle du calcul (Sx) » retire celle de la PO. Un bug devient une fiche de bug avec « Rédiger la fiche » : [Bugs et fiches de bug](/fr/app/bugs/) décrit les choix de gravité et de statut, la fiche et son trajet jusqu'à Plane. Dans « Priorisation », les bugs forment la vue « Bugs » du plan.

## À lire aussi

- [Priorisation](/fr/app/prioritization/) : où se décide l'ordre des fonctionnalités.
- [Le panneau latéral](/fr/app/side-panel/) : la vue demande ouverte depuis un titre.
- [Stories](/fr/app/stories/) : de la demande à la story prête pour Plane.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : renommer, fusionner, déplacer, mettre de côté.
- [Bugs et fiches de bug](/fr/app/bugs/) : gravité, statut, la fiche et Plane.
- [René au travail](/fr/app/rene-at-work/) : les cartes brouillon en direct.
