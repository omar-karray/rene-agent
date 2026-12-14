---
title: "Se connecter"
description: "La page de connexion de René, ses messages, la durée d'une session, la déconnexion, les deux rôles, et ce qui change quand plusieurs personnes utilisent René en même temps."
sidebar:
  order: 135
---

Sur un déploiement qui a la connexion, chaque adresse de René s'ouvre d'abord sur une page de connexion. Cette page décrit cette page, ce que veulent dire ses messages, la durée d'une session, les rôles, et ce qui change quand plusieurs personnes utilisent René ensemble. Une machine sans connexion, comme la pile d'un développeur, n'a pas cette page et tourne en session locale ([Réglages et état du système](/fr/app/settings/)). Les libellés sont ceux du produit.

## La page de connexion

La page est à `/connexion`. Elle est sombre, comme René. Elle montre la marque de René, le nom « René » et sa ligne, « le copilote des Product Owners de Cadenza », et en bas la mention « Cadenza est un éditeur SaaS fictif. » Un sélecteur FR / EN se tient à côté du formulaire : la page parle français par défaut et anglais sur demande.

Le formulaire a deux champs et un bouton :

- « Identifiant ou e-mail » ;
- « Mot de passe », avec une commande pour l'afficher ou le masquer (« Afficher le mot de passe », « Masquer le mot de passe ») ;
- « Se connecter », qui dit « Connexion… » pendant la vérification.

L'identifiant et le mot de passe sont remis par la personne qui fait tourner le déploiement. Il n'y a pas d'inscription sur la page. Une fois connecté, vous arrivez là où vous alliez, ou sur l'écran d'accueil.

## Ce que veulent dire les messages

| Message | Quand |
|---|---|
| « Identifiant ou mot de passe incorrect. » | Le nom ou le mot de passe est faux. La page ne dit pas lequel. |
| « Trop de tentatives. Réessayez dans quelques minutes. » | Trop d'essais ratés : le compte, ou l'adresse réseau, est verrouillé un moment. |
| « Votre session a expiré. » | La session s'est terminée. La page ajoute « Reconnectez-vous pour reprendre où vous en étiez. » ou, quand elle connaît la page voulue, que la connexion vous y ramène. |
| « Vous êtes déconnecté. » | Vous vous êtes déconnecté. « Reconnectez-vous quand vous voulez. » |
| « Accès refusé » | Vous êtes connecté, mais votre compte n'a pas accès à la page demandée. La page nomme le compte et dit « Demandez l'accès à un administrateur. » Elle propose aussi « Se déconnecter ». |

## Combien de temps dure une session

Une session dure au plus **12 heures** et se termine après **2 heures sans activité**. Quand elle se termine, le clic suivant vous mène à la page de connexion avec « Votre session a expiré. » Cinq mots de passe faux sur un compte en dix minutes verrouillent ce compte pendant quinze minutes. Vingt essais ratés depuis une même adresse réseau en dix minutes verrouillent aussi cette adresse un moment.

## Se déconnecter

Le menu du compte, l'avatar à droite de l'en-tête, a « Se déconnecter ». Il ferme la session de René, de Plane et de la boîte de réception à la fois : une seule connexion couvre les trois. Il vous mène à la page de connexion avec « Vous êtes déconnecté. »

## Les rôles

Un compte a l'un de deux rôles. Le menu du compte montre le rôle.

| Rôle | Peut |
|---|---|
| « Administrateur » | Tout : utiliser René App, lancer et modifier depuis la console développeur, et ouvrir Plane et la boîte de réception. |
| « Relecteur » | Utiliser René App, ouvrir Plane et la boîte de réception, et **lire** la console développeur sans rien changer. Une commande qui changerait quelque chose dans la console est désactivée, avec la note « Admins only: this account is read-only ». |

## Plusieurs personnes en même temps

Chaque personne a ses propres conversations avec René : les fils d'une autre personne ne vous sont pas montrés. Chaque personne a aussi sa propre session d'analyse guidée. Quand une personne analyse un retour, « Flux » l'affiche « En cours d'analyse par » suivi de son nom, et les analyses des autres le sautent, si bien que deux personnes ne décident jamais le même retour. Une réservation se libère d'elle-même après **30 minutes** sans décision, et quand son titulaire arrête la session, si bien qu'un onglet fermé ne bloque personne. Voir [Analyse guidée](/fr/app/guided-analysis/).

## Sous le capot

La barrière qui se tient devant chaque adresse est décrite sur [Connexion et accès](/fr/core/sign-in/).
