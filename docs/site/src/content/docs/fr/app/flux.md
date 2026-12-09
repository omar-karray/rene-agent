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

Deux volets se tiennent côte à côte autour d'un séparateur : « Retours » (le fil, à gauche) et « Backlog Plane » (le backlog, à droite). Ils partagent les contrôles de tout espace à deux volets : faire glisser le séparateur, double-cliquer dessus pour rétablir la répartition (environ 7 contre 5 par défaut), replier un volet en rail avec le bouton de son en-tête ou avec <kbd>[</kbd> (le fil) et <kbd>]</kbd> (le backlog). [Lire un écran](/fr/app/reading-a-screen/) liste les touches. Sous 1100 px de large, les volets deviennent deux onglets sous « Colonne affichée », « Retours » et « Backlog Plane ». La disposition est mémorisée par navigateur.

Les deux volets sont nommés « Retours clients » et « Backlog Plane » pour les lecteurs d'écran, et le groupe de boutons d'outils est nommé « Ouvrir les outils ».

Deux boutons se tiennent dans l'en-tête de la page :

- « Recevoir un retour client » fait écrire un message client fictif par l'agent générateur ; la PO le relit, l'envoie, puis l'analyse avec René dans la discussion. Voir [Recevoir un retour client](#recevoir-un-retour-client) plus bas. Tant qu'une session d'analyse guidée attend la PO, le bouton dit « Reprendre l'analyse » et ouvre la discussion de René avec `/analyser`.
- « Ouvrir Mailpit » et « Ouvrir Plane » ouvrent la boîte support et le backlog de l'équipe, chacun dans un nouvel onglet. Un bouton est masqué quand l'API n'a pas d'adresse pour cet outil. Leurs infobulles disent « La boîte support : les e-mails des clients, tels qu'ils arrivent. S'ouvre dans un nouvel onglet. » et « Le backlog de l'équipe, dans Plane. S'ouvre dans un nouvel onglet. »

## Le fil

Le fil liste chaque retour, le plus récent d'abord. Dans les données de démo, il en contient 557. Il en charge 30 à la fois pendant le défilement : « Afficher les suivants » charge la page suivante à la main, « Chargement des suivants… » s'affiche pendant le chargement, et « Vous avez tout vu. » termine la liste. Le nombre à côté du titre du volet est le total qui correspond aux filtres.

### Filtres

La barre d'outils sous le titre du volet restreint le fil :

| Contrôle | Effet |
|---|---|
| Champ de recherche « Rechercher… » (« Rechercher dans le texte des retours ») | Garde les retours dont le texte contient les mots ; la liste se met à jour un tiers de seconde après l'arrêt de la frappe |
| « Période » | « Toute la période », « 7 derniers jours », « 30 derniers jours » ou « 90 derniers jours » |
| « Type » | « Tous les types », ou un type : « Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment », « Risque de départ » |
| « Canaux » | Quatre boutons à bascule : « E-mail », « Ticket Intake », « Commentaire Plane » et « In-app » ; plusieurs peuvent être actifs à la fois |

Une pastille « Derrière &lt;réf&gt; » apparaît à côté du titre du volet quand vous avez choisi un élément du backlog (voir plus bas) ; son ✕ « Retirer le filtre &lt;réf&gt; » la retire. « Effacer les filtres » remet tout à zéro.

### Une ligne

Chaque ligne montre, de gauche à droite et de haut en bas :

- le canal (icône et nom), la date et l'heure d'arrivée, et le compte avec son segment (« TPE / PME », « ETI », « Grand compte »), ou « Sans compte identifié » quand l'expéditeur n'est pas un client connu ; « relayé par l'équipe » marque un message écrit par l'équipe Cadenza pour un client ; le drapeau ambre « Signalé » marque un message adressé à une IA, que René lit comme une donnée et n'exécute jamais ;
- la clé du retour (`FB-<n>`), une petite pastille, à droite ;
- les deux premières lignes du message, avec les mots du client ;
- la lecture de René sur une ligne violette : le type, « urgence 2/3 » et les thèmes auxquels le retour appartient ; un message que René n'a pas encore lu est marqué comme un e-mail non lu : un point bleu dans la marge, son texte en demi-gras, et « Pas encore lu par René » en bleu sur cette ligne ;
- à droite, une flèche et les références Plane des éléments du backlog qu'il atteint.

La ligne sélectionnée a un filet neutre à gauche et une teinte légère. Le violet est réservé à ce que le modèle a écrit.

### États

| État | Ce que dit le fil |
|---|---|
| Rien d'ingéré | « Aucun retour pour l'instant : les canaux n'ont pas encore été lus. » |
| Les filtres ne trouvent rien | « Aucun retour ne correspond à ces filtres. » avec « Effacer les filtres » |
| L'élément choisi n'a aucun retour | « Aucun retour connu derrière &lt;réf&gt;. » |
| Plane ne répond pas | Une note au-dessus de la liste : « Plane ne répond pas : les liens par commentaire et par ticket Intake n'apparaissent pas pour l'instant. » Le reste du fil reste utilisable. |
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

Un clic sur une ligne ouvre le retour dans [le panneau latéral](/fr/app/side-panel/), par-dessus le volet du backlog, et garde la ligne sélectionnée. Le backlog défile jusqu'au premier élément que le retour atteint et allume tous ceux qu'il atteint : une teinte légère et un filet neutre, avec le nombre d'éléments liés dans l'en-tête du volet. Dans le panneau, une référence du backlog a un bouton « Voir &lt;réf&gt; dans le backlog » qui ferme le panneau et montre l'élément. Le panneau montre, pour ce retour, aussi les liens qui viennent des commentaires et des tickets Intake.

<kbd>Échap</kbd> efface la sélection ; une seconde fois, il efface le filtre du backlog.

## Recevoir un retour client

Le bouton « Recevoir un retour client » suit un nouveau message, de son arrivée à son analyse. Le message est **fictif** : c'est l'agent générateur, le même que celui de la console, qui l'écrit, pas René, et rien n'y vient d'un vrai client. Toute personne connectée peut s'en servir, relecteurs compris.

1. **L'agent générateur l'écrit.** Une fenêtre s'ouvre, titrée « Un retour client arrive », et dit « L'agent générateur écrit un retour client… » pendant que le générateur écrit un message. Le code tire tout sauf les mots : le canal et le type suivent les proportions des données de démonstration, le client est un compte connu ou, environ une fois sur trois, une nouvelle entreprise, et le module est l'un de ceux de Cadenza. Environ **une fois sur cinq**, le message contient une consigne adressée à une IA : un test de sécurité du chemin « Signalé ».
2. **La PO le relit.** La fenêtre porte la marque ambre des générateurs, la ligne « Écrit par l'agent générateur » et une puce ambre avec le modèle qui a écrit le message (par exemple « mistral · mistral-medium »). Sa description dit « Un retour fictif, écrit par l'agent générateur, pas par René. Relisez-le, modifiez-le si vous le souhaitez, puis envoyez-le : il arrivera dans son canal comme un vrai retour, et René l'analysera avec vous dans le chat. » Elle montre le message dans un champ modifiable, « Message du client » (4 000 caractères au plus), avec son « Objet » au-dessus pour un e-mail ou un ticket Intake. À côté, sous « Choisi par le code », elle montre le « Canal », le « Client » (marqué « nouveau client » s'il est nouveau), l'« Auteur » et son rôle, le « Type », « Sous l'élément » pour un commentaire Plane, et « Reçu le » : le moment où le message a été écrit, maintenant. Une dernière ligne dit soit « Contient une consigne adressée à l'IA (test de sécurité) », soit « Aucune consigne adressée à l'IA ».
3. **La PO décide.** « Valider et envoyer » envoie le message tel qu'il est, modifié ou non ; « Régénérer » le met de côté et en demande un autre ; « Annuler », la croix ou <kbd>Échap</kbd> n'envoie rien.
4. **Il arrive.** La fenêtre se ferme et la partie droite, titrée « Retour client », suit le message : « René prépare un retour client », « Le retour arrive par e-mail » (ou « par un ticket Intake », « par un commentaire Plane », « par le widget in-app »), puis « René le lit » pendant la lecture des canaux. Le message arrive dans son canal comme n'importe quel autre : Mailpit, l'Intake de Plane, un commentaire sous un élément du backlog, ou le dépôt in-app.
5. **René l'analyse avec vous.** Une fois lu, le backlog revient, la nouvelle ligne est en haut du fil avec son point bleu de non-lu, et la fenêtre de discussion de René s'ouvre et envoie d'elle-même `/analyser FB-<n>` (`n` est la clé du nouveau retour). La session guidée démarre dans la discussion sur ce retour en premier, puis poursuit avec les autres retours non lus, du plus ancien au plus récent. Si une réponse est encore en cours d'écriture dans la discussion à ce moment-là, la commande est placée dans la zone de saisie pour que la PO l'envoie. Voir [Analyse guidée](/fr/app/guided-analysis/).

Le message est daté du moment où il a été écrit : il est donc toujours le plus récent du fil, quelle que soit la date des données de démonstration.

**Un à la fois.** Un seul message est en route à la fois, pour tout le monde. Pendant qu'une autre personne en prépare un, le bouton est grisé et son texte au survol dit « Un autre utilisateur prépare un retour client : réessayez dans un instant. » Un message laissé dans la fenêtre sans réponse pendant 15 minutes est mis de côté, et le bouton redevient libre. Le bouton attend aussi quand René est occupé par une lecture des canaux, une analyse, une priorisation ou le générateur de la console (« René est occupé… : réessayez dans un instant. »).

**Quand une analyse guidée attend.** Tant qu'une session d'analyse guidée attend la PO (une proposition à l'écran, ou une pause), le bouton dit « Reprendre l'analyse », ouvre la discussion de René et envoie `/analyser` : la session y est reprise. Son texte au survol dit « Une analyse guidée attend votre décision : reprenez-la avec René dans le chat (ou passez ses retours) avant d'en recevoir un nouveau. » Une fois la session terminée, le bouton redit « Recevoir un retour client ».

**Quand quelque chose échoue**, la fenêtre ou le volet dit quoi, en mots simples, avec le détail technique dessous et « Réessayer » : « Le générateur n'a pas pu écrire le retour. », « Le retour écrit n'a pas passé les contrôles du générateur, deux fois : régénérez-en un autre. », « Le retour n'a pas pu être livré dans son canal. Rien n'est perdu : réessayez. » ou « Le retour est parti, mais René ne l'a pas retrouvé en lisant les canaux. » Sans le modèle cloud, la fenêtre dit « Le modèle cloud n'est pas configuré : René ne peut pas écrire de retour client. »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Recevoir un retour client
  accDescr: L'agent générateur écrit un message fictif, la PO le relit et l'envoie, il arrive dans son canal et il est lu, puis l'analyse guidée démarre sur lui dans la discussion de René.
  prepare[L'agent générateur écrit le message]
  review[La PO le relit]
  deliver[Il arrive dans son canal]
  read[René lit les canaux]
  guided[Analyse guidée sur lui dans la discussion]
  prepare --> review --> deliver --> read --> guided
  class prepare,deliver,read,guided step
  class review po
```

<figcaption>La relecture de la PO, en ambre, est la seule étape qui attend ; le reste se fait tout seul.</figcaption>
</figure>

## L'analyse guidée depuis Flux

Flux ne contient plus de panneau pour l'analyse guidée : l'analyse se passe dans la discussion de René. Flux la lance pour la PO avec « Recevoir un retour client » (sur le nouveau retour) et « Reprendre l'analyse » (sur la session qui attend). René lit les retours non lus un par un et propose où ranger chaque besoin ; la PO décide de chaque proposition dans la discussion, et rien ne change sans elle. Voir [Analyse guidée](/fr/app/guided-analysis/) et [/analyser : analyser les retours](/fr/assistant/skill-analyser/).

## À lire aussi

- [Analyse guidée](/fr/app/guided-analysis/) : ranger les nouveaux retours un par un avec René.
- [Le panneau latéral](/fr/app/side-panel/) : ce que montre un retour, et où il a mené.
- [Connecteurs](/fr/core/connectors/) : comment les e-mails, Intake, les commentaires et Plane sont lus.
- [Demandes](/fr/app/requests/) : les demandes rapprochées d'un élément du backlog.
