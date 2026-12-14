---
title: "Réglages et état du système"
description: "L'écran « Réglages » et la page d'état du système : choisir le modèle de discussion, la langue et le thème, et lire les contrôles de santé."
sidebar:
  order: 130
---

« Réglages » est l'écran où la PO choisit quel modèle lui répond dans la fenêtre de discussion de René et vérifie que les services dont René dépend fonctionnent. On y accède par l'engrenage de l'en-tête. L'état du système, « État du système », en est la dernière section. Cette page décrit les deux sections et les trois menus de l'en-tête (langue, thème, compte). La connexion a sa propre page, [Se connecter](/fr/app/signing-in/).

## Réglages

L'engrenage de l'en-tête ouvre « Réglages ». Le sous-titre de l'écran dit à quoi il sert : « Le modèle qui vous répond dans la conversation avec René, et l'état des services dont il dépend. »

La première section est **« Modèle de la conversation »** : « Le modèle qui vous répond dans la conversation avec René, sur ce navigateur. » Elle règle quel modèle répond dans la fenêtre de discussion, pour ce navigateur seulement. Le choix est le même que la pastille de modèle dans la zone de message de la conversation ; le changer à un endroit le change à l'autre. Il ne change jamais l'analyse, la priorisation ni la rédaction des stories, qui utilisent les modèles choisis dans la console développeur.

La section est un groupe de boutons radio, chacun avec un nom, une promesse d'une ligne, et son état en direct à droite.

| Option | Promesse | Remarques |
|---|---|---|
| « Par défaut · &lt;modèle&gt; » | « Le modèle choisi dans la console pour la conversation. » | Suit le choix de la console pour la conversation ; nomme le modèle auquel ce choix correspond |
| « &lt;hôte&gt; · auto-hébergé » | « Sur notre serveur : aucune donnée ne sort. » | Le serveur de modèle auto-hébergé ; le nom de l'hôte est celui que la configuration lui donne |
| « Mistral (cloud) » | « API Mistral : les données personnelles sont masquées avant l'envoi, puis rétablies. » | Une option par modèle autorisé, nommée alors « Mistral (cloud) · medium » ou « Mistral (cloud) · small » |

Chaque option montre une pastille d'état, rafraîchie toutes les 30 secondes :

| Pastille | Sens |
|---|---|
| « Répond », verte | Le fournisseur répond |
| « Injoignable », rouge | Le fournisseur ne répond pas |
| « Mal configuré », rouge | Le fournisseur est mal réglé |
| « Modèle absent », rouge | Le fournisseur répond mais le modèle n'est pas chargé |
| « Verrouillé », ambre | Un fournisseur que la configuration retient ; aucun fournisseur n'est verrouillé dans la démo |

Une option que la PO ne peut pas choisir est grisée, avec la raison dessous. Sans clé d'API sur le serveur, Mistral dit « Indisponible : aucune clé d'API n'est configurée sur le serveur. » Pendant le chargement de la section, un gabarit gris tient sa place ; si l'état des modèles ne peut pas être lu, une note rouge apparaît avec le détail technique.

Les identifiants de modèle et les temps de réponse ne sont pas montrés ici ; ils appartiennent à la console développeur ([Affectations des modèles](/fr/console/assignments/)).

## État du système

« État du système » est la dernière section de « Réglages » et a son propre lien : l'ancienne adresse `/etat` l'ouvre. Son sous-titre dit : « Les services dont René dépend, vérifiés toutes les 15 secondes. Si un écran ne répond plus, voyez ici quel service est en cause. »

La première carte donne l'état général en une ligne, avec une description, puis l'heure de la dernière vérification et un bouton « Vérifier maintenant », qui relit l'état tout de suite.

| État général | Description |
|---|---|
| « Tout fonctionne » | « Tous les services répondent normalement. » |
| « Fonctionnement dégradé » | « Un service répond mal ou un service optionnel est arrêté ; l'essentiel reste utilisable. » |
| « Service indisponible » | « Un service indispensable ne répond pas : René ne peut pas fonctionner normalement. » |
| « État inconnu » | « L'API répond, mais sans le détail des vérifications. » |

Dessous, une ligne par service, chacune avec une pastille colorée :

| Service | Ce que c'est |
|---|---|
| « Base de données » | La base qui contient les retours, l'analyse et le plan |
| « Stockage » | Le stockage de fichiers |
| « Messagerie (Mailpit) » | La boîte support |
| « Backlog (Plane) » | Plane, le backlog de l'équipe |
| « Modèle auto-hébergé » | Le serveur de modèle auto-hébergé |
| « Modèle cloud (Mistral) » | L'API Mistral |

La pastille dit « Opérationnel » (vert), « Dégradé » (ambre), « En panne » (rouge), « Désactivé » (gris : le service est coupé par la configuration) ou « Inconnu » (gris). Le détail d'un service n'apparaît sous son nom que quand il ne répond pas normalement.

Quand l'état lui-même ne peut pas être récupéré, une carte rouge dit « Impossible de joindre l'API de René » avec « Les vérifications s'afficheront dès qu'elle répondra. » et le détail technique. Quand une nouvelle vérification échoue alors qu'un résultat antérieur existe, une note dit « La dernière vérification a échoué ; les résultats ci-dessous sont ceux de la vérification précédente. » Quand l'API répond sans le détail par service, la carte dit « Détails indisponibles : l'API ne fournit pas encore le détail des vérifications service par service. »

**Que faire quand une ligne est rouge.** La base de données ou le stockage en panne arrête tous les écrans : prévenez la personne qui fait tourner la pile. Un modèle en panne n'arrête que ce que fait le modèle (la conversation, l'analyse, les brouillons) : changez le modèle de la conversation dans « Réglages » pour l'autre fournisseur, s'il répond. Plane ou la messagerie en panne laisse les écrans utilisables ; « Flux » le dit et montre les retours qu'il peut ([Flux](/fr/app/flux/)). Dans les données de démo, les six vérifications sont opérationnelles.

## Les menus de l'en-tête

Trois contrôles se tiennent dans l'en-tête, à côté de l'engrenage.

- **La langue**, un menu nommé « Langue » qui affiche « Langue : Français » (ou « English »). Ses deux éléments sont « Français » et « English », chacun nommé dans sa propre langue. Le choix change tous les libellés du produit. Ce que René écrit (thèmes, titres, stories, explications, réponses) reste en français ; le texte des clients aussi. Le choix est mémorisé dans le navigateur.
- **Le thème**, un menu nommé « Thème » qui affiche « Thème : Sombre » (ou le choix en cours). Ses éléments sont « Clair », « Sombre » et « Système » (suivre l'ordinateur). René s'ouvre en sombre tant qu'aucun autre choix n'est fait ; le choix est mémorisé dans le navigateur.
- **Le compte**, un avatar qui affiche les initiales de la personne connectée. Son menu s'ouvre sur qui est connecté : le nom, l'adresse e-mail et le rôle, « Administrateur » (toute la pile) ou « Relecteur » (René, Plane et la boîte de réception) ; une personne d'aucun groupe connu lit « Membre ». Deux éléments suivent :
  - « Réglages » ouvre cet écran, comme l'engrenage.
  - « Se déconnecter » ferme la session de René, de Plane et de la boîte de réception à la fois (une seule connexion les couvre toutes) et revient à la page de connexion.

  Sur une machine sans connexion (la pile d'un développeur), l'avatar affiche une icône de personne et le menu lit « Session locale », « Pas de connexion sur cette machine ». Son « Se déconnecter » ouvre la page de connexion de René dans sa vue « Vous êtes déconnecté. » : un aperçu de cette page, qui ne ferme rien, puisqu'il n'y a pas de session à fermer. Si le compte ne peut pas être lu, le menu dit « Compte indisponible ».

  Les administrateurs voient aussi **Activity panel** dans le menu du compte. Il active une fenêtre flottante, en bas à droite, avec le fil d'activité en direct. C'est un outil de développeur : ses mots sont en anglais, il est désactivé par défaut, et le choix est gardé par navigateur ([Activité](/fr/console/activity/)).

La connexion, la durée de la session, la déconnexion et les rôles ont leur propre page : [Se connecter](/fr/app/signing-in/).

[René App](/fr/app/) décrit le reste de l'en-tête.

## À lire aussi

- [René App](/fr/app/) : les six écrans et l'en-tête.
- [Affectations des modèles](/fr/console/assignments/) : le modèle choisi pour chaque graphe, et le choix par défaut de la console pour la conversation.
- [Modèles et fournisseurs](/fr/core/models/) : les deux fournisseurs et la façon dont un appel au modèle est fait.
- [Ce que René peut et ne peut pas faire](/fr/assistant/limits/) : quel modèle répond, et ce qui est masqué pour le fournisseur cloud.
