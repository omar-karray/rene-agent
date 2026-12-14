---
title: "Flux"
description: "L'écran Flux : le fil des retours et le backlog côte à côte, filtres et liens."
sidebar:
  order: 50
---

« Flux » montre ce que disent les clients, à mesure que ça arrive, à côté du travail déjà planifié dans Plane, et les liens entre les deux. La PO s'en sert pour lire les retours eux-mêmes, pour trouver les retours derrière un élément du backlog, et pour voir où un message a mené. Cette page liste les volets, les outils, les filtres, les états et les liens de l'écran. Un **retour** est un message d'un client : un e-mail, un ticket Intake, un commentaire sous un élément Plane ou un message in-app. Le **backlog** est l'ensemble des éléments de travail déjà dans Plane.

<img src="/screens/fr/light/flux.png" alt="L'écran Flux : les retours clients à gauche, le backlog Plane à droite." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/flux.png" alt="L'écran Flux : les retours clients à gauche, le backlog Plane à droite." class="light:sl-hidden" loading="lazy" />

## Le fil et le backlog

Le titre de l'écran est « Flux ». Son sous-titre dit ce qu'il contient : les retours clients à gauche, à mesure qu'ils arrivent, avec la lecture de René, et le backlog Plane à droite ; cliquez un retour pour l'ouvrir dans le panneau et voir où il a mené, ou un élément du backlog pour ne garder que les retours derrière lui.

Deux volets se tiennent côte à côte autour d'un séparateur : « Retours » (le fil, à gauche) et « Backlog Plane » (le backlog, à droite). Ils partagent les contrôles de tout espace à deux volets : faire glisser le séparateur, double-cliquer dessus pour rétablir la répartition (environ 7 contre 5 par défaut), replier un volet en rail avec le bouton de son en-tête ou avec <kbd>[</kbd> (le fil) et <kbd>]</kbd> (le backlog). [Lire un écran](/fr/app/reading-a-screen/) liste les touches. Sous 1100 px de large, les volets deviennent deux onglets sous « Colonne affichée », « Retours » et « Backlog Plane ». La largeur des volets est gardée dans le navigateur d'une visite à l'autre ; un repli ne dure que le temps de la visite.

Les deux volets sont nommés « Retours clients » et « Backlog Plane » pour les lecteurs d'écran, et le groupe de boutons d'outils est nommé « Ouvrir les outils ».

Deux sortes de boutons se tiennent dans l'en-tête de la page :

- « Recevoir un retour client » est un outil de test pour les admins et les relecteurs : il fait écrire un message client fictif par l'agent générateur (ou par la PO) ; la PO le relit et l'envoie, et il arrive dans son canal. Rien ne part dans la discussion de René. Voir [Recevoir un retour client](#recevoir-un-retour-client) plus bas. Seuls les admins et les relecteurs peuvent l'utiliser.
- « Ouvrir Mailpit » et « Ouvrir Plane » ouvrent la boîte support et le backlog de l'équipe, chacun dans un nouvel onglet. Un bouton est masqué quand l'API n'a pas d'adresse pour cet outil. Leurs infobulles disent « La boîte support : les e-mails des clients, tels qu'ils arrivent. S'ouvre dans un nouvel onglet. » et « Le backlog de l'équipe, dans Plane. S'ouvre dans un nouvel onglet. »

## Le fil

Le fil est la boîte de réception de la PO : tous les retours, du plus récent au plus ancien, chargés 30 par 30 au fil du défilement. « Afficher les suivants » charge la page suivante à la main, « Chargement des suivants… » s'affiche pendant le chargement, et « Vous avez tout vu. » termine la liste. Le nombre à côté du titre du volet est le nombre de retours qui correspondent à la vue et aux filtres.

### Les vues

Sous le titre du volet, « Vues » est une barre de cinq vues, chacune avec son nombre : « À lire » (les retours que la PO n'a pas ouverts), « Non analysés » (René ne les a pas lus), « Analysés », « Signalés » et « Tous ». La vue par défaut est « Tous » : les lignes non ouvertes se repèrent à leur point. Un volet trop étroit pour la barre montre les vues dans un menu.

### Recherche et filtres

« Rechercher… » (rechercher dans le texte des retours) garde les retours dont le texte contient les mots ; la liste se met à jour un tiers de seconde après la fin de la frappe. Le bouton « Filtres », avec un badge qui compte ce qui est appliqué, ouvre un menu en sections, chaque valeur avec son nombre :

| Section | Valeurs |
|---|---|
| « État de l'analyse » | « Pas encore lu par René », « Besoin à décider », « Besoins à traiter », « Analysé », « Hors analyse » |
| « Canal » | « E-mail », « Ticket Intake », « Commentaire Plane », « In-app » ; plusieurs peuvent être cochés |
| « Type » | « Demande de fonctionnalité », « Bug », « Mixte » (un message qui porte les deux types à la fois), puis tout autre type que des retours portent : « Ergonomie », « Question », « Compliment », « Risque de départ » |
| « Période » | « Toute la période », « 7 derniers jours », « 30 derniers jours », « 90 derniers jours » (une seule à la fois) |
| « Compte ou segment » | « TPE / PME », « ETI », « Grand compte » |
| « Lien » | « Lié à une demande », « Sans demande », « Dans Plane », « Pas dans Plane », « Derrière un bug S1 » |

Chaque filtre appliqué s'affiche en pastille sous la zone de recherche (« Canal : E-mail »), avec sa croix « Retirer le filtre … » ; « Tout effacer » les retire tous. Une pastille « Derrière &lt;réf&gt; » apparaît à côté du titre du volet quand un élément du backlog est choisi (voir plus bas) ; sa croix « Retirer le filtre &lt;réf&gt; » la retire.

### L'affichage du volet

Le bouton « Affichage du volet », dans l'en-tête du volet, porte deux choix gardés dans le navigateur : « Disposition », « Barre de vues » (une barre au-dessus de la liste) ou « Rail de vues » (un rail de vues à gauche de la liste, qui se replie en menu sur un volet étroit), et « Densité », « Confortable » (trois lignes par retour) ou « Compacte » (une ligne par retour, la clé et l'heure exacte dans l'infobulle).

### Une ligne

Chaque ligne, en densité confortable, montre de haut en bas :

- **Qui et quand** : le canal (icône et nom), l'heure d'arrivée en temps relatif (« 12 min », « 3 h », « hier », puis une date ; la date exacte dans l'infobulle), le compte avec son segment, ou « Sans compte identifié » quand l'expéditeur n'est pas un client connu ; « relayé par l'équipe » marque un message écrit par l'équipe Cadenza pour un client ; le drapeau ambre « Signalé » marque un message adressé à une IA, que René lit comme une donnée sans jamais lui obéir ; la clé du retour en petite pastille, à droite.
- **Les mots** : les deux premières lignes du message, dans les mots du client.
- **La ligne de René** : la marque de René, le nombre de besoins à partir de 2 (« 2 besoins »), le type, l'urgence (« urgence 2/3 »), puis une pastille par besoin qui dit où il en est : la clé de sa demande, « à décider », « plus tard » ou « sans suite ». Trois pastilles au plus, puis « +N ». La carte au survol d'une pastille nomme le besoin (« Besoin 2 sur 3 ») et sa phrase ; un clic sur une pastille ouvre le panneau sur la carte de ce besoin. Un message signalé n'a pas de pastille. Quand René n'a pas lu le retour, la ligne dit « Pas encore lu par René » ; les autres états sont « Besoin à décider », « n besoins à traiter », « Hors analyse » et « En cours d'analyse par … » (la session d'une autre personne).
- À droite de la ligne, une flèche et les références Plane des éléments du backlog que le retour atteint.

**Deux états qui ne se mélangent jamais.** La gouttière de gauche est celle de la PO : un point neutre et un texte de graisse moyenne (« Non ouvert ») tant que la PO n'a pas ouvert le retour, puis normal (« Ouvert »). La ligne de René est celle de René. Ouvrir un retour dans le panneau le marque comme ouvert ; « Marquer comme non lu » / « Marquer comme lu », sur la ligne, dans la barre de sélection ou avec <kbd>u</kbd>, le remet en arrière ou en avant. Quand René travaille sur un retour pendant un traitement, la ligne montre son étape et « en file, 3e sur 12 » pendant qu'il attend ; voir [René au travail](/fr/app/rene-at-work/).

La ligne choisie a un filet neutre à gauche et une teinte claire, et le curseur du clavier a un anneau. Le violet est réservé à ce que le modèle a écrit.

### Sélectionner plusieurs retours

Au survol, une case apparaît dans la gouttière de gauche de la ligne ; dès qu'une ligne est cochée, chaque ligne montre sa case (<kbd>Maj</kbd>-clic coche une plage). La barre de sélection remplace alors la recherche : « Tout cocher » ou « Décocher tout », le nombre (« 3 sélectionnés »), « Marquer comme lu » et « Marquer comme non lu », et « Envoyer à l'analyse », qui ouvre la discussion de René et envoie `/analyser FB-<a> FB-<b>` pour les retours cochés que René n'a pas lus. Le bouton est grisé quand aucune ligne cochée n'attend l'analyse. [Analyse guidée](/fr/app/guided-analysis/) prend le relais.

### Clavier

Le fil a ses propres touches, comme un client de messagerie. Elles n'agissent jamais pendant une saisie dans un champ, avec un modificateur autre que <kbd>Maj</kbd>, ni sous une boîte de dialogue ou un menu : <kbd>j</kbd> / <kbd>k</kbd> déplacent le curseur (avec <kbd>Maj</kbd>, elles étendent la sélection ; panneau ouvert, il suit le curseur), <kbd>o</kbd> ou <kbd>Entrée</kbd> ouvre, <kbd>u</kbd> marque lu ou non lu (<kbd>U</kbd> : toute la vue lue), <kbd>x</kbd> coche, <kbd>a</kbd> envoie les lignes cochées à l'analyse, <kbd>/</kbd> va à la recherche et <kbd>?</kbd> ouvre « Raccourcis clavier », une feuille qui les liste. <kbd>[</kbd> et <kbd>]</kbd> replient les volets. Une ligne « Raccourcis » au pied du volet montre les principaux. [Lire un écran](/fr/app/reading-a-screen/) en donne le tableau.

### États

| État | Ce que dit le fil |
|---|---|
| Rien d'ingéré | « Aucun retour pour l'instant : les canaux n'ont pas encore été lus. » |
| Les filtres ne donnent rien | « Aucun retour ne correspond à ces filtres. » avec « Effacer les filtres » |
| Tout est lu, dans la vue « À lire » | « Vous avez tout lu. Les nouveaux retours arriveront ici. » avec un lien « Voir tous les retours » |
| L'élément du backlog choisi n'a aucun retour | « Aucun retour connu derrière &lt;réf&gt;. » |
| Plane ne répond pas | Une note au-dessus de la liste : « Plane ne répond pas : les liens par commentaire et par ticket Intake n'apparaissent pas pour l'instant. » Le reste du fil reste utilisable. |
| Un marquage de lecture n'a pas été enregistré | « Le marquage n'a pas été enregistré : réessayez. » |
| L'API échoue | Une note rouge avec le détail technique, comme décrit dans [Lire un écran](/fr/app/reading-a-screen/) |

Pendant le chargement de la première page, des lignes grises tiennent la place.

## Le backlog

Le volet du backlog liste les éléments de travail Plane du projet, en lecture seule, les plus soutenus d'abord. Dans les données de démo, il en contient 37. Sous le titre figurent le compte (« 37 éléments ») et la clé du projet ; une pastille sombre « 3 éléments liés » montre combien d'éléments le retour sélectionné atteint. Le bouton « Relire Plane » récupère à nouveau le backlog et les liens des retours. Les en-têtes de colonnes sont « Élément », « Titre » et « Retours ».

Une ligne montre :

- une marque d'état dont l'infobulle est le groupe d'états de Plane : « À faire », « Prévu », « En cours », « Livré » (en vert) ou « Annulé » ;
- la référence Plane et le titre ;
- une étiquette violette « par René » quand René a rédigé la story, que la PO l'a approuvée et qu'elle a été poussée dans Plane (l'infobulle nomme la story) ;
- le nombre de retours derrière l'élément, ou un tiret quand il n'y en a aucun ; l'infobulle dit « 29 retours derrière cet élément » ou « aucun retour derrière cet élément » ;
- une flèche qui ouvre l'élément dans Plane dans un nouvel onglet (« Ouvrir &lt;réf&gt; dans Plane »).

L'infobulle de la ligne dit « Ne garder que les retours derrière &lt;réf&gt; ». L'infobulle de « par René » dit « Story US-&lt;n&gt; rédigée par René, validée par le PO, puis poussée dans Plane. » Une ligne allumée par le retour sélectionné est annoncée aux lecteurs d'écran par « Lié au retour choisi ».

Un clic sur une ligne choisit l'élément : le fil ne garde que les retours derrière lui (la pastille « Derrière &lt;réf&gt; » apparaît), et la ligne se déplie sous « Demandes liées » : les demandes rapprochées de cet élément, chacune avec « rapprochée par René » et un verdict (« même besoin », « le couvre », « en partie », « voisin » ou « différent ») et le numéro de la story rédigée pour elle. Sans demande, la ligne dit « Aucune demande liée : les retours viennent de commentaires ou de tickets Intake. » Un second clic sur la même ligne retire le filtre.

Dans les données de démo, l'élément « Journal d'audit des actions des administrateurs » est lié au retour « Demande de journal d'audit », un e-mail qui l'atteint par une demande rapprochée.

| État | Ce que dit le backlog |
|---|---|
| Le projet Plane n'a aucun élément | « Le projet Plane n'a aucun élément pour l'instant. » |
| Le projet Plane n'existe pas encore | « Le projet Plane attendu n'existe pas encore : il est créé au chargement des données de démonstration. » |
| Plane ne répond pas | « Plane ne répond pas pour l'instant. Les retours restent consultables ; le backlog reviendra dès que Plane répondra. » avec « Réessayer » |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Comment un retour atteint un élément du backlog
  accDescr: Un retour atteint un élément de travail Plane de quatre façons : par une demande que René a rapprochée de cet élément, par une story que René a poussée, par un commentaire posté sous l'élément, ou parce qu'il est arrivé comme ticket Intake.
  feedback[Retour]
  request[Demande rapprochée de l'élément]
  story[Story poussée par René]
  comment[Commentaire sous l'élément]
  intake[Ticket Intake]
  item[Élément de travail Plane]
  feedback --> request --> item
  feedback --> story --> item
  feedback --> comment --> item
  feedback --> intake --> item
  class feedback src
  class request,story step
  class comment,intake src
  class item ext
```

<figcaption>Le lien entre un retour et un élément du backlog est de l'un de ces quatre types ; le panneau latéral dit lequel.</figcaption>
</figure>

## Ouvrir un retour

Un clic sur une ligne, un clic sur la pastille d'un besoin, ou <kbd>o</kbd> ouvre le retour dans le [panneau latéral](/fr/app/side-panel/), par-dessus le volet du backlog, et garde la ligne sélectionnée. Le backlog défile jusqu'au premier élément que le retour atteint et allume chaque élément atteint : une teinte discrète et un filet neutre, avec le nombre d'éléments liés dans l'en-tête du volet. Dans le panneau, une référence du backlog a un bouton « Voir &lt;réf&gt; dans le backlog » qui ferme le panneau et montre l'élément. Le panneau montre, pour ce retour, les liens qui viennent aussi des commentaires et des tickets Intake. La ligne d'état du panneau (« Pas encore lu par René », « Besoin à décider », « n besoins à traiter », « Lecture de René »…) est vivante : elle suit la ligne du retour dans le fil, donc elle change d'elle-même quand René commence ou finit de lire, ou quand un besoin est réglé depuis le panneau, la discussion ou une autre page, sans rechargement.

<kbd>Échap</kbd> va de l'intérieur vers l'extérieur : il ferme d'abord le panneau ; puis, à chaque appui, il décoche les lignes cochées, efface le retour choisi, puis efface le filtre du backlog.

## Recevoir un retour client

Le bouton « Recevoir un retour client » est un outil pour tester René, réservé aux **admins et aux relecteurs**. Il suit un nouveau message depuis son écriture jusqu'à son arrivée, et éventuellement jusqu'à son analyse. Le message est **fictif** et rien n'y vient d'un vrai client. Rien n'est envoyé dans la fenêtre de discussion de René.

Le premier choix de la fenêtre est « Qui écrit le retour » : « Générer » ou « Écrire ».

**« Générer » : l'agent générateur l'écrit.** L'agent générateur, le même que celui de la console, écrit le message avec le modèle choisi sous « Modèle » (menu « Le modèle du générateur »). Un modèle auto-hébergé est décrit par « Auto-hébergé : rien ne quitte la machine, pas de masquage » ; un modèle cloud par « Cloud : le garde du canon masque et refuse tout texte hors canon ». Seuls les modèles vérifiés pour les réponses JSON sont proposés ; s'il n'y en a aucun, la fenêtre dit d'utiliser « Écrire » ou de vérifier un modèle dans la console. Sous « Réglages tirés par le code », la fenêtre montre ce que le code a décidé avant que le modèle écrive : le canal et le type (selon les proportions des données de démo), le client (un compte connu ou, environ une fois sur trois, une nouvelle entreprise : « Nouveau client »), le « Module » (l'un de ceux de Cadenza, ou « Au hasard »), l'auteur et la date. « Tirer à nouveau » tire de nouveau les réglages, et chacun peut être changé. Un interrupteur « Glisser une consigne adressée à l'IA » transforme le message en test de sécurité : René doit le signaler, jamais le suivre. Le champ « Consigne (facultatif) » oriente le rédacteur (par exemple « un client pressé, qui mélange deux demandes »). Un aperçu repliable, « Ce qui est envoyé au modèle », montre les appels exactement tels qu'ils partiront, après masquage quand le modèle est un modèle cloud, en lecture seule. Puis « Générer ».

**« Écrire » : la PO l'écrit.** Aucun modèle n'est appelé : le texte part tel qu'il est écrit. La PO choisit le « Type attendu », le « Client » (un compte connu ou « Aucun compte »), l'« Auteur », et pour un commentaire Plane l'élément du backlog où il va (« Sous l'élément du backlog »), puis « Relire ».

**La relecture.** La fenêtre montre le message dans un champ modifiable, « Message du client » (4 000 caractères au plus), avec son « Objet » au-dessus pour un e-mail ou un ticket Intake. Le bandeau dit « Écrit par l'agent générateur » ou « Écrit par vous », et les faits à côté disent qui les a choisis : « Choisi par le code » ou « Choisi par vous » (le « Canal », le « Client », l'« Auteur », le « Type », « Sous l'élément » pour un commentaire Plane, et « Reçu le » : le moment où le message a été écrit, maintenant). Une dernière ligne dit « Contient une consigne adressée à l'IA (test de sécurité) » ou « Aucune consigne adressée à l'IA ». Le texte généré est une donnée client : il est affiché comme du texte et jamais suivi.

**« Après l'envoi »** est le choix de la PO, gardé dans le navigateur : « Laisser non lu » (par défaut : le retour arrive non lu dans Flux et rien d'autre ne démarre) ou « Lancer l'analyse » (une fois le retour arrivé, l'analyse du pipeline démarre et lit tous les retours non lus, celui-ci compris).

**La PO décide.** « Valider et envoyer » envoie le message tel qu'il est, modifié ou non ; « Régénérer » le met de côté et en demande un autre ; « Modifier les réglages » revient aux réglages ; « Annuler », la croix ou <kbd>Échap</kbd> n'envoie rien.

**Il arrive.** La fenêtre suit le message par étapes : « Écrit par l'agent générateur » (ou « Écrit par vous »), « Le retour arrive par e-mail » (ou « par un ticket Intake », « par un commentaire Plane », « par le widget in-app »), « Lu par l'ingestion » et, si elle est choisie, « L'analyse démarre ». Le message atteint son canal comme n'importe quel autre : Mailpit, l'Intake de Plane, un commentaire sous un élément du backlog, ou le dépôt in-app. À la fin, la fenêtre dit « &lt;clé&gt; est arrivé dans Flux » et, pour « Laisser non lu », « Il attend non lu dans Flux, en haut de la liste. » avec un bouton pour l'ouvrir. Avec l'analyse choisie, la fenêtre dit « Le modèle lit les nouveaux retours un par un. Vous pouvez fermer : l'analyse continue, et le retour montre sa lecture dès qu'elle arrive. » La page derrière ne change pas. Si l'analyse ne peut pas démarrer (un autre traitement est en cours), la fenêtre dit « L'analyse n'a pas pu démarrer (un autre traitement est en cours) : le retour reste non lu. »

Le message est daté du moment où il a été écrit : il est donc toujours le plus récent du fil, quelle que soit la date réglée pour les données de démo.

**Un seul à la fois.** Un seul message est en route à la fois, pour tout le monde. Tant qu'une autre personne en prépare un, le bouton est grisé et son texte au survol dit « Un autre utilisateur prépare un retour client : réessayez dans un instant. » Un message laissé dans la fenêtre sans réponse pendant 15 minutes est mis de côté, et le bouton est de nouveau libre. Le bouton attend aussi quand René est occupé par une lecture des canaux, une analyse, une priorisation ou le générateur de la console (« René est occupé… : réessayez dans un instant. »).

**Quand quelque chose échoue**, la fenêtre dit quoi, en mots simples, avec le détail technique dessous et « Réessayer » : « Le générateur n'a pas pu écrire le retour. Réessayez dans un instant. », « Le retour écrit n'a pas passé les contrôles du générateur, deux fois : régénérez-en un autre. », « Le retour n'a pas pu être livré dans son canal. Rien n'est perdu : réessayez. » ou « Le retour est parti, mais René ne l'a pas retrouvé en lisant les canaux. » Quand aucun modèle ne peut en écrire, la fenêtre dit « Aucun modèle ne peut écrire de retour pour l'instant : utilisez « Écrire ». »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Recevoir un retour client
  accDescr: L'agent générateur ou la PO écrit un message fictif, la PO le relit et l'envoie, il arrive dans son canal et l'ingestion le lit ; le choix de la PO décide ensuite si l'analyse démarre ou si le retour reste non lu.
  write[L'agent générateur<br/>ou la PO l'écrit]
  review[La PO le relit]
  deliver[Il arrive dans son canal]
  read[L'ingestion le lit]
  choice[Le choix de la PO<br/>après l'envoi]
  analyse[L'analyse démarre]
  unread[Laissé non lu dans Flux]
  write --> review --> deliver --> read --> choice
  choice -- Lancer l'analyse --> analyse
  choice -- Laisser non lu --> unread
  class write,deliver,read,analyse step
  class review,choice po
  class unread src
```

<figcaption>La relecture et le choix de la PO, en ambre, sont les seules étapes qui attendent ; le message ne va jamais dans la discussion de René.</figcaption>
</figure>

## Analyser depuis Flux

L'analyse des retours se passe dans la discussion de René. Flux la lance pour la PO depuis le fil : « Envoyer à l'analyse » (ou <kbd>a</kbd>) sur des lignes cochées, ou « Analyser » / « Décider avec René » dans le panneau, envoie `/analyser` à René, qui lit les retours un par un et propose où va chaque besoin ; la PO décide chaque étape dans la discussion ou dans le panneau, et rien ne change sans elle. [Analyse guidée](/fr/app/guided-analysis/) décrit les deux étapes. La fenêtre d'exemple n'envoie jamais rien dans la discussion : son « Lancer l'analyse » démarre à la place l'analyse du pipeline.

## À lire aussi

- [Analyse guidée](/fr/app/guided-analysis/) : ranger les nouveaux retours un par un avec René.
- [René au travail](/fr/app/rene-at-work/) : les lignes de file et d'étape sur les lignes pendant un traitement.
- [Le panneau latéral](/fr/app/side-panel/) : ce que montre un retour, et où il a mené.
- [Connecteurs](/fr/core/connectors/) : comment les e-mails, Intake, les commentaires et Plane sont lus.
- [Demandes](/fr/app/requests/) : les demandes rapprochées d'un élément du backlog.
