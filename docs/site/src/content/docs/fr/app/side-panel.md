---
title: "Le panneau latéral"
description: "Comment le panneau latéral s'ouvre sur un retour, un thème, une demande, une story ou une liste de preuves, et ce que chacun montre : la lecture de René besoin par besoin, les modifications de la PO, l'historique et l'annulation."
sidebar:
  order: 30
---

Le panneau latéral est le panneau unique qui ouvre chaque objet de la chaîne de René (un retour, un thème, une demande, une story, les preuves d'une demande) au bord droit de la page, pour qu'une liste n'éloigne jamais la PO. Cette page explique comment l'ouvrir, ce que chaque objet y montre, comment revenir en arrière, où la PO y modifie les choses, et où se trouvent l'historique des modifications et l'annulation. Elle s'adresse à la PO. Un **retour** est un message d'un client (e-mail, ticket Intake, commentaire Plane ou message in-app) ; un **besoin** est une chose qu'un retour demande, lue par René ; une **demande** est une fonctionnalité ou un bug que un ou plusieurs besoins réclament ; un **thème** est un groupe de demandes voisines ; une **story** est une user story rédigée à partir d'une demande. [La méthode de René](/fr/method/understanding-feedback/) définit la chaîne.

<img src="/screens/fr/light/side-panel.png" alt="Le panneau latéral ouvert sur un retour : son message complet, la lecture de René et où il a mené." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/side-panel.png" alt="Le panneau latéral ouvert sur un retour : son message complet, la lecture de René et où il a mené." class="light:sl-hidden" loading="lazy" />

## Ouvrir le panneau latéral

Cliquez sur l'id d'un retour, ou sur une ligne, un titre ou une pastille qui nomme un retour, un thème, une demande ou une story, sur n'importe quel écran. Le panneau glisse depuis la droite. La page reste utilisable à côté, et la fenêtre de discussion de René ne le recouvre jamais. Ce que le panneau montre (un retour, un thème, une demande ou une story) est aussi ce que René entend par « celle-ci » dans la conversation : demander « explique ce rang » quand une demande est ouverte n'exige aucune clé.

**L'en-tête**, de gauche à droite :

- un bouton ← « Revenir à … » quand le panneau est arrivé là depuis un autre objet ;
- le titre de l'objet, avec la marque de René quand René l'a écrit, ou la marque de la PO et la pastille « Vous » quand c'est la PO ([Vos modifications et celles de René](/fr/app/your-edits/)) ; sur une demande ou un thème, un crayon « Renommer » apparaît à côté au survol ou au focus, et le titre devient un champ (<kbd>Entrée</kbd> enregistre, <kbd>Échap</kbd> annule) ;
- le nom et la clé de l'objet, par exemple « Retour FB-&lt;n&gt; », « Thème TH-&lt;n&gt; », « Demande REQ-&lt;n&gt; » ou « Story US-&lt;n&gt; », avec un bouton pour copier la référence (son infobulle dit « Copier la référence », puis « Référence copiée ») ;
- pour un thème, une demande ou une story, une flèche ↗ « Ouvrir la page dans un nouvel onglet ». Un retour n'a pas de page : le panneau est sa vue entière ;
- les deux boutons d'un retour : la marque de lecture (« Marquer comme non lu », ou « Marquer comme lu » une fois non lu : ouvrir un retour ici le marque comme lu) et « Plus d'actions » : « Analyser » (ou « Réanalyser » quand René l'a déjà lu), « Ouvrir dans l'outil d'origine » quand le lien existe, et « Sortir de l'analyse… » ou, pour un retour déjà sorti, « Remettre dans l'analyse… » ;
- le menu « ⋯ » d'une demande : « Fusionner avec… », « Déplacer vers… », « Pas une demande » et « Voir dans Priorisation » ;
- le menu « ⋯ » d'un thème : « Fusionner avec un autre thème… » et « Supprimer le thème… » ;
- le bouton ✕ « Fermer le panneau ».

Sous l'en-tête, pendant que René travaille sur l'objet, une bande dit ce qu'il fait (« travaille sur ce retour », « travaille sur cette demande », « travaille sur ce thème » ou « travaille sur cette story »), puis « a fini » ou « n'a pas pu finir » avec la raison. [René au travail](/fr/app/rene-at-work/) liste ce que les écrans montrent pendant un traitement. Quand la PO vient de faire une modification ici, une ligne « C'est fait : … » avec un bouton « Annuler » se place au-dessus du contenu ; [Vos modifications et celles de René](/fr/app/your-edits/) la décrit.

- **Fermer.** Le panneau ne se ferme que sur une décision de la PO : un clic en dehors de lui, son bouton ✕ ou <kbd>Échap</kbd>. Le focus revient alors à ce qui a ouvert le panneau. Un clic dans la fenêtre de discussion de René, sur une ligne ou un id qui ouvre un autre objet, sur un lien, ou dans un menu ou une boîte de dialogue ouverts depuis le panneau ne le ferme jamais ; une ligne ou un id fait passer le panneau au nouvel objet. <kbd>Échap</kbd> dans un champ en cours de modification quitte le champ et laisse le panneau ouvert.
- **Se déplacer dedans.** Un lien à l'intérieur du panneau (le thème d'une demande, la demande d'un thème, un id) remplace son contenu. Le bouton ← « Revenir à … » fait un pas en arrière, et le fil sous l'en-tête, « Votre chemin dans le panneau », montre les étapes parcourues ; un clic sur une étape précédente y revient aussitôt.
- **Clavier.** <kbd>Tab</kbd> et <kbd>Maj</kbd> <kbd>Tab</kbd> bouclent à l'intérieur du panneau.
- **Un lien partageable.** L'objet ouvert figure dans l'adresse de la page, sous la forme `?feedback=`, `?theme=`, `?request=`, `?story=` ou, pour les preuves d'une demande, `?evidence=`, suivi du numéro de l'objet. Un rechargement, ou un lien envoyé à un collègue, rouvre la même vue. Les boutons précédent et suivant du navigateur font les mêmes pas que le bouton ←.

Dans « Stories », une story ou une fiche de bug ne s'ouvre pas dans le panneau : sa ligne l'ouvre dans le volet de lecture de l'écran (voir [Stories](/fr/app/stories/)).

## Retour

Le panneau d'un retour se lit de haut en bas ainsi.

1. **Une ligne de contexte** : le canal (« E-mail », « Ticket Intake », « Commentaire Plane », « In-app »), la date à la minute, et le compte avec son segment (une entreprise, jamais une personne). Un expéditeur sans compte client connu dit « Expéditeur sans compte client identifié : ce retour ne compte dans aucun Reach. » Un message écrit par l'équipe Cadenza pour le compte d'un client est marqué comme relayé : « Écrit par l'équipe Cadenza pour le compte du client : un retour relayé. »
2. **Un encart quand le message est signalé.** Un retour dont les mots sont adressés à une IA (une tentative de donner des ordres à René) porte « Retour signalé » et la phrase « Ce message contient des instructions adressées à l'IA. René l'a lu comme une donnée, sans les suivre. » « Pourquoi ? » donne la raison complète : « Contient des instructions adressées à l'IA. Lu une fois comme donnée à l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté dans le volume du thème. » La PO peut toujours lire le message en entier ; René n'en tire aucune citation (« Pas de citation : ce retour est signalé, son message complet est plus haut. »).
3. **Le message du client**, le cœur du panneau : les mots du client, en texte simple et jamais en violet, sans cadre. Un message de plus de 9 lignes se replie, avec « Lire tout » et le nombre de lignes cachées (« 12 lignes de plus »), puis « Réduire ». Un message de plus de 4 000 caractères est coupé : « Message coupé à 4 000 caractères. » Les mots que René a cités dans sa lecture sont surlignés dans le message ; survoler ou mettre au focus la carte d'un besoin renforce le surlignage de ses mots, et un clic sur la citation d'un besoin amène ces mots à l'écran.
4. **La lecture de René.** D'abord une ligne d'état avec sa marque, puis les faits, puis une carte par besoin.
   - La **ligne d'état** dit où en est le retour : « Pas encore lu par René », « Besoin à décider » (un besoin attend une décision), « n besoins à traiter » (les besoins mis « Plus tard » attendent), « Lecture de René » (lu et réglé), « Hors analyse », « En cours d'analyse par … » (une autre personne l'analyse), « René lit ce retour… » (lecture en cours) ou « René n'a pas pu lire ce retour » (échec ; « Rien n'a changé : réessayez dans un instant. »). À côté, l'unique action que cet état offre : « Analyser » (non lu), « Décider avec René » (un besoin à décider), « Traiter avec René » (des besoins à régler), « Réessayer » (échec). Quand René a lu et que tout est réglé, une pastille violette nomme le modèle et l'exécution qui ont écrit la lecture.
   - Les **faits** sont des étiquettes comptées par le code : le type (« Bug », « Demande de fonctionnalité », « Ergonomie », « Question », « Compliment », « Risque de départ »), l'urgence (« urgence 2/3 ») et le ton, puis les thèmes que le retour a rejoints, chacun s'ouvrant dans le panneau.
   - **Une carte par besoin**, numérotée dans l'ordre de lecture. Une carte porte la formulation du besoin par René (violet), les mots du client sur lesquels il repose (« … », neutres, avec « +n citations » quand il y en a plusieurs), une étiquette pour ce que René a trouvé dans la documentation (« Déjà possible », « Limite connue », « Déjà livré », « Défaut » ou « Nouveau » ; voir [Vérification dans la documentation](#vérification-dans-la-documentation)) et la demande que le besoin appuie, en pastille. Dessous, deux lignes discrètes écrites par le code donnent la route : le rang de la demande et son score RICE (n° 2 · RICE 41,3, avec la marque « calculé »), ou, pour un bug, sa gravité et sa place dans la voie « Bugs » (« n° 3 de la voie « Bugs », par gravité »), ou pourquoi elle n'est pas classée ; puis où elle en est dans le backlog (un élément rapproché de la demande, une story poussée par René, ou « Pas encore dans le backlog »). Un besoin sans demande dit pourquoi : « Déjà couvert par la documentation » (avec la raison de René) quand la documentation y répond déjà, ou « Pas encore rattaché à une demande : René le propose quand vous décidez. » Pour un bug dont la fiche est partie, la carte le montre. Dans Flux, les éléments du backlog renvoient à la colonne du backlog, et « Aussi dans le backlog » liste les commentaires et les tickets Intake de ce retour.
   - Les **modifications de la PO sur un besoin**, au survol ou au focus : un crayon « Reformuler » transforme la phrase en champ (<kbd>Entrée</kbd> enregistre, <kbd>Échap</kbd> annule), et « ⋯ » propose « Scinder en deux… », « Fusionner avec un autre besoin… » (du même retour), « Sortir de REQ-&lt;n&gt;… » (sortir le besoin de sa demande : « Plus tard » ou « Sans suite ») et « Supprimer le besoin… ». « Ajouter un besoin », au pied, en ajoute un que René n'a pas lu, à partir des mots du client. Un besoin que la PO a reformulé prend la couleur et la marque de la PO. [Corriger l'analyse](/fr/app/changing-the-analysis/) décrit chaque opération et ses refus.
   - Quand l'[analyse guidée](/fr/app/guided-analysis/) de René attend sur ce retour dans la conversation, l'en-tête du panneau dit « Analyse avec René · étape 1 sur 2 » ou « … étape 2 sur 2 », et les cartes offrent les mêmes choix que la carte de la conversation : le panneau et la conversation sont deux vues de la même étape. À l'étape 1, chaque besoin a aussi « Juger autrement » et « Retirer ce besoin » ; à l'étape 2, la route de chaque besoin se montre et se choisit sous sa carte. En dehors d'une session, chaque besoin, rangé ou non, a un « Ranger » discret qui ouvre [la carte des routes](#la-carte-des-routes) ; un besoin gardé pour plus tard affiche « Gardé pour plus tard … » avec la carte ouverte et « Traiter avec René ».
5. **« Détails »**, replié : le compte (nom, clé, « Offre », « ARR », « Segment »), la langue dans laquelle René a lu le message, et la source (« Ouvrir dans l'outil d'origine », ou « Lien vers l'outil d'origine pas encore disponible : voici la référence du message. » avec la référence du message). Fermé, une ligne le résume. Enfin, l'« Historique » des modifications de la PO sur le retour et ses besoins, avec « Annuler » ([Historique des modifications](#historique-des-modifications)).

Pendant que René lit un retour en direct, la lecture apparaît besoin par besoin à mesure qu'elle s'écrit, et une lecture échouée laisse une lecture antérieure sous l'avis.

Le panneau reste en phase avec tout le reste. La ligne d'état, les besoins, les routes et l'historique sont relus à chaque changement, fait depuis une page, depuis ce panneau, depuis la discussion ou par René, par un traitement ou par une autre personne, sans rechargement. La ligne d'état est vivante : elle suit la ligne du retour dans Flux (un traitement qui démarre ou se termine, un besoin réglé), et les mots d'un besoin que la PO vient de reformuler apparaissent aussitôt.

### La carte des routes

Sous chaque besoin, « Ranger » ouvre la **carte des routes** : où va ce besoin, à tout moment, que l'analyse guidée de René soit en cours ou non. La carte s'ouvre sur la route du code, sans appel au modèle :

- pour un besoin déjà dans une demande, « reste dans » cette demande, avec la demande voisine la plus proche à côté ;
- pour un besoin libre, la demande à laquelle l'analyse automatique le rattacherait (« peut rejoindre »), ou une nouvelle demande de son type, avec les mots du besoin, que la PO modifie ;
- pour un besoin auquel la documentation répond, « Déjà possible » ou « Déjà livré » (« Sans demande : la documentation y répond déjà. Rien n'est écrit. »).

La PO garde cette route ou en choisit une autre, comme à l'étape 2 de l'[analyse guidée](/fr/app/guided-analysis/#étape-2--où-ils-vont) : « Une autre demande… » (recherche par clé ou par mots, « @clé ou mots »), « Une nouvelle demande » (un type, un thème facultatif, un titre) ou « Nulle part pour l'instant » (« Plus tard » ou « Sans suite »). Une route changée par la PO porte « votre choix », et « Reprendre la proposition de René » n'est pas proposé : la route par défaut est ici celle du code. La ligne sous le choix prévisualise ce que « Ranger » va changer ; « Ranger » l'applique comme une seule modification de l'historique de la PO, donc « C'est fait : … » et « Annuler » suivent ([Vos modifications et celles de René](/fr/app/your-edits/)). « Fermer » referme la carte sans rien changer.

Le dernier besoin d'une demande ne peut pas en sortir. Quand le besoin est le seul de sa demande, la carte le dit et ne propose aucune route : « C'est le seul besoin de REQ-<n> : il ne peut pas en sortir sans la vider. Fusionnez plutôt les demandes. » La modification est refusée, jamais appliquée.

Quand un retour n'existe plus, le panneau dit « Ce retour est introuvable : il a peut-être été supprimé lors d'une réinitialisation. »

## Thème

Le panneau d'un thème montre, dans l'ordre :

- **une ligne de chiffres**, tous comptés par le code : une courbe de huit semaines, « n retours de m comptes », les canaux, et le ton des retours (négatif, neutre, positif : René lit le ton de chaque retour de -1 à +1 ; le code les classe autour d'une bande neutre fixe et les compte). Un thème en hausse porte « En hausse » et s'explique : « 34 retours ces 14 derniers jours, contre 18 les 14 jours d'avant » ;
- un encart « Retour signalé » ou « Retours signalés » quand des retours du thème sont adressés à une IA, avec leurs clés, chacune ouvrant le message comme une donnée ;
- « Synthèse de René », en violet, avec une pastille de provenance qui nomme l'exécution, et dessous « Problème utilisateur » / « Problèmes utilisateur » : ce dont les clients souffrent, dans les mots du modèle ;
- « Sa demande » / « Ses demandes » : une ligne par demande à laquelle le thème a mené, avec son type (un bug par sa gravité), et dessous les mêmes lignes de route que celles d'un besoin (rang et RICE, ou voie des bugs ; backlog) ; chacune s'ouvre dans le panneau. Un thème sans demande dit « Aucune demande liée pour l'instant. » ;
- « Les plus représentatifs » : les retours les plus proches du centre du thème, signalés exclus, chacun avec sa phrase clé ;
- « Tous les retours (n), du plus récent au plus ancien » ;
- « Détails », replié : « aucune modification » ou « n modifications », et l'[historique des modifications](#historique-des-modifications) du thème.

Côté PO, le crayon renomme le thème, et « ⋯ » le fusionne avec un autre thème (ses demandes rejoignent celui que la PO garde) ou le supprime (seul un thème vide se supprime). Une nouvelle analyse garde ces choix.

Un thème disparu, remplacé par une nouvelle analyse, dit « Ce thème est introuvable : il a peut-être été remplacé lors d'une nouvelle analyse. »

## Demande

Le panneau d'une demande montre, dans l'ordre :

- **une ligne** : son type (une fonctionnalité, ou un bug avec son badge de gravité) avec « Changer le type » (une fonctionnalité devient un bug, ou l'inverse ; un bug devient alors classé par RICE, voir [Bugs et fiches de bug](/fr/app/bugs/)), « n retours de m comptes », et son thème en pastille ou l'étiquette « signal isolé » quand aucun thème ne la porte ;
- un encart quand des retours qui la soutiennent sont adressés à une IA ;
- « Synthèse de René » : la description de la demande, écrite par René, en violet, avec une pastille de provenance ;
- **où en est la demande** : pour une fonctionnalité classée, sa position (« n° 2 sur 55 ») et les facteurs RICE avec « Pourquoi ce rang ? » (voir [Priorisation](/fr/app/prioritization/)), qui dit la lentille sous laquelle le classement est calculé (« Classement sous la lentille « &lt;nom&gt; ». », ou « Classement par défaut : sans lentille, à la capacité du sprint. »). Une demande non classée dit pourquoi : « Pas encore dans le plan : le modèle ne l'a pas encore évaluée. », « Pas dans le plan : son évaluation a échoué au dernier passage, elle sera reprise au suivant. », « Pas classée : aucun de ses retours ne vient d'un compte client identifié, Reach ne peut rien compter. » ou « Pas classée : aucune preuve analysée ne la soutient pour l'instant. » Un bug n'entre jamais dans le classement : il est trié par gravité, et le panneau donne sa place dans la voie « Bugs » et les faits derrière sa gravité ;
- **le backlog** : « Pas encore au backlog », ou la référence Plane, avec la façon dont elle y est arrivée : « demande rapprochée de cet élément » (le contrôle du backlog l'a rapprochée d'un élément existant) ou « story poussée par René » (Plane a créé l'élément à partir d'une story après la validation de la PO) ;
- **les stories** : chaque story avec son état et son élément Plane une fois poussée, chacune s'ouvrant dans le panneau. Sans story, « Aucune story pour cette demande. » et un bouton « Rédiger la story » : il écrit `/story REQ-<n>` dans la zone de message de René et n'envoie rien, la PO l'envoie donc d'où elle est ; la rédaction ne démarre que quand la PO l'envoie. Un bug n'a pas de story : « Un bug part en triage, pas en user story. » (René peut rédiger sa fiche de bug, voir [Bugs et fiches de bug](/fr/app/bugs/)) ;
- **les preuves** : une carte par retour qui justifie la demande, du plus récent au plus ancien, dix par page, avec « Précédents » et « Suivants ». Une carte donne la clé du retour (qui l'ouvre dans le panneau), le canal, la date et le compte, puis ce que René y a lu pour cette demande (sa formulation de chaque besoin, avec « Reformuler » au survol et « Placer dans… » pour déplacer le besoin vers une autre demande) et les mots du client gardés comme citation. Un retour signalé ne montre ni sa citation ni les mots de ses besoins. « n retours à l'appui » ouvre la liste ;
- « Détails », replié : l'[historique des modifications](#historique-des-modifications) de la demande.

Le crayon à côté du titre renomme la demande, et « ⋯ » la fusionne, la déplace vers un autre thème ou la marque « Pas une demande » ; [Corriger l'analyse](/fr/app/changing-the-analysis/) les décrit.

Une demande introuvable dit « Cette demande est introuvable : elle a peut-être été remplacée lors d'une nouvelle analyse. » Une demande fusionnée ou mise de côté montre ce qu'elle est devenue au lieu d'une simple erreur, avec « Annuler » tant que la modification peut être annulée.

## Story

Une story s'ouvre dans le panneau comme son espace de travail complet, avec ses champs empilés à la largeur du panneau : la story, les contrôles, les preuves derrière elle et l'aperçu Plane. La PO y lit, modifie et décide exactement comme sur la page de la story ; chaque partie de la story a son crayon. [Stories](/fr/app/stories/) décrit les champs, les contrôles et la décision. Une fois la story poussée, sa référence Plane est un lien qui ouvre l'élément dans Plane dans un nouvel onglet.

## Preuves

Les preuves d'une demande sont la liste des retours qui la justifient, du plus récent au plus ancien. Elles s'ouvrent dans le panneau depuis n'importe quel compte de preuves (« 7 retours à l'appui », sur les demandes d'un thème et dans le panneau du brouillon d'une story), sous le titre « Preuves de REQ-&lt;n&gt; », et ont leur propre adresse, `?evidence=`. Elles s'affichent 20 lignes à la fois avec la position (« 1–20 sur 53 ») et les boutons « Précédents » et « Suivants ».

Chaque ligne contient la citation gardée quand le retour est devenu une preuve (les mots du client, en texte simple), le canal, la date, le compte (« Sans compte identifié » quand l'expéditeur n'est pas un compte connu, et « relayé par l'équipe » pour un message relayé) et la clé du retour, qui ouvre le message dans le panneau. Un retour signalé ne montre aucune citation : « Adressé à l'IA : sa citation n'est pas reprise ici. » Une liste vide dit « Aucune preuve pour cette demande. » L'aide du panneau énonce la règle : « Les retours qui justifient cette demande, du plus récent au plus ancien, avec la citation retenue pour chacun. »

## La chaîne

Chaque objet du travail de René garde les objets dont il vient. Un retour contient des besoins ; les besoins sont rangés dans une demande ; les demandes sont regroupées dans un thème ; une demande devient une story ; une story approuvée devient un élément de travail dans Plane. Un bug suit la même route jusqu'à la demande, puis part en triage et en fiche de bug au lieu d'une story.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: La chaîne du retour à Plane
  accDescr: Un retour contient des besoins, rangés dans une demande. Les demandes sont regroupées dans un thème. Une demande est rédigée en story ; une fois que la PO l'a approuvée, la story devient un élément de travail dans Plane.
  feedback[Retour]
  need[Besoin]
  request[Demande]
  theme[Thème]
  story[Story]
  approval[La PO approuve]
  plane[Élément de travail<br/>dans Plane]
  feedback --> need --> request
  request --> theme
  request --> story --> approval --> plane
  class feedback src
  class need,request,theme,story step
  class approval po
  class plane ext
```

<figcaption>Chaque flèche est un lien sur lequel cliquer : chaque objet de la chaîne s'ouvre dans le panneau latéral.</figcaption>
</figure>

Sur la page propre d'un thème, d'une demande ou d'une story, un fil de pastilles sous le titre (« Ce dont il fait partie ») nomme les parents de l'objet : une demande montre « thème › demande », une story « thème › demande › story ». Chaque étape s'ouvre dans le panneau ; l'étape courante est pleine et n'est pas un lien. Dans le panneau, le fil est au contraire le chemin parcouru, comme décrit plus haut.

## Historique des modifications

Le panneau d'un retour, d'un thème et d'une demande se termine par « Détails », qui contient l'« Historique » : chaque modification faite à la main ou acceptée dans la conversation, la plus récente d'abord, chaque ligne avec :

- son numéro (« #12 ») et l'opération : « Renommage », « Fusion », « Déplacement », « Pas une demande », « Rattachement », « Nouvelle lecture », « Priorité », « Nouvelle demande », « Besoin détaché », « Hors analyse », « Remis dans l'analyse », « Nouveau thème », « Fusion de thèmes », « Thème supprimé », « Besoin reformulé », « Besoin scindé », « Besoins fusionnés », « Besoin ajouté », « Besoin supprimé », « Besoin jugé autrement », « Statut du bug », « Gravité du bug » et « Type changé » ;
- qui et comment : « La PO », « René, accepté par la PO » ou « Une analyse », puis « à l'écran », « dans la conversation » ou « par un traitement », et la date ;
- ce qui a changé : un renommage se lit « avant → après » ; les autres opérations se lisent en une phrase.

Un bouton « Annuler » défait la modification, sans aucun appel au modèle. Une modification qui ne peut pas être annulée dit pourquoi : « ne s'annule pas », « déjà annulée », « l'objet n'existe plus », ou « modifiée depuis : annulez d'abord les plus récentes ». Une annulation est elle-même journalisée : « annule la modification #12 » sur l'annulation et « annulée (#14) » sur l'originale. Un historique vide dit « Aucune modification pour l'instant. » La PO et René utilisent les mêmes opérations, le même historique et la même annulation, et René remarque une modification de la PO dès son tour suivant.

## Vérification dans la documentation

La vérification dans la documentation est le contrôle d'un besoin par René contre la documentation de Cadenza : ce qui est demandé existe-t-il déjà, est-il livré, est-ce une limite connue, un défaut, ou est-ce nouveau ? Chaque carte de besoin porte le résultat en étiquette, « Déjà possible », « Déjà livré », « Limite connue », « Défaut » ou « Nouveau ». Seuls une limite connue, un défaut ou un besoin nouveau deviennent une demande ; un besoin que la documentation couvre déjà se lit « Déjà couvert par la documentation » avec la raison de René. La PO peut juger un besoin autrement pendant l'analyse guidée (« Juger autrement »). La vérification se voit aussi dans le plan :

- dans « Pourquoi ce rang ? », le contrôle de Confiance « Besoin confirmé par la documentation » dit si la documentation appuie le besoin ;
- dans la conversation, le filtre « verdict de la doc » permet à René de compter les besoins par résolution.

[Du retour au thème](/fr/method/understanding-feedback/) définit les cinq résolutions.

## À lire aussi

- [Vos modifications et celles de René](/fr/app/your-edits/) : la couleur de la PO, la modification marquée et l'annulation.
- [René au travail](/fr/app/rene-at-work/) : ce que les écrans montrent pendant que René travaille.
- [Corriger l'analyse](/fr/app/changing-the-analysis/) : les opérations dont ce panneau montre l'historique.
- [L'analyse guidée](/fr/app/guided-analysis/) : les deux étapes que le panneau reflète.
- [Priorisation](/fr/app/prioritization/) : « Pourquoi ce rang ? » et le plan où se trouve une demande.
- [Stories](/fr/app/stories/) : l'espace de travail de story que le panneau réutilise.
- [Bugs et fiches de bug](/fr/app/bugs/) : la gravité, le statut et la fiche d'un bug.
- [Lire un écran](/fr/app/reading-a-screen/) : les ids de preuve, les couleurs et les raccourcis clavier.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment les besoins, les demandes et les thèmes sont faits.
