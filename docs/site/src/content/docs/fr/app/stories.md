---
title: "Stories"
description: "Comment René rédige les user stories, comment le PO les relit, les approuve et les envoie dans Plane, et que faire quand l'envoi échoue."
sidebar:
  order: 120
---

L'écran « Stories » transforme une demande en user story que l'équipe peut construire, et c'est le seul endroit où une story est validée puis envoyée dans Plane. Cette page s'adresse à la PO : elle décrit les onglets, les deux façons de faire rédiger une story, chaque champ d'un brouillon, les contrôles que René lui applique, les trois décisions, ce que Plane reçoit et que faire quand l'envoi échoue. Son sous-titre énonce le contrat : « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots, validez : rien ne part dans Plane sans votre validation. »

Une **story** est une user story rédigée à partir d'une demande (une fonctionnalité que des clients réclament, voir [Demandes](/fr/app/requests/)) : René l'écrit, la contrôle et l'estime, puis elle attend la PO. Les mots d'un brouillon sont ceux de René, en violet avec une puce qui nomme le modèle et le run ([Lire un écran](/fr/app/reading-a-screen/)) ; les points, le verdict et les comptes sont ceux du code.

<img src="/screens/fr/light/stories.png" alt="Le brouillon d'une story : le titre, les champs En tant que / je veux / afin que, les critères d'acceptation et les contrôles INVEST." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/fr/dark/stories.png" alt="Le brouillon d'une story : le titre, les champs En tant que / je veux / afin que, les critères d'acceptation et les contrôles INVEST." class="light:sl-hidden" loading="lazy" />

## Les onglets

La liste à gauche a cinq onglets, un par question que se pose la PO. Chacun affiche le nombre de stories qu'il contient.

| Onglet | Ce qu'il contient |
|---|---|
| « À valider » | Les brouillons qui attendent la décision de la PO. Les stories rédigées ensemble par un lot sont regroupées sous « Lot RUN-<n> · 5 stories » ; celles rédigées une à une sous « Rédigées une à une ». |
| « À renvoyer » | Les stories validées par la PO dont l'envoi dans Plane a échoué. |
| « Envoyées » | Les stories validées et envoyées dans Plane. |
| « Rejetées » | Les stories que la PO a rejetées. |
| « Toutes » | Toutes les stories. |

L'écran s'ouvre sur « À valider » quand un brouillon attend, sinon sur « À renvoyer » quand un envoi est à reprendre, sinon sur « Toutes ». La liste a cinq colonnes : « Story », « Demande » (la demande, qui s'ouvre dans le panneau latéral), « Statut », « Points » et « INVEST ». La colonne INVEST affiche « validée », « à revoir » ou « — » quand il n'y a pas de verdict ; son infobulle dit « INVEST validée : aucun critère bloquant », « INVEST à revoir : au moins un critère bloquant » ou « Pas de verdict INVEST ». Un titre ouvre la story sur sa propre page (`/stories/<id>`).

Un onglet vide le dit :

| Onglet | Texte quand il est vide |
|---|---|
| « À valider » | « Aucune story n'attend votre validation. » |
| « À renvoyer » | « Aucun envoi dans Plane à reprendre. » |
| « Envoyées » | « Aucune story validée ou envoyée dans Plane pour l'instant. » |
| « Rejetées » | « Aucune story rejetée. » |
| « Toutes » | « Aucune story pour l'instant : choisissez une demande et faites rédiger la première. » |

## Rédiger une story

La carte « Une demande » à droite fait rédiger une story pour une demande.

1. Ouvrez la liste « Demande » (« Choisir une demande… ») et choisissez une demande de type fonctionnalité. Un bug est listé mais ne se choisit pas : il affiche « bug, en triage : pas de story », car un bug passe par le triage par gravité et ne devient jamais une user story ([Le tri des bugs](/fr/method/bug-triage/)).
2. La carte montre la description de la demande, l'élément du backlog qui lui correspond s'il y en a un, et un lien vers ses preuves.
3. Cliquez sur « Rédiger la story ». Pendant le travail, le bouton affiche « Rédaction en cours… ».

L'indication sous le bouton dit ce qui se passe et ce qui ne se passe pas : « Rédaction, critique INVEST, révision si besoin, estimation : 3 à 7 appels au modèle, environ une minute. Rien n'est écrit dans Plane à cette étape. »

Pendant que René travaille, une note nomme les quatre étapes « Rédaction », « critique INVEST », « révision si besoin » et « estimation », compte le temps écoulé (« 12 s écoulées ») et indique que l'opération prend environ une minute sur le modèle auto-hébergé, jusqu'à deux quand la critique demande des révisions. Les étapes s'enchaînent côté serveur : la story s'ouvre dès qu'elle est prête. Une demande qui a déjà un brouillon en attente reçoit ce brouillon, pas un second.

Trois raccourcis mènent à la même carte. « Rédiger la story » dans le panneau latéral d'une demande ouvre l'écran avec la demande choisie (`?draft=<id>`) ; la rédaction ne démarre que lorsque la PO clique. René peut en rédiger une depuis la discussion ([Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/)). Un lot en rédige plusieurs (section suivante).

La rédaction échoue avec un message quand la demande est un bug (« Cette demande est un bug : elle part en triage par gravité, pas en user story. ») ou n'existe plus ou n'a aucune preuve (« Cette demande n'existe plus, ou n'a aucune preuve. »).

## Rédiger les cinq premières

La carte « Rédiger les premières du plan » fait rédiger en arrière-plan les premières fonctionnalités du plan. Son indication dit : les premières fonctionnalités du plan, dans l'horizon ; René saute les bugs, les demandes qui ont déjà une story et celles déjà au backlog ; chaque story attend ensuite la validation de la PO, une à une.

- « Nombre de demandes » : de 1 à 20, 5 par défaut.
- Une case à cocher, « Reprendre aussi les demandes dont vous avez rejeté la story ».
- Le bouton « Rédiger les 5 premières » (le nombre suit le champ) ; « Lancement… » pendant le démarrage.

Pendant le lot, une ligne d'avancement affiche « Rédaction en cours : 2 sur 5 » (une demande sautée ne compte pas comme rédigée : le lot passe à la demande suivante du plan). Le rapport est titré « Lot RUN-<n> · en cours » (états : « en cours », « terminé », « en échec », « arrêté ») avec un résumé comme « 3 rédigées · 2 sautées · 0 en échec ». Une ligne par demande montre sa place dans le plan (« n° 3 », ou « hors plan »), son titre et un badge de résultat : « Rédigée » (avec le lien vers sa story), « Sautée » ou « Échec » (avec le détail technique).

Une demande est sautée pour une seule raison, affichée sur sa ligne :

| Raison affichée | Sens |
|---|---|
| « bug : triage par gravité » | Un bug n'a pas de story. |
| « déjà une story » | La demande a déjà une story. |
| « déjà dans le backlog : CAD-<n> » | La demande est déjà un élément de travail dans Plane. |
| « story rejetée » | La PO a rejeté sa story et la case est décochée. |
| « rédaction déjà en cours » | Une autre rédaction de cette demande est en cours. |

Tant qu'aucune demande n'est traitée, le rapport dit « Aucune demande traitée pour l'instant. » Un seul lot, une seule priorisation ou une seule analyse tourne à la fois : en lancer un pendant qu'un autre tourne affiche « Un lot, une priorisation ou une analyse est déjà en cours : attendez qu'il se termine. » Le rapport se suit en direct et survit à un rechargement de la page ; si le suivi est perdu, il dit « Le suivi de ce lot ne répond plus : rechargez la page dans un moment. » Quand le lot se termine, ses stories attendent dans « À valider ».

## Lire un brouillon

Une story s'ouvre sur sa propre page, ou dans le panneau latéral quand on l'ouvre depuis un autre écran ([Le panneau latéral](/fr/app/side-panel/)). Le contenu est le même. Dans l'ordre de lecture :

1. **L'état**, en badge, et un lien vers la demande. Une story rédigée comme sous-élément d'un élément de travail existant renvoie aussi à sa story parente (« Story parente »).
2. **La base**, qui dit pourquoi la story existe :
   - « Problème traité » : le problème du thème que la story résout, en violet, avec « problème 1 sur 3 du thème ».
   - « Les besoins derrière la story » : l'énoncé de René pour chaque besoin, puis les mots du client (« Le client ») cités dessous, chacun avec l'id du retour qui ouvre le message. Des comptes accompagnent le titre (retours et comptes, puis les segments). Quand des retours sont arrivés après la rédaction, une ligne dit « 2 nouveaux retours depuis la rédaction ». Une story rédigée avant que ses besoins soient cités dit « Story rédigée avant que les besoins soient cités : ses preuves sont dans les contrôles. »
   - La place de la demande dans le plan au moment de la rédaction (« n° 3 du plan (RUN-<n>) quand elle a été rédigée »), puis « Dans le plan aujourd'hui » avec la position actuelle, la catégorie MoSCoW et les mêmes puces de facteurs que dans [Priorisation](/fr/app/prioritization/).
3. **Les mots**, modifiables (liste suivante).
4. **Les contrôles**, à côté des mots sur un grand écran, en dessous dans le panneau latéral.
5. **L'aperçu Plane** et **la décision** (tant que la story attend).

Les champs modifiables, chacun marqué « modifié » une fois changé :

- « Titre ».
- La phrase « En tant que » … « je veux » … « afin que » ….
- « Critères d'acceptation » : de 2 à 6 critères (« Entre 2 et 6 critères. »), numérotés « Critère 1 » et composés de « Étant donné », « quand » et « alors ». « Ajouter un critère » en ajoute un, « Retirer » en enlève un, dans ces bornes.
- « Hors périmètre », « Dépendances », « Questions ouvertes » : des listes de 5 lignes au plus ; « Ajouter » ajoute une ligne ; une liste vide affiche « Aucun. ».

« Persona » s'affiche sans se modifier, et les preuves non plus : « La persona et les preuves ne se modifient pas : vous corrigez les mots, pas les preuves. » Au-dessus des mots, la puce nomme le modèle et le run, avec « Brouillon écrit par le modèle : relisez-le et corrigez-le avant de valider. » Dès que la PO change quelque chose, la ligne devient « Modifiée : vos corrections partiront avec la validation. » Une story décidée est en lecture seule. Si une modification est refusée (un champ est vide ou trop court), l'écran dit « La story modifiée a été refusée : vérifiez qu'aucun champ n'est vide ou trop court. »

## Les contrôles

Le bloc « Contrôles » dit « Ce que l'agent a vérifié avant de vous soumettre la story. » Il a trois parties. Les règles qui les fondent sont sur [Les stories : INVEST, estimation, approbation](/fr/method/stories/).

**« INVEST ».** René critique la story selon six critères, affichés sous les lettres I N V E S T : « Indépendante », « Négociable », « Porteuse de valeur », « Estimable », « Assez petite », « Testable ». Chaque critère est « OK », « Fragile » ou « KO », avec la raison de René et, au besoin, une « Piste : » (une correction à essayer). Une story qui a un critère KO est révisée, 2 fois au plus, puis passe à la suite. Le verdict est celui du code : « Validée = aucun critère KO. Un critère fragile vous est signalé avec une piste, sans révision. » Le titre du bloc dit « Validée sans révision », « Validée après 1 révision » (ou 2), ou « Pas validée : au moins un critère reste KO. » / « Pas validée après 2 révisions : au moins un critère reste KO. »

**« Estimation ».** Des points sur l'échelle de Fibonacci (1, 2, 3, 5, 8, 13, 21), « relative aux stories de référence ». Un tableau « Comparée aux stories de référence » a trois colonnes, « Cette story est… », « Story de référence » et « Points » : pour chaque story de référence, il dit si celle-ci est « plus petite que », « comparable à » ou « plus grosse que » elle. Puis « Ce qui fait le coût » nomme les zones qui pèsent : « Interface », « Serveur », « Données », « Intégration », « Inconnues ». Au-delà de 13 points, le bloc dit « Plus de 13 points : découpage suggéré » et liste les morceaux proposés, ou « Aucun découpage proposé. » Le code vérifie que les comparaisons sont cohérentes avec les points avant d'accepter l'estimation.

**« Preuves ».** Les retours clients qui appuient la story, « N retours clients à l'appui. Cliquez pour lire. », chaque id ouvrant le message dans le panneau latéral ; « Aucune preuve. » quand il n'y en a pas.

Quand la PO a modifié les mots, les contrôles disent qu'ils décrivent le texte de René : « Critiquée avant vos modifications : le verdict porte sur le texte rédigé par l'agent. » et « Estimée avant vos modifications. » Les points restent. Un contrôle qui échoue ne bloque jamais la story : elle arrive sans cette aide et le dit : « La critique INVEST a échoué : la story vous arrive sans verdict. » ou « L'estimation a échoué : la story vous arrive sans points. » Si la dernière révision a échoué : « La dernière révision de l'agent a échoué : le verdict porte sur le texte affiché. » Une story rédigée avant ces contrôles dit « Pas de critique INVEST pour cette story (rédigée avant ce contrôle). » ou « Pas d'estimation pour cette story (rédigée avant ce contrôle). »

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Une story, du brouillon à Plane
  accDescr: René rédige une story à partir d'une demande, la critique selon les six critères INVEST, la révise 2 fois au plus tant qu'un critère est KO, puis l'estime. La story attend la PO. La PO valide, et seulement alors un élément de travail est créé dans Plane ; ou elle régénère, ce qui relance la rédaction ; ou elle rejette, et rien n'est envoyé.
  request[Demande]
  draft[Rédiger la story]
  critique[Critiquer avec INVEST]
  revise[Réviser<br/>2 fois au plus]
  estimate[Estimer en points]
  review[La PO relit<br/>et corrige les mots]
  plane[Élément de travail dans Plane]
  request --> draft --> critique
  critique -- un critère KO --> revise --> critique
  critique -- validée ou révisions épuisées --> estimate --> review
  review -- valide --> plane
  review -- régénère --> draft
  class request src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>René rédige, contrôle et estime ; la story attend ensuite, et seule la validation de la PO écrit dans Plane.</figcaption>
</figure>

## La décision

Tant qu'une story attend, trois boutons se trouvent sous elle. Une story se décide une seule fois, et la validation est la seule porte vers Plane : aucun autre écran et aucun outil de l'assistant ne crée d'élément de travail.

| Bouton | Ce qui se passe |
|---|---|
| « Valider et envoyer dans Plane » ; « Envoi dans Plane… » pendant l'envoi | La story, avec les corrections de la PO, devient un élément de travail dans Plane. L'écran affiche alors « Envoyée dans Plane : CAD-<n> » avec un lien vers l'élément, et « Copie exportée : » suivi de la clé de la copie Markdown gardée en stockage. |
| « Régénérer » ; « Nouvelle rédaction… » | René rédige de nouveau à partir de la même demande, avec les mêmes contrôles ; le nouveau brouillon attend à son tour. |
| « Rejeter » ; « Rejet… » | « Story rejetée : rien n'a été envoyé dans Plane. » |

Une seconde décision, depuis un autre onglet ou depuis la discussion, est refusée : « Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée. » Une story introuvable dit « Aucune story avec ce numéro. »

La pause est réelle : le workflow de la story s'arrête sur un `interrupt()` après l'estimation et ne reprend que sur la réponse de la PO. La story en pause est enregistrée en base de données : elle survit à un redémarrage. L'élément de travail porte l'identifiant propre de la story comme identifiant externe : un envoi lancé deux fois retrouve l'élément déjà créé au lieu d'en créer un second. Dès qu'une demande a une story estimée, les points de la story remplacent la taille en tee-shirt de René comme Effort de cette demande dans [Priorisation](/fr/app/prioritization/).

## L'aperçu Plane

Avant de valider, la carte « Aperçu Plane » montre exactement ce que Plane recevra : « Exactement ce que Plane recevra à la validation. Aucune citation client n'y part. »

| Champ | Contenu |
|---|---|
| « Titre » | Le titre de la story. |
| « Étiquettes » | L'étiquette `rené` et le module de la story. |
| « Priorité » | Déduite de la catégorie MoSCoW de la demande : « Urgente », « Haute », « Moyenne », « Basse » ou « Aucune ». |
| « Parent » | L'élément de travail parent quand la story est un sous-élément d'un élément déjà au backlog : « Rédigée comme sous-élément de CAD-<n>, déjà au backlog. » |
| « Identifiant externe » | L'identifiant propre de la story, qui évite les doublons. |
| « Description » | La story, ses critères, le hors périmètre, les dépendances et les questions ouvertes, la ligne d'estimation, et une section « Pourquoi » : le problème, les besoins dans les mots de René et les ids des retours, chacun renvoyant à René. Jamais une citation client. |

## Quand l'envoi échoue

Quand la validation réussit mais que Plane ne répond pas, la story passe dans « À renvoyer » avec l'état « Validée, envoi à reprendre ». La page de la story affiche un avertissement, « Validée, mais l'envoi dans Plane a échoué. Rien n'a été créé en double : réessayez quand Plane répond. », le détail technique de l'erreur et le bouton « Réessayer l'envoi » (« Envoi… » pendant l'envoi). Une reprise sur une story déjà envoyée, ou non validée, est refusée : « Cet envoi ne peut pas être repris : la story a déjà été envoyée, ou n'est pas validée. » Comme l'identifiant externe est celui de la story, une reprise ne crée jamais de doublon.

## Les statuts

Une story est dans l'un de ces états :

| Badge | Sens |
|---|---|
| « À valider » | Un brouillon en pause à la relecture : il attend la PO. (Dans l'en-tête de la story : « Brouillon : attend votre décision ».) |
| « Brouillon » | Un brouillon qui n'est pas en pause à la relecture. |
| « Validée, envoi à reprendre » | Validée, mais l'envoi dans Plane a échoué. |
| « Validée » | Validée ; l'envoi est en cours. |
| « Envoyée » (« Envoyée dans Plane ») | Envoyée : un élément de travail existe dans Plane. |
| « Rejetée » | Rejetée : rien n'a été envoyé. |

Dans les données de démonstration, la story « Implémenter l'authentification unique via SAML » est envoyée avec 8 points, et plusieurs brouillons attendent avec un verdict INVEST « validée ».

## À lire aussi

- [Les stories : INVEST, estimation, approbation](/fr/method/stories/) : les contrôles, la boucle de révision et la règle d'approbation en détail.
- [Rédiger une story dans la discussion](/fr/assistant/stories-from-chat/) : demander une story à René depuis la fenêtre de discussion.
- [Priorisation](/fr/app/prioritization/) : comment les points d'une story alimentent l'Effort d'une demande.
- [Demandes](/fr/app/requests/) : les demandes dont on rédige une story.
- [Le graphe des stories](/fr/core/stories/) : comment la rédaction et l'envoi sont construits.
