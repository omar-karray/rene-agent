---
title: "Le panneau latéral"
description: "Comment le panneau latéral s'ouvre sur un retour, un thème, une demande, une story ou une liste de preuves, et ce que chacun montre."
sidebar:
  order: 30
---

Le panneau latéral est le panneau unique qui ouvre chaque objet de la chaîne de René (un retour, un thème, une demande, une story, les preuves d'une demande) au bord droit de la page, pour qu'une liste n'éloigne jamais la PO. Cette page explique comment l'ouvrir, ce que chaque objet y montre, comment revenir en arrière, et où se trouvent l'historique des modifications et l'annulation. Elle s'adresse à la PO. Un **retour** est un message d'un client (e-mail, ticket Intake, commentaire Plane ou message in-app) ; un **besoin** est une chose qu'un retour demande, lue par René ; une **demande** est une fonctionnalité ou un bug que un ou plusieurs besoins réclament ; un **thème** est un groupe de demandes voisines ; une **story** est une user story rédigée à partir d'une demande. [La méthode de René](/fr/method/understanding-feedback/) définit la chaîne.

<img src="/screens/fr/light/side-panel.png" alt="Le panneau latéral ouvert sur un retour : son message complet, la lecture de René et où il a mené." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/side-panel.png" alt="Le panneau latéral ouvert sur un retour : son message complet, la lecture de René et où il a mené." class="light:sl-hidden" loading="lazy" />

## Ouvrir le panneau latéral

Cliquez sur l'id d'un retour, ou sur une ligne, un titre ou une pastille qui nomme un retour, un thème, une demande ou une story, sur n'importe quel écran. Le panneau glisse depuis la droite. La page reste utilisable à côté, et la fenêtre de discussion de René ne le recouvre jamais.

- **Son en-tête** nomme l'objet, par exemple « Retour FB-&lt;n&gt; », « Thème TH-&lt;n&gt; », « Demande REQ-&lt;n&gt; » ou « Story US-&lt;n&gt; », avec un bouton « Copier la référence » qui copie la clé (l'infobulle dit alors « Référence copiée »). Pour un thème, une demande ou une story, une flèche ↗ « Ouvrir la page dans un nouvel onglet » ouvre la page complète de l'objet. Un retour n'a pas de page : le panneau est sa vue entière.
- **Fermer** : le bouton ✕ « Fermer le panneau », ou <kbd>Échap</kbd>. Le focus revient à ce qui a ouvert le panneau. Un clic ailleurs sur la page le ferme aussi, sauf sur une ligne, un id ou un lien qui ouvre un autre objet, qui change alors le contenu du panneau.
- **Se déplacer dedans** : un lien à l'intérieur du panneau (le thème d'une demande, la demande d'un thème, un id) remplace son contenu. Le bouton ← « Revenir à … » fait un pas en arrière, et le fil sous l'en-tête, « Votre chemin dans le panneau », montre les étapes parcourues ; un clic sur une étape antérieure y revient d'un coup.
- **Clavier** : <kbd>Tab</kbd> et <kbd>Maj</kbd> <kbd>Tab</kbd> bouclent à l'intérieur du panneau.
- **Un lien partageable** : l'objet ouvert figure dans l'adresse de la page, sous la forme `?feedback=`, `?theme=`, `?request=`, `?story=` ou, pour les preuves d'une demande, `?evidence=`, suivi du numéro de l'objet. Un rechargement, ou un lien envoyé à un collègue, rouvre la même vue. Les boutons précédent et suivant du navigateur parcourent les mêmes étapes que le bouton ←.

Dans « Stories », une story ne s'ouvre pas dans le panneau : sa ligne ouvre la page propre de la story, qui est le même espace de travail en pleine largeur.

## Retour

Le panneau d'un retour se lit de haut en bas ainsi.

1. **« Message complet »** : les mots du client, avec le canal (« E-mail », « Ticket Intake », « Commentaire Plane », « In-app ») et la date. Un message de plus de 4 000 caractères est coupé : « Message coupé à 4 000 caractères. ». Un message écrit par l'équipe Cadenza pour un client dit « Écrit par l'équipe Cadenza pour le compte du client : un retour relayé. »
2. **« Lecture de René »**, en violet avec une pastille de provenance : une ligne de synthèse (type, « urgence 2/3 », ton, ce qui est demandé), puis « Ce que c'est », « Ce qui est demandé » et « La phrase clé ». Les faits qu'elle résume sont « Reçu le », « Canal », « Type », « Urgence », « Sentiment » et « Langue ». Une note dit à quoi sert la lecture : « Sert au regroupement en thèmes et au rapprochement avec le backlog. » Les types sont « Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment » et « Risque de départ ». L'indication du bloc dit « Ce que le modèle a compris de ce retour. » Quand il n'y a rien à signaler, le bloc dit « Lu, rien de saillant relevé. », « Aucune demande précise relevée. » ou « Aucune phrase retenue. ». Un ton ou un sentiment inconnu se lit « non analysé ». Un retour pas encore lu dit « Pas encore lu par l'IA : il le sera à la prochaine analyse. »
3. **« Où il a mené »** : son « Thème », la « Demande » qu'il appuie avec sa « Place dans le plan » (« n° 2 »), son « RICE » et son « Impact », et un lien « Pourquoi ce rang ? ». Pour un bug, le panneau dit « Bug : classé à part, au triage » ou « Bug : n° 3 de la voie « Bugs », par gravité ». Sous « Dans le backlog » viennent les éléments de travail Plane que le retour atteint, chacun avec la manière : « demande rapprochée de cet élément », « story poussée par René », « commentaire sous cet élément » ou « arrivé comme ticket Intake ». Quand il ne mène nulle part : « Ne mène encore à aucun élément du backlog. »
4. **« Compte »** : l'entreprise, son « Segment » (« TPE / PME », « ETI », « Grand compte »), son « Offre » et son « ARR », jamais une personne. Un expéditeur sans compte client connu ne compte dans aucun Reach : « Expéditeur sans compte client identifié : ce retour ne compte dans aucun Reach. »
5. **« Source »** : « Ouvrir dans l'outil d'origine ». Quand le lien n'est pas disponible, le panneau dit « Lien vers l'outil d'origine pas encore disponible : voici la référence du message. » et montre la référence du message.

Un retour dont les mots sont adressés à une IA (une tentative de donner des ordres à René) est marqué « Retour signalé » avec la raison : « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. » La PO peut toujours lire le message en entier. René n'en tire aucune citation : « Pas de citation : ce retour est signalé, son message complet est plus haut. »

Quand un retour n'existe plus, le panneau dit « Ce retour est introuvable : il a peut-être été supprimé lors d'une réinitialisation. »

## Thème

Le panneau d'un thème montre, dans l'ordre :

- son **résumé**, écrit par René (violet, avec une pastille de provenance nommant l'exécution qui l'a nommé) ;
- « Problème utilisateur » / « Problèmes utilisateur » : ce dont les clients souffrent, avec les mots du modèle ;
- « En chiffres », avec une courbe de huit semaines et les badges (« En hausse », la gravité du bug quand le thème est un thème de bugs) et trois lignes de chiffres comptés par le code : « Retours » (retours et comptes), « Canaux » et « Ton des retours » (négatifs, neutres, positifs). René lit le ton de chaque retour ; le code les range autour d'une bande neutre fixe et les compte. Un thème en hausse s'explique : « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant » ;
- « Sa demande » / « Ses demandes » : une ligne par demande à laquelle le thème a mené, avec son type, sa place dans le backlog et le nombre de preuves qui la soutiennent ; chacune s'ouvre dans le panneau. Un thème sans demande dit « Aucune demande liée pour l'instant. » ;
- « Les plus représentatifs » : les retours les plus proches du centre du thème, retours signalés exclus, chacun avec sa phrase clé ;
- « Retours signalés », avec « Voir le message », quand des retours du thème sont adressés à une IA ;
- « Tous les retours (n), du plus récent au plus ancien » ;
- l'[historique des modifications](#historique-des-modifications) du thème.

Un thème disparu, remplacé par une nouvelle analyse, dit « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Demande

Dans les données de démo, la demande « Mettre en œuvre l'authentification unique via SAML » est une fonctionnalité soutenue par 7 preuves de 6 comptes, dans le thème « Authentification et gestion des accès ». Elle est au n° 2 sur 55 du plan, et a deux stories : un brouillon et une déjà poussée dans Plane. Son panneau montre, dans l'ordre :

- son **en-tête** : le type (une fonctionnalité, ou un bug avec sa gravité), l'étiquette « signal isolé » quand aucun thème ne la contient, le menu « Modifier » (renommer, fusionner, déplacer, « Pas une demande » ; voir [Corriger l'analyse](/fr/app/changing-the-analysis/)) et sa description, écrite par René, avec une pastille de provenance ;
- « Priorité » : la place (« n° 2 sur 55 ») et les facteurs RICE, avec « Pourquoi ce rang ? » (voir [Priorisation](/fr/app/prioritization/)) et « Voir dans Priorisation ». Une demande non classée dit pourquoi : « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. », « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. » ou « Pas classée : aucune preuve analysée ne la soutient pour l'instant. ». Un bug n'entre jamais dans le classement (« Un bug n'entre jamais dans le classement : il est trié par gravité. »). Le classement indique la lentille sous laquelle il est calculé (« Classement sous la lentille « &lt;nom&gt; ». », ou « Classement par défaut : sans lentille, à la capacité du sprint. » quand aucune lentille n'est choisie), et « Pourquoi ? » ouvre l'explication ;
- « Backlog » : « Pas encore au backlog », ou « Élément du backlog » avec la référence Plane. La note dit si le contrôle du backlog l'a rapprochée d'un élément existant (« Le contrôle du backlog l'a rapprochée de cet élément existant de Plane. ») ou si l'élément a été créé dans Plane à partir d'une story après la validation de la PO (« Créé dans Plane à partir de la story US-&lt;n&gt;, après votre validation. ») ;
- « Stories » : chaque story avec son statut et son élément de travail Plane une fois poussée. Sans story : « Aucune story pour cette demande. » et un bouton « Rédiger la story », qui ouvre « Stories » avec cette demande choisie ; la rédaction ne démarre que quand la PO la lance là-bas. Un bug n'a pas de story : « Un bug part en triage, pas en user story. » ;
- « Ses N besoins » / « Son besoin » : les besoins que René a lus dans les retours et rangés dans cette demande, chacun avec sa pastille de retour et un bouton « Placer dans… » pour le déplacer vers une autre demande. Un besoin d'un retour signalé dit « retour signalé : ses mots ne sont pas montrés » ;
- « Preuves », dix par dix, sur place ;
- l'[historique des modifications](#historique-des-modifications) de la demande.

Une demande introuvable dit « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. » Une demande fusionnée ou mise de côté montre ce qu'elle est devenue au lieu d'une simple erreur, avec « Annuler » tant que la modification peut être annulée.

## Story

Une story s'ouvre dans le panneau comme son espace de travail complet, avec ses champs empilés à la largeur du panneau : la story, les contrôles, les preuves qui la soutiennent et l'aperçu Plane. La PO lit, corrige et décide là exactement comme sur la page de la story ; [Stories](/fr/app/stories/) décrit les champs, les contrôles et la décision. Une fois la story poussée, sa référence Plane est un lien qui ouvre l'élément de travail dans Plane, dans un nouvel onglet.

## Preuves

Les preuves d'une demande sont la liste des retours qui la justifient, du plus récent au plus ancien. Elles s'ouvrent dans le panneau depuis tout compteur de preuves (« 7 retours à l'appui », sur les demandes d'un thème et dans le panneau de rédaction des stories), sous le titre « Preuves de REQ-&lt;n&gt; », et ont leur propre adresse, `?evidence=`. Elles s'affichent 20 lignes à la fois, avec la position (« 1–20 sur 53 ») et les boutons « Précédents » et « Suivants ».

Chaque ligne contient la citation gardée quand le retour est devenu une preuve (les mots du client, en texte simple), le canal, la date, le compte (« Sans compte identifié » quand l'expéditeur n'est pas un compte connu, et « relayé par l'équipe » pour un message relayé) et la clé du retour, qui ouvre le message dans le panneau. Un retour signalé n'affiche pas de citation : « Adressé à l'IA : sa citation n'est pas reprise ici. » Une liste vide dit « Aucune preuve pour cette demande. » L'indication du panneau énonce la règle : « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. »

## La chaîne

Chaque objet du travail de René garde les objets dont il vient. Un retour contient des besoins ; les besoins sont rangés dans une demande ; les demandes sont regroupées en thème ; une demande devient une story ; une story approuvée devient un élément de travail dans Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: La chaîne du retour à Plane
  accDescr: Un retour contient des besoins, rangés dans une demande. Les demandes sont regroupées en thème. Une demande est rédigée en story ; quand la PO l'approuve, la story devient un élément de travail dans Plane.
  feedback[Retour]
  need[Besoin]
  request[Demande]
  theme[Thème]
  story[Story]
  approval[La PO approuve]
  plane[Élément de travail dans Plane]
  feedback --> need --> request
  request --> theme
  request --> story --> approval --> plane
  class feedback src
  class need,request,theme,story step
  class approval po
  class plane ext
```

<figcaption>Chaque flèche est un lien sur lequel on peut cliquer : tout objet de la chaîne s'ouvre dans le panneau latéral.</figcaption>
</figure>

Sur la page propre d'un thème, d'une demande ou d'une story, un fil de pastilles sous le titre (« Ce dont il fait partie ») nomme les parents de l'objet : une demande montre « thème › demande », une story « thème › demande › story ». Chaque étape s'ouvre dans le panneau ; l'étape courante est pleine et n'est pas un lien. Dans le panneau, le fil est en revanche le chemin que vous avez suivi, comme décrit plus haut.

## Historique des modifications

Le panneau d'un thème et celui d'une demande se terminent par « Historique » : chaque modification faite à la main ou acceptée dans la conversation, la plus récente d'abord, chaque ligne avec :

- son numéro (« #12 ») et l'opération : « Renommage », « Fusion », « Déplacement », « Pas une demande », « Rattachement », « Nouvelle lecture », « Priorité » ou « Nouvelle demande » ;
- qui et comment : « La PO », « René, accepté par la PO » ou « Une analyse », puis « à l'écran », « dans la conversation » ou « par un traitement », et la date ;
- ce qui a changé : un renommage se lit « avant → après » ; les autres opérations se lisent en une phrase.

Un bouton « Annuler » défait la modification, sans appel au modèle. Une modification qui ne peut pas être annulée dit pourquoi : « ne s'annule pas », « déjà annulée », « l'objet n'existe plus » ou « modifiée depuis : annulez d'abord les plus récentes ». Une annulation est elle-même consignée : « annule la modification #12 » sur l'annulation et « annulée (#14) » sur l'original. Un historique vide dit « Aucune modification pour l'instant. » [Corriger l'analyse](/fr/app/changing-the-analysis/) décrit chaque opération.

## Vérification dans la documentation

L'ancrage est la vérification par René d'un besoin dans la documentation de Cadenza : ce qui est demandé existe-t-il déjà, est-il livré, est-ce une limite connue, un défaut, ou est-ce nouveau ? Seuls une limite connue, un défaut ou un besoin nouveau deviennent une demande. Le panneau latéral n'imprime pas le verdict de chaque besoin. Il apparaît là où il compte pour le plan :

- dans « Pourquoi ce rang ? », le contrôle de Confidence « Besoin confirmé par la documentation » dit si la documentation soutient le besoin ;
- dans la conversation, le filtre « verdict de la doc » permet à René de compter les besoins par résolution.

[Du retour au thème](/fr/method/understanding-feedback/) définit les cinq résolutions.

## À lire aussi

- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les opérations dont ce panneau montre l'historique.
- [Priorisation](/fr/app/prioritization/) : « Pourquoi ce rang ? » et le plan dans lequel une demande se place.
- [Stories](/fr/app/stories/) : l'espace de travail des stories que le panneau reprend.
- [Lire un écran](/fr/app/reading-a-screen/) : les ids de preuve, le violet et les raccourcis clavier.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment les besoins, les demandes et les thèmes se forment.
