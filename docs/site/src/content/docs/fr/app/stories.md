---
title: "Stories"
description: "Comment René rédige les user stories, comment la PO les relit, les modifie, les valide, les laisse de côté ou les supprime, les envoie dans Plane, et que faire quand l'envoi échoue."
sidebar:
  order: 120
---

L'écran « Stories » est le bureau de relecture de la PO : il liste ce que René a rédigé, user stories et fiches de bug ensemble, et permet à la PO de relire un brouillon, d'en corriger les mots et de décider, un élément à la fois, ce qui part dans Plane. C'est le seul écran qui valide une story. Cette page s'adresse à la PO : elle décrit la liste et ses vues, les façons de faire rédiger une story, chaque champ d'un brouillon, les contrôles que René lui applique, les décisions, ce que Plane reçoit et que faire quand l'envoi échoue. Son sous-titre énonce le contrat : « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. »

Une **story** est une user story rédigée à partir d'une demande (une fonctionnalité que des clients réclament, voir [Demandes](/fr/app/requests/)) : René l'écrit, la contrôle et l'estime, puis elle attend la PO. Les mots d'un brouillon sont ceux de René, en violet avec la marque de René et une puce qui nomme le modèle et le run ; quand la PO les modifie, ses mots prennent la couleur et la marque de la PO à l'intérieur du texte de René ([Vos modifications et celles de René](/fr/app/your-edits/)). Les points, le verdict et les comptes sont ceux du code. Un bug ne devient pas une user story : il reçoit une **fiche de bug**, listée à côté des stories ([Bugs et fiches de bug](/fr/app/bugs/)).

<img src="/screens/fr/light/stories.png" alt="Le brouillon d'une story : le titre, les champs En tant que / je veux / afin que, les critères d'acceptation et les contrôles INVEST." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/stories.png" alt="Le brouillon d'une story : le titre, les champs En tant que / je veux / afin que, les critères d'acceptation et les contrôles INVEST." class="light:sl-hidden" loading="lazy" />

## La liste

L'écran a deux volets : la liste à gauche et le volet de lecture à droite (la story choisie par la PO, ou la première ligne de la vue). Sous 1100 px, ce sont deux onglets, « Stories » et « Lecture », un à la fois. Les touches <kbd>J</kbd> et <kbd>K</kbd> parcourent les lignes et <kbd>/</kbd> va à la recherche ; elles ne font rien quand la PO saisit du texte.

**Dispositions.** Un sélecteur, « Affichage », choisit « Liste et lecture » (par défaut) ou « Tableau par état », un tableau à une colonne par état, « À valider », « À renvoyer », « Envoyées dans Plane » et « De côté », où un élément s'ouvre dans un volet latéral par-dessus le tableau. Le navigateur retient le choix.

**Vues.** Quatre vues, « Vues », chacune avec son compte :

| Vue | Ce qu'elle contient |
|---|---|
| « Pour vous » | Ce qui demande la PO, en trois groupes : « En rédaction » (René le rédige maintenant : « René rédige… »), « À valider » (un brouillon qui attend la décision de la PO) et « À renvoyer » (validé, mais l'envoi dans Plane a échoué). |
| « Envoyées » | Les éléments validés et envoyés dans Plane, avec la vie d'un bug ensuite : « Corrigé dans Plane », « Réouvert ». |
| « De côté » | Les éléments que la PO a laissés de côté et peut reprendre. |
| « Toutes » | Tous les éléments. |

L'écran s'ouvre sur « Pour vous » quand quelque chose y attend, sinon sur « Toutes ». Une zone de recherche, « Rechercher une story, une demande… », filtre par mots. « Filtres » restreint la liste par « Type » (« Stories » ou « Fiches de bug »), « Demande », « Contrôles » (« INVEST à revoir », « Découpage suggéré ») et « Lot » (un lot, ou « Rédigées une à une » pour les stories rédigées une à une) ; « Tout effacer » les retire.

**Une ligne** montre le titre de l'élément, sa demande et des faits tels que « 8 pts », « INVEST validée » ou « INVEST à revoir » (survols : « INVEST validée : aucun critère bloquant », « INVEST à revoir : au moins un critère bloquant »), le lot (« lot RUN-<n> ») et son état :

| État | Sens |
|---|---|
| « René rédige… » | Un brouillon en cours d'écriture. |
| « À valider » | Un brouillon en pause à la relecture, qui attend la PO. |
| « Validée, envoi à reprendre » | Validée, mais l'envoi dans Plane a échoué. |
| « Validée, envoi en cours » | Validée ; l'envoi est en cours. |
| « Envoyée » | Envoyée : un élément de travail existe dans Plane. |
| « Corrigé dans Plane », « Réouvert » | La vie d'une fiche de bug relue depuis Plane ([Bugs et fiches de bug](/fr/app/bugs/)). |
| « De côté » | Laissée de côté par la PO. |

Quand une vue est vide, elle le dit : « Aucune story n'attend votre validation. » (avec un lien « Voir toutes les stories »), « Aucune story envoyée dans Plane pour l'instant. », « Aucune story laissée de côté. », « Aucune story ne répond à ces filtres. » ou, pour « Toutes », « Aucune story pour l'instant : René les rédige à partir d'une demande, dans la conversation. » Si la liste ne se charge pas : « Les stories ne se chargent pas. L'API ne répond pas : réessayez dans un moment. » avec « Réessayer ».

Une story s'ouvre aussi sur sa propre page (`/stories/<id>`) et dans le [panneau latéral](/fr/app/side-panel/) depuis les autres écrans ; le contenu est le même.

## Demander une story à René

Une story est rédigée par René, à partir d'une demande, sur la parole de la PO. Il y a trois façons de la demander, et toutes aboutissent à la même liste :

1. **« Rédiger avec René »** dans l'en-tête ouvre la fenêtre de René en mode Story : René demande quelle demande, et propose les premières du plan. ([Rédiger une story dans la conversation](/fr/assistant/stories-from-chat/) décrit l'échange et la commande `/story`.)
2. **« Rédiger la story »** dans le panneau ou sur la page d'une demande écrit `/story REQ-<n>` dans la zone de saisie de René et n'envoie rien ; la rédaction démarre quand la PO l'envoie (aide : « Prépare la commande dans le chat, sans quitter la page ; la rédaction démarre quand vous l'envoyez. »).
3. **Un lot** en rédige plusieurs en arrière-plan (section suivante).

Un bug ne se rédige pas en story (« Cette demande est un bug : elle part en triage par gravité, pas en user story. »), ni une demande qui n'existe pas ou n'a aucune preuve (« Cette demande n'existe plus, ou n'a aucune preuve. »). Une demande peut porter plusieurs stories ; une demande qui a déjà un brouillon en attente reçoit ce brouillon, pas un second.

Pendant que René travaille, l'élément apparaît dans « En rédaction » comme « René rédige la story de REQ-<n>… » avec les étapes « Rédaction · critique INVEST · révision si besoin · estimation » et la note « Environ une minute sur le modèle local. Vous pouvez relire une autre story : celle-ci arrive dans « Pour vous ». » Les étapes s'enchaînent côté serveur : la PO peut quitter la page. Dans le volet de lecture, une note compte le temps écoulé (« 12 s écoulées »).

## Rédiger les cinq premières

« Rédiger les 5 premières » dans l'en-tête rédige les premières fonctionnalités du plan en arrière-plan ; son menu « Options du lot » porte les réglages. Son texte d'aide dit : les premières fonctionnalités du plan, dans l'horizon ; René saute les bugs, les demandes qui ont déjà une story et celles déjà au backlog ; chaque story attend ensuite la validation de la PO, une à une.

- « Nombre de demandes » : de 1 à 20, 5 par défaut ; le bouton suit (« Rédiger les 5 premières »), « Lancement… » pendant le démarrage.
- Une case, « Reprendre aussi les demandes dont vous avez laissé la story de côté ».

Pendant le lot, une bande au-dessus de la liste dit « Lot RUN-<n> · rédaction en cours : 2 sur 5 » avec une fine barre de progression ; à la fin, « Lot RUN-<n> terminé · 3 rédigées · 2 sautées · 0 en échec » (états « en cours », « terminé », « en échec », « arrêté »). « Détail » ouvre le rapport et « Masquer le lot » masque la bande. Une demande sautée ne compte pas comme rédigée : le lot passe à la demande suivante du plan. Une ligne par demande montre sa position dans le plan (« n° 3 », ou « hors plan »), son titre et un badge de résultat : « Rédigée » (avec un lien vers sa story), « Sautée » ou « Échec » (avec le détail technique).

Une demande est sautée pour une seule raison, affichée sur sa ligne :

| Raison affichée | Sens |
|---|---|
| « bug : triage par gravité » | Un bug n'a pas de story. |
| « déjà une story » | La demande a déjà une story. |
| « déjà dans le backlog : CAD-<n> » | La demande est déjà un élément de travail dans Plane. |
| « story laissée de côté » | La PO a laissé sa story de côté, et la case est décochée. |
| « rédaction déjà en cours » | Une autre rédaction de cette demande est en cours. |

Quand aucune demande n'est encore traitée, le rapport dit « Aucune demande traitée pour l'instant. » Un seul lot, une seule priorisation ou une seule analyse tourne à la fois : en lancer un pendant qu'un autre tourne affiche « Un lot, une priorisation ou une analyse est déjà en cours : attendez qu'il se termine. » Le rapport est suivi en direct et survit à un rechargement de la page ; si le suivi est perdu, il dit « Le suivi de ce lot ne répond plus : rechargez la page dans un moment. » Quand le lot se termine, ses stories attendent dans « Pour vous ».

## Lire un brouillon

Une story s'ouvre dans le volet de lecture, dans le panneau latéral quand on l'ouvre depuis un autre écran ([Le panneau latéral](/fr/app/side-panel/)) et sur sa propre page. Le contenu est le même dans les trois. Dans l'ordre de lecture :

1. **L'en-tête et la ligne de René.** Le titre et une ligne de repères : l'état, la demande (elle s'ouvre dans le panneau latéral), la place dans le plan (« n° 3 du plan ») et, une fois envoyée, la clé de Plane. Dessous, la ligne de René (« Rédigée par René », avec sa puce), la persona et le module. Dans le volet, l'en-tête porte aussi « Revoir avec René » (il ouvre la conversation sur cette story), la page, une copie de la clé (« Copier … ») et « Plus d'actions ». L'état s'affiche en badge, avec un lien vers la demande. Une story rédigée comme sous-élément d'un élément de travail existant renvoie aussi à sa story parente (« Story parente »).
2. **« Pourquoi »**, qui dit pourquoi la story existe :
   - « Problème traité » : le problème du thème que la story résout, en violet, avec « problème 1 sur 3 du thème ».
   - « Les besoins derrière la story » : l'énoncé de René pour chaque besoin, puis les mots du client (« Le client ») cités dessous, chacun avec l'id du retour qui ouvre le message. Des comptes accompagnent le titre (retours et comptes, puis les segments). Quand des retours sont arrivés après la rédaction, une ligne dit « 2 nouveaux retours depuis la rédaction ». Une story rédigée avant que ses besoins soient cités dit « Story rédigée avant que les besoins soient cités : ses preuves sont dans les contrôles. »
   - La place de la demande dans le plan au moment de la rédaction (« n° 3 du plan (RUN-<n>) quand elle a été rédigée »), puis « Dans le plan aujourd'hui » avec la position actuelle, la catégorie MoSCoW et les mêmes puces de facteurs que dans [Priorisation](/fr/app/prioritization/).
3. **Les mots** : la story en phrases, les critères numérotés et les listes courtes.
4. **Les contrôles** (« Contrôles »).
5. **L'aperçu Plane** (« Aperçu Plane »), replié, et « Détails » avec l'historique.
6. **La barre de décision** au pied tant que la story attend la PO ([La décision](#la-décision)).

**Modifier les mots.** Chaque partie de la story porte un crayon, visible au survol et au focus, comme le « Reformuler » d'un besoin. La PO le clique et le champ prend la place du texte, avec la modification marquée (les mots de la PO sur la couleur de la PO à l'intérieur du texte de René, [Vos modifications et celles de René](/fr/app/your-edits/)). <kbd>Entrée</kbd> enregistre cette partie, <kbd>Échap</kbd> l'annule ; l'aide sous le champ dit « Entrée enregistre · Échap annule ». Il n'y a ni mode édition à part ni bouton « Enregistrer » : chaque partie est enregistrée dès qu'elle est confirmée, et la story reste où elle est, en attente. Les parties qui ont un crayon :

- « Titre ».
- La phrase « En tant que » … « je veux » … « afin que » … : chacune de ses trois parties a son crayon.
- « Critères d'acceptation » : de 2 à 6 critères, numérotés et composés de « Étant donné », « quand » et « alors ». Un crayon ouvre ensemble les trois parties d'un critère (<kbd>Tab</kbd> passe de l'une à l'autre, <kbd>Entrée</kbd> dans n'importe laquelle enregistre le critère). Un « + » après le dernier critère en ajoute un (« Ajouter un critère »), et une croix ✕ (« Retirer ») en enlève un aussitôt, dans ces bornes.
- « Hors périmètre », « Dépendances », « Questions ouvertes » : des listes de 5 lignes au plus ; chaque ligne a son crayon et sa croix ✕, et un « + » ajoute une ligne.
- Les points : « Vos points pour cette story », une rangée de valeurs sur la même échelle que l'estimation de René, avec « René : 5 » à côté et « estimation à refaire ? » quand les points de la PO diffèrent des siens. Choisir une valeur l'enregistre, <kbd>Échap</kbd> annule.

Chaque partie changée par la PO est marquée « modifié ». « Persona » s'affiche sans se modifier, et les preuves non plus : la PO corrige les mots, pas les preuves. Tant qu'un champ est ouvert, la barre de décision attend et dit « Enregistrez ou annulez le champ ouvert. » : la story ne peut pas être validée avec une partie à moitié modifiée. Une story décidée (validée ou envoyée) est en lecture seule. Une story mise de côté reste modifiable. Si une modification est refusée (un champ est vide ou trop court), l'écran dit « La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court. »

« Modifier » sur la carte de René dans la conversation ouvre la story dans le panneau latéral, sur le crayon du titre ; les mots ne se modifient jamais dans la carte. L'estimation de René reste à côté des points de la PO ; ils voyagent avec la story (voir [L'aperçu Plane](#laperçu-plane)) et, une fois la story validée, ce sont ses points dans [Priorisation](/fr/app/prioritization/).

## Les contrôles

Le bloc « Contrôles » dit « Ce que l'agent a vérifié avant de vous soumettre la story. » Il a trois parties. Les règles qui les fondent sont sur [Les stories : INVEST, estimation, approbation](/fr/method/stories/).

**« INVEST ».** René critique la story selon six critères, affichés sous les lettres I N V E S T : « Indépendante », « Négociable », « Porteuse de valeur », « Estimable », « Assez petite », « Testable ». Chaque critère est « OK », « Fragile » ou « KO », avec la raison de René et, au besoin, une « Piste : » (une correction à essayer). Une story qui a un critère KO est révisée, 2 fois au plus, puis passe à la suite. Le verdict est celui du code : « Validée = aucun critère KO. Un critère fragile vous est signalé avec une piste, sans révision. » Le titre du bloc dit « Validée sans révision », « Validée après 1 révision » (ou 2), ou « Pas validée : au moins un critère reste KO. » / « Pas validée après 2 révisions : au moins un critère reste KO. »

**« Estimation ».** Des points sur l'échelle de Fibonacci (1, 2, 3, 5, 8, 13, 21), « relative aux stories de référence ». Un tableau « Comparée aux stories de référence » a trois colonnes, « Cette story est… », « Story de référence » et « Points » : pour chaque story de référence, il dit si celle-ci est « plus petite que », « comparable à » ou « plus grosse que » elle. Puis « Ce qui fait le coût » nomme les zones qui pèsent : « Interface », « Serveur », « Données », « Intégration », « Inconnues ». Au-delà de 13 points, le bloc dit « Plus de 13 points : découpage suggéré » et liste les morceaux proposés, ou « Aucun découpage proposé. » Le code vérifie que les comparaisons sont cohérentes avec les points avant d'accepter l'estimation.

**« Preuves ».** Les retours clients qui appuient la story, « N retours clients à l'appui. Cliquez pour lire. », chaque id ouvrant le message dans le panneau latéral ; « Aucune preuve. » quand il n'y en a pas.

Quand la PO a modifié les mots, les contrôles disent qu'ils décrivent le texte de René : « Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent. » et « Estimée avant vos modifications. » Les points restent. Un contrôle qui échoue ne bloque jamais la story : elle arrive sans cette aide et le dit : « La critique INVEST a échoué : la story vous arrive sans verdict. » ou « L'estimation a échoué : la story vous arrive sans points. » Si la dernière révision a échoué : « La dernière révision de l'agent a échoué : le verdict porte sur le texte affiché. » Une story rédigée avant ces contrôles dit « Pas de critique INVEST pour cette story (rédigée avant ce contrôle). » ou « Pas d'estimation pour cette story (rédigée avant ce contrôle). »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Une story, du brouillon à Plane
  accDescr: René rédige une story à partir d'une demande, la critique selon les six critères INVEST, la révise 2 fois au plus tant qu'un critère est KO, puis l'estime. La story attend la PO. La PO modifie les mots et enregistre, ce qui ramène la story à la relecture ; elle valide, et seulement alors un élément de travail est créé dans Plane ; elle régénère, ce qui relance la rédaction ; ou elle la laisse de côté et la reprend plus tard. Une suppression peut être annulée.
  request[Demande]
  draft[Rédiger la story]
  critique[Critiquer avec INVEST]
  revise[Réviser<br/>2 fois au plus]
  estimate[Estimer en points]
  review[La PO relit]
  edit[La PO modifie les mots]
  aside[Laissée de côté]
  plane[Élément de travail dans Plane]
  request --> draft --> critique
  critique -- un critère KO --> revise --> critique
  critique -- validée ou révisions épuisées --> estimate --> review
  review -- valide --> plane
  review -- régénère --> draft
  review -- modifie --> edit -- enregistre --> review
  review -- laisse de côté --> aside -- reprend --> review
  class request src
  class draft,critique,revise,estimate step
  class review,edit,aside po
  class plane ext
```

<figcaption>René rédige, contrôle et estime ; la PO modifie, laisse de côté ou valide, et seule la validation écrit dans Plane.</figcaption>
</figure>

## La décision

Tant qu'une story attend, la barre de décision se tient au pied du volet de lecture, avec la note « Rien ne part sans votre validation. » Une story se valide une seule fois, et la validation est la seule porte vers Plane : aucun autre écran et aucun outil de l'assistant ne crée d'élément de travail.

| Contrôle | Ce qui se passe |
|---|---|
| « Valider et envoyer dans Plane » ; « Envoi dans Plane… » pendant l'envoi | La story, avec les corrections et les points de la PO, devient un élément de travail dans Plane. Le volet affiche alors « Envoyée dans Plane : CAD-<n> » avec « Ouvrir dans Plane » et « Copie exportée : » suivi de la clé de la copie Markdown gardée en stockage. Si Plane ne répond pas quand le volet est lu, il dit « Plane ne répond pas : la référence et le lien s'afficheront à son retour. La story est bien envoyée. » |
| « Autres choix » | Ouvre « Régénérer », « Laisser de côté » et « Supprimer », chacun avec son texte d'aide. |
| « Régénérer » ; « Nouvelle rédaction… » | « René la rédige à nouveau à partir des mêmes retours ; rien ne part d'ici là. » Le nouveau brouillon passe les mêmes contrôles et attend à son tour. |
| « Laisser de côté » | « Elle reste dans Stories, « De côté » : reprenez-la quand vous voulez. » La story est gardée, modifiable, et rien ne part dans Plane. |
| « Reprendre » ; « Reprise… » | Sur une story laissée de côté : elle revient dans « À valider ». |
| « Supprimer » ; « Suppression… » | Supprime la story : « La story REQ-<n> est supprimée. » avec « Annuler » pour la ramener (aide : « Annulable depuis le fil ou Stories. »). Une story validée ou envoyée n'est jamais supprimée : « Une story validée ou envoyée dans Plane ne se supprime pas. » Si la demande de la story a été supprimée entre-temps, elle ne peut pas revenir : « La story ne peut pas revenir : sa demande a été supprimée entre-temps. » |

Une demande peut porter plusieurs stories : une story laissée de côté ou supprimée ne clôt donc pas sa demande, et la PO peut en demander une autre à René. Dans un lot, la case « Reprendre aussi les demandes dont vous avez laissé la story de côté » décide si ces demandes sont rédigées à nouveau (raison de saut « story laissée de côté »).

Une seconde décision, depuis un autre onglet ou depuis la discussion, est refusée : « Cette story n'attend plus cette décision : elle a déjà été validée, laissée de côté ou envoyée. » Une story introuvable dit « Aucune story avec ce numéro. »

L'élément de travail porte l'id de la story comme identifiant externe : un envoi qui tourne deux fois retrouve l'élément déjà créé au lieu d'en créer un second. Une fois la story validée, ses points (l'estimation de René, ou les points propres de la PO quand elle en a fixé) sont l'Effort de sa demande dans [Priorisation](/fr/app/prioritization/). René peut aussi proposer ces actions sur une story dans la conversation, sous forme de cartes que la PO accepte ([Les propositions](/fr/assistant/proposals/)) ; les fiches de bug utilisent la même barre de décision ([Bugs et fiches de bug](/fr/app/bugs/)).

## L'aperçu Plane

Avant de valider, la carte « Aperçu Plane » montre exactement ce que Plane recevra : « Exactement ce que Plane recevra à la validation. Aucune citation client n'y part. »

| Champ | Contenu |
|---|---|
| « Titre » | Le titre de la story. |
| « Étiquettes » | L'étiquette `rené` et le module de la story. |
| « Priorité » | Déduite de la catégorie MoSCoW de la demande : « Urgente », « Haute », « Moyenne », « Basse » ou « Aucune ». |
| « Parent » | L'élément de travail parent quand la story est un sous-élément d'un élément déjà au backlog : « Rédigée comme sous-élément de CAD-<n>, déjà au backlog. » |
| « Identifiant externe » | L'identifiant propre de la story, qui évite les doublons. |
| « Description » | La story, ses critères, le hors périmètre, les dépendances et les questions ouvertes, les points de la PO quand ils diffèrent de l'estimation de René (« Points : 8, choisis par la PO. »), la ligne d'estimation, et une section « Pourquoi » : le problème, les besoins dans les mots de René et les ids des retours, chacun renvoyant à René. Jamais une citation client. |

## Quand l'envoi échoue

Quand la validation réussit mais que Plane ne répond pas, la story passe dans « À renvoyer » avec l'état « Validée, envoi à reprendre ». La page de la story affiche un avertissement, « Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double : réessayez quand Plane répond. », le détail technique de l'erreur et le bouton « Réessayer l'envoi » (« Envoi… » pendant l'envoi). Une reprise sur une story déjà envoyée, ou non validée, est refusée : « Cet envoi ne peut pas être repris : la story a déjà été envoyée, ou n'est pas validée. » Comme l'identifiant externe est celui de la story, une reprise ne crée jamais de doublon.

## Les statuts

Une story est dans l'un de ces états, affichés sur sa ligne et dans son en-tête :

| Badge | Sens |
|---|---|
| « René rédige… » | René la rédige maintenant. |
| « À valider » | Un brouillon en pause à la relecture : il attend la PO. (Dans l'en-tête de la story : « Brouillon : attend votre décision ».) |
| « Validée, envoi à reprendre » | Validée, mais l'envoi dans Plane a échoué. |
| « Validée, envoi en cours » | Validée ; l'envoi est en cours. |
| « Envoyée » (« Envoyée dans Plane ») | Envoyée : un élément de travail existe dans Plane. |
| « De côté » | Laissée de côté : gardée dans « De côté », modifiable, avec « Reprendre » pour la ramener. |
| « Supprimée » | Supprimée : elle quitte toutes les listes et « Annuler » la ramène un moment. |

Dans les données de démonstration, la story « Implémenter l'authentification unique via SAML » est envoyée avec 8 points, et plusieurs brouillons attendent avec un verdict INVEST « validée ».

## À lire aussi

- [Les stories : INVEST, estimation, approbation](/fr/method/stories/) : les contrôles, la boucle de révision et la règle d'approbation en détail.
- [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/) : demander une story à René depuis la fenêtre de discussion.
- [Priorisation](/fr/app/prioritization/) : comment les points d'une story alimentent l'Effort d'une demande.
- [Demandes](/fr/app/requests/) : les demandes dont on rédige une story.
- [Le graphe des stories](/fr/core/stories/) : comment la rédaction et l'envoi sont construits.
