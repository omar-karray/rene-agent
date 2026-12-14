---
title: "Ajuster le plan"
description: "Comment essayer une lentille, un autre horizon ou un scénario, épingler du travail au prochain sprint et corriger un effort ou une catégorie."
sidebar:
  order: 110
---

Cette page explique comment la PO essaie des choses sur le plan puis, si elle est satisfaite, les enregistre : une lentille stratégique, un autre nombre de sprints, un scénario sur quelques demandes, une épingle sur le prochain sprint, une correction de l'Impact, de l'Effort ou du plafond MoSCoW, et une explication que René écrit à la demande. Elle s'adresse à la PO et suppose le vocabulaire de [Priorisation](/fr/app/prioritization/). Tout se passe sur `/priorisation`, sauf l'épingle et les corrections, qui sont aussi accessibles depuis la page et le panneau latéral d'une demande.

Une **lentille** est une pondération stratégique. Une **épingle** est la décision de la PO de forcer une demande dans le prochain sprint ou de l'en écarter. Un **scénario** (« simulation ») est un essai : il montre où iraient les demandes et n'enregistre rien.

Le principe est le même partout : un essai ne change jamais le plan ; le code recalcule le plan à partir des entrées de l'essai, sans appel au modèle, et seule une confirmation (« Appliquer », ou le bouton de confirmation d'une épingle) écrit une modification, dans l'historique des modifications, où elle peut être annulée. Un essai peut partir de la barre d'outils du plan (une lentille, un nombre de sprints), du panneau latéral d'une demande (« Simuler »), d'une carte déposée sur une autre colonne ([Priorisation](/fr/app/prioritization/#les-cartes)) ou de la discussion avec René.

## Essayer une lentille

La barre d'outils de « Priorisation » commence par le menu « Lentille stratégique » (« Lentille » à côté). Son premier choix est « Aucune (un compte = 1) » ; les autres sont les lentilles de la stratégie de Cadenza. Dans les données de démonstration, il y en a deux : « Croissance enterprise » et « Rétention SMB ». La bulle « ? » (« Comment le plan se lit ») dit ce que fait le choix : sans lentille, « Aucune : chaque compte qui exprime le besoin compte pour 1 dans Reach. » Avec une lentille, « Pondère Reach par segment de client. Impact, Confiance et Effort ne bougent pas. »

Quand une lentille est choisie, la même bulle ajoute une section titrée « Ce que change la lentille « Rétention SMB » ». Elle dit : « Une lentille ne change qu'une chose : dans Reach, chaque compte qui exprime le besoin compte pour le poids de son segment. Impact, Confidence et Effort ne bougent pas : une demande monte ou descend seulement par les comptes qui la portent. » Sous « Poids dans Reach » elle liste le poids de chaque segment (« TPE / PME », « ETI », « Grand compte »), par exemple « × 1,5 », « × 1 » et « × 0,8 » ; sous « Objectifs servis » elle liste l'objectif et les résultats clés que la lentille sert. Un lien ouvre la page des lentilles dans le wiki Cadenza (« Les lentilles dans le wiki Cadenza »). Quand les lentilles ne peuvent pas être chargées, l'écran dit « Les lentilles ne sont pas disponibles pour l'instant. »

La lentille est une façon de lire le plan : le tableau, les cartes et le panneau d'explication la suivent (« pondéré par la lentille »), et le plan se recalcule aussitôt. Elle n'est pas enregistrée : rouvrir la page repart sans lentille. [Les lentilles stratégiques](/fr/method/strategy-lenses/) explique chaque lentille et comment elle réordonne le plan.

## Essayer un autre nombre de sprints

Le menu « Horizon » de la barre d'outils fixe le nombre de sprints que le plan couvre. Son premier choix est l'horizon configuré, écrit comme « 3 sprints (réglage) » ; les autres vont de 1 sprint à 12 sprints. Dans la bulle « ? », la ligne de l'horizon dit ce qu'il signifie : « Combien de sprints le plan couvre : 3 sprints de 40 points, 120 en tout. Ce qui n'y tient pas passe en « Pas cet horizon ». » et la ligne « Ligne du prochain sprint » montre les points qui tiennent dans le prochain sprint : « Ce qui tient dans un sprint en partant du haut du plan : 40 points par sprint, 20 % réservés aux bugs, il en reste 32. »

Un horizon d'essai est un scénario. L'en-tête de capacité est redessiné à partir du plan d'essai, avec la phrase « Horizon d'essai : … » aux couleurs de la simulation et un contour en pointillés, et la barre du scénario dit « L'horizon d'essai ne s'enregistre pas : il se règle dans la stratégie. » Il n'y a rien à appliquer : choisir à nouveau l'horizon par défaut met fin à l'essai. L'horizon enregistré ne change que dans le fichier de stratégie.

## Et si...

Un scénario essaie des valeurs sur 10 demandes au plus à la fois et montre l'effet sur le plan. Il commence dans le panneau latéral d'une demande, dans la section « Simuler », ou par une carte déposée sur une autre colonne, et fonctionne par une barre accrochée sous l'en-tête de capacité de « Priorisation ».

**Essayer des valeurs.** Ouvrez une demande avec « Pourquoi ce rang ? » (ou son titre). Dans « Simuler » apparaissent trois champs : « Impact », « Effort (points) » et « Plafond MoSCoW ». Chacun commence à « valeur actuelle · … ». Choisissez un niveau d'Impact (« Minimal », « Faible », « Moyen », « Fort », « Massif »), saisissez un effort (un nombre de points de 0 à 100 ; <kbd>Entrée</kbd> l'essaie et <kbd>Échap</kbd> remet le champ, comme le dit l'aide : « Entrée pour essayer, Échap pour annuler. » ; une mauvaise valeur dit « Un nombre de points entre 0 et 100. »), ou choisissez un plafond (« Must », « Should », « Could », « Pas cet horizon »). Son texte d'aide dit « Essayez une autre valeur : le plan montre les déplacements, sans rien enregistrer. » Quand l'essai compte déjà 10 demandes : « Au plus 10 demandes à la fois : retirez-en une pour en essayer une autre. » Hors de « Priorisation », le panneau propose un lien, « Simuler dans Priorisation », à la place des champs.

**Depuis une carte.** Déposer une carte sur une autre colonne du corps en cartes essaie le seul changement que cette colonne veut dire : l'épingle sur le prochain sprint ou son retrait, le plafond Won't (« Pas cet horizon ») ou le plafond propre à René. Le dépôt ouvre seulement ce scénario ; il n'enregistre rien ([Priorisation](/fr/app/prioritization/#les-cartes)).

**La barre.** Dès qu'une valeur diffère du plan, une barre s'ouvre sous l'en-tête de capacité, aux couleurs de la simulation, avec le bandeau « Simulation : rien n'est enregistré ». Le cadre du plan est en pointillés pendant ce temps. La barre a une ligne et une réponse :

- « Ce que vous essayez » : une puce par demande, par exemple « REQ-<n> Impact : Fort → Massif », avec une croix (« Retirer … de la simulation ») pour l'abandonner, et l'horizon d'essai s'il y en a un (« Horizon d'essai : 5 sprints »).
- Trois boutons : « Demander à René » met le scénario dans la zone de saisie de la discussion, prêt à envoyer, pour en parler ou pour que René en fasse une proposition (« Met cette simulation dans la conversation, à envoyer : pour en discuter, ou pour que René en fasse une proposition de priorités. » ; le message commence par « Je simule sur le plan (rien n'est enregistré) : … » et finit par « Qu'en penses-tu ? Si c'est une bonne idée, propose-moi ces priorités. ») ; « Abandonner » abandonne tout l'essai ; « Appliquer » l'écrit.
- Dessous, l'effet en mots, calculé par le code : par exemple « REQ-<n> passe de 7 à 1 et entre dans le prochain sprint » pour une demande qui monte et franchit la ligne. Quand rien ne bouge : « Ce changement ne déplace aucune demande. » Pendant le calcul : « Calcul des déplacements… ». Une bulle, « Détail des déplacements », liste chaque déplacement (« monte », « descend », « entre dans le plan », « sort du plan », « change de catégorie »), avec la place avant et après, la catégorie avant et après, les badges « entre dans le prochain sprint » ou « sort du prochain sprint » et la ligne elle-même : « La ligne du prochain sprint passe de 3 à 4 demandes. » (ou « reste sous … »). Si la demande finit hors du plan, la puce dit « sortirait du plan ».

Dans le tableau, une demande qui bougerait se tient à sa nouvelle place avec un repère, par exemple « irait en n° 2 » ; dans les cartes, une carte déplacée garde un aspect en pointillés et laisse un emplacement fantôme là où elle était.

**Appliquer.** « Appliquer » ouvre une petite bulle, « Appliquer 2 corrections », qui liste les corrections et demande une note facultative (« Note (facultative : pourquoi ce choix) », 500 caractères au maximum), puis « Appliquer » à nouveau (« Enregistrement… » pendant l'écriture) ou « Annuler ». Elle écrit les corrections, une par demande, dans l'historique des modifications : chacune est consignée et annulée depuis l'historique de sa demande. La barre dit ensuite « 2 corrections appliquées. » avec « Annulable dans l'historique de la demande. » et un bouton « Annuler » qui reste quelques secondes et les défait toutes (« Annulation… » pendant l'opération). Si une correction ne s'applique plus parce que le plan a changé, la barre dit « REQ-<n> : cette correction ne s'applique plus, rechargez le plan. »

**Depuis René.** Quand René simule un changement de plan dans la discussion, un bouton « Voir sur le plan » (« Ouvre cette simulation dans Priorisation : rien n'est enregistré. ») ouvre la même barre avec la ligne « Ouverte depuis la conversation avec René. » Dans la discussion, la carte « Effet sur le classement » montre les déplacements calculés par le code : « Simulation : rien n'a changé dans le classement. », « Si vous appliquez la proposition : », « Aucune demande ne change de place. », « Ligne de coupe : 3 → 4 », « hors classement » pour une demande hors du plan et « n° 4 → n° 2 » pour les places. [Les propositions : « oui » / « non »](/fr/assistant/proposals/) explique les cartes.

## Les épingles

Une épingle force une demande dans le prochain sprint ou l'en écarte. Elle n'agit que sur la ligne du prochain sprint ; le plan autour reste celui de René : le code place d'abord au-dessus de la ligne les demandes épinglées, remplit la place restante dans l'ordre du plan, et garde dessous celles qui sont écartées.

Le contrôle d'épingle, intitulé « Prochain sprint », se trouve en haut du panneau de la demande et sur sa page. Une carte déposée sur « Prochain sprint », ou retirée de cette colonne, dans le corps en cartes essaie la même épingle comme scénario. Il dit où en est la demande : « Le code place la ligne : les demandes qui tiennent dans le sprint, dans l'ordre du plan. » (aucune épingle), « Épinglée au prochain sprint : elle reste au-dessus de la ligne. » ou « Pas ce sprint : elle reste sous la ligne. » Ses boutons dépendent de l'état :

| Bouton | Effet |
|---|---|
| « Mettre dans le prochain sprint » | « Elle passe au-dessus de la ligne en premier, quelle que soit sa catégorie ; le code remplit la place qui reste. » |
| « Pas ce sprint » | « Elle reste sous la ligne ; le code remplit le sprint avec les suivantes. » |
| « Retirer l'épingle » | « Le code replace la ligne du prochain sprint sans ce choix. » |

Chaque bouton ouvre une boîte de dialogue titrée pour la demande, par exemple « Mettre … dans le prochain sprint », avec l'explication du choix, puis « Ce qui changera » : les déplacements que le code calcule, et le refus de l'historique des modifications le cas échéant. Un champ « Note (facultative : pourquoi ce choix) » est facultatif. Le bas de la boîte dit « Annulable dans l'historique de la demande. » Les boutons de confirmation sont « Épingler au prochain sprint », « Écarter de ce sprint » et « Retirer l'épingle », et « Annuler » ferme la boîte. Une demande épinglée porte une petite épingle sur sa ligne (survol : « Épinglée au prochain sprint par vous ») ; une demande écartée porte une épingle barrée (« Écartée du prochain sprint par vous »).

Une épingle n'est jamais abandonnée parce qu'elle ne tient pas. Quand les demandes épinglées totalisent davantage de points qu'un sprint, le plan les garde toutes et le dit : « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » Une demande épinglée alors que la capacité la place en « Pas cet horizon » dit « Épinglée au prochain sprint alors que la capacité la place en « Pas cet horizon ». »

## Corriger l'effort ou le MoSCoW

La PO corrige des jugements, pas des comptages : le Reach et la Confiance viennent des retours et ne se modifient pas. Trois valeurs sont à la PO, sur n'importe quelle fonctionnalité : le niveau d'**Impact**, l'**Effort** en points et le **plafond MoSCoW**. Le chemin est celui du scénario : fixer les valeurs dans « Simuler », vérifier « Ce que ça change », ajouter une note, cliquer sur « Appliquer ».

Une correction remplace le jugement de René, pas son historique. L'Impact corrigé perd son violet et prend la petite marque « PO » (« fixé par la PO »). L'étiquette de source de l'effort devient « PO » (« Valeur fixée par vous » ; « fixé par vous » dans le panneau d'explication), quelle qu'ait été la source (la taille de René ou les points de stories validées). Le plafond MoSCoW fixé par la PO n'est jamais abaissé par le plafond de signal faible, qui ne s'applique qu'à la proposition de René. Dans le panneau d'explication, « Votre correction » liste les corrections actuelles (« Impact : Massif · Effort : 5 · Plafond MoSCoW : Must ») et la note, ou dit « Aucune correction : les valeurs sont celles de René et du code. » Le bouton « Revenir aux valeurs de René » efface les corrections de la demande et garde son épingle ; il passe lui aussi par l'historique des modifications.

Une priorité fixée par la PO protège aussi la demande : tant qu'elle existe, la demande ne peut être ni fusionnée ni mise de côté, et la boîte le dit (« Vous avez fixé la priorité de cette demande : elle ne peut pas disparaître. » ; voir [Corriger l'analyse](/fr/app/changing-the-analysis/#prévisualiser-avant-dappliquer)).

## Demander une explication

René écrit à la demande l'explication d'une place, dans le panneau « Pourquoi ce rang ? ». Sans explication, la section dit « René n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres. » Le bouton « Expliquer » (survol : « René écrit l'explication de cette place (un appel au modèle). ») demande à René de l'écrire ; le bouton dit « Rédaction… » pendant qu'il travaille. Le texte apparaît en violet sous « L'explication de René », avec sa puce de provenance et les retours qu'il cite. Quand le plan a changé depuis, l'explication est marquée comme écrite pour un plan précédent, liste ce qui a changé, et le bouton devient « Expliquer à nouveau ». L'explication décrit la place ; elle ne la change jamais. Les nombres autour d'elle sont calculés par le code.

## Annuler une correction

Chaque correction et chaque épingle est une entrée de l'« Historique » de la demande, sous l'opération « Priorité », écrite par « La PO » depuis l'écran. Le bouton « Annuler » de cette entrée la défait, sans appel au modèle, tant que rien n'a touché la demande depuis ; sinon l'historique dit « modifiée depuis : annulez d'abord les plus récentes ». « Revenir aux valeurs de René » et « Retirer l'épingle » sont les autres moyens de revenir en arrière. Le détail de l'historique est dans [Corriger l'analyse](/fr/app/changing-the-analysis/#annuler).

## À lire aussi

- [Priorisation](/fr/app/prioritization/) : comment lire le plan.
- [Les lentilles stratégiques](/fr/method/strategy-lenses/) : ce que pondère chaque lentille.
- [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) : les règles avec lesquelles un essai joue.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : l'historique et l'annulation.
