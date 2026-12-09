---
title: "Stories"
description: "Comment René rédige les user stories, comment le PO les relit, les approuve et les envoie dans Plane, et que faire quand l'envoi échoue."
sidebar:
  order: 120
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Les onglets

<!-- to write: « À valider », « À renvoyer », « Envoyées », « Rejetées », « Toutes » -->

## Rédiger une story

<!-- to write: from a request; progress steps -->

## Rédiger les cinq premières

<!-- to write: which requests are skipped and why -->

## Lire un brouillon

<!-- to write: fields, basis (evidence), checks -->

## Les contrôles

<!-- to write: INVEST verdicts, revisions; link to the method page -->

## La décision

<!-- to write: approve, reject, regenerate; approval is the only door to Plane; Mermaid flowchart LR -->

## L'aperçu Plane

<!-- to write: what is sent -->

## Quand l'envoi échoue

<!-- to write: « À renvoyer », retry -->

## Les statuts

<!-- to write: every status and its meaning -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

« Stories » transforme une demande classée en une user story que l'équipe peut construire. Son sous-titre est tout le
contrat : « Rédigées par René à partir d'une demande, vérifiées INVEST et estimées. Relisez, corrigez les mots,
validez : rien ne part dans Plane sans votre validation. »

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: Une story, du brouillon à Plane
  accDescr: René rédige une story à partir d'une demande et de ses retours. René la critique selon les six critères INVEST ; une story avec un critère KO est révisée, 2 fois au plus, puis estimée en points par rapport aux stories de référence. La story attend alors le PO. Le PO corrige les mots et valide, et alors seulement un élément de travail est créé dans Plane ; ou demande un autre brouillon, qui repasse par les mêmes contrôles ; ou la rejette, et rien ne sort de René.
  request[Une demande de fonctionnalité<br/>et ses retours]
  draft[René rédige la story]
  critique[René la critique<br/>six critères INVEST]
  revise[René la révise<br/>2 fois au plus]
  estimate[René l'estime<br/>par rapport aux stories de référence]
  review[Le PO relit<br/>corrige les mots]
  plane[Un élément de travail<br/>dans Plane]
  rejected[Rejetée<br/>rien n'est envoyé]
  request --> draft --> critique
  critique -- un critère KO --> revise --> critique
  critique -- validée, ou révisions épuisées --> estimate --> review
  review -- valide --> plane
  review -- rejette --> rejected
  review -- régénère --> draft
  class request,rejected src
  class draft,critique,revise,estimate step
  class review po
  class plane ext
```

<figcaption>René rédige, vérifie et estime ; la story attend ensuite, et seule la validation du PO écrit dans Plane.</figcaption>
</figure>

#### La liste

Les stories sont rangées en quatre onglets, un par question que se pose le PO : « En attente », « Envoyées »,
« Rejetées », « Toutes ». Chaque ligne montre la story, sa demande, son statut, ses points et son verdict INVEST :
« validée », « à revoir », ou « — » s'il n'y en a pas. En ouvrant l'écran, le PO tombe sur ce qui demande une
décision : la story en attente la plus récente, dans « En attente ».

#### Faire rédiger une story

« Nouvelle story » : choisir une demande dans « Choisir une demande… », puis « Rédiger la story ». Un bug est listé
mais ne peut pas être choisi (« bug, en triage : pas de story ») : un bug part au tri par gravité, jamais dans une user
story.

L'aide dit ce qui va se passer et ce qui ne se passera pas : « Rédaction, critique INVEST, révision si besoin,
estimation : 3 à 7 appels au modèle, environ une minute. Rien n'est écrit dans Plane à cette étape. » Pendant ce
temps, une note nomme les étapes et compte les secondes, et la story s'ouvre dès qu'elle est prête.

Deux raccourcis mènent ici aussi : « Rédiger la story » dans le panneau latéral d'une demande ouvre cet écran avec la
demande choisie (la rédaction démarre quand le PO la lance), et René peut en rédiger une depuis la conversation quand
le PO la demande ([René, l'assistant](/fr/assistant/#rédiger-une-story-depuis-la-conversation)).

#### La story ouverte

Sous la liste, la story ouverte : sa [chaîne](/fr/app/reading-a-screen/#la-chaîne), « Story #n », son statut
(« Brouillon : attend votre décision ») et un lien vers sa demande. Les mots sont ceux de René tant que le PO ne les
change pas : une pastille nomme le modèle et l'exécution, avec « Brouillon écrit par le modèle : relisez-le et
corrigez-le avant de valider. »

##### Les mots, modifiables

- « Titre ».
- La phrase : « En tant que » … « je veux » … « afin que » ….
- « Critères d'acceptation », chacun « Étant donné » … « quand » … « alors » …, de 2 à 6 ; « Ajouter un critère » et
  « Retirer ».
- « Hors périmètre », « Dépendances », « Questions ouvertes ».

La persona et les preuves sont affichées, jamais modifiées : « La persona et les preuves ne se modifient pas : vous
corrigez les mots, pas les preuves. » Dès que le PO change quelque chose, l'écran affiche « Modifiée : vos corrections
partiront avec la validation. »

##### Les contrôles

À côté des mots, « Contrôles » : « Ce que l'agent a vérifié avant de vous soumettre la story. »

- **INVEST.** Les six critères en lettres, I N V E S T (« Indépendante », « Négociable », « Porteuse de valeur »,
  « Estimable », « Assez petite », « Testable »), chacun OK, Fragile ou KO avec la raison donnée par René et, si
  besoin, une « Piste : ». Le verdict est celui du code : « Validée = aucun critère KO. Un critère fragile vous est
  signalé avec une piste, sans révision. » Il se lit « Validée sans révision », « Validée après 1 révision », ou « Pas
  validée… » quand un critère reste KO après les révisions. [La règle INVEST](/fr/app/method/#la-critique-invest).
- **« Estimation ».** Des points sur l'échelle de Fibonacci, « relative aux stories de référence » : un tableau dit,
  pour chaque story de référence, si celle-ci est « plus petite que », « comparable à » ou « plus grosse que » elle,
  avec ses points ; puis « Ce qui fait le coût » : interface, serveur, données, intégration, inconnues. Au-delà de 13
  points, « Plus de 13 points : découpage suggéré ». Le code vérifie que les comparaisons tiennent avec les points
  avant d'accepter l'estimation. [La règle d'estimation](/fr/app/method/#lestimation-relative).
- **« Preuves »** : les retours clients derrière la story, chaque « #id » ouvrant le message. « Cliquez pour lire. »

Après une retouche du PO, les contrôles disent qu'ils portent sur le texte de René : « Critiquée avant vos
modifications », « Estimée avant vos modifications ». Un contrôle qui a échoué ne bloque pas la story : elle arrive au
PO sans cette aide et le dit (« La critique INVEST a échoué : la story vous arrive sans verdict. »).

#### La décision

Trois boutons, seulement tant que la story attend :

| Bouton | Ce qui se passe |
|---|---|
| « Valider et envoyer dans Plane » | La story, avec les retouches du PO, devient un élément de travail dans Plane. L'écran affiche alors « Envoyée dans Plane : CAD-… », un lien vers l'élément, et la clé de la copie Markdown gardée dans le stockage (« Copie exportée : »). |
| « Régénérer » | René rédige à nouveau à partir de la même demande ; le nouveau brouillon repasse par les mêmes contrôles et attend à nouveau. |
| « Rejeter » | « Story rejetée : rien n'a été envoyé dans Plane. » |

Une story se décide une fois. Une seconde décision, depuis un autre onglet ou depuis la conversation, est refusée :
« Cette story n'attend plus de décision : elle a déjà été validée, rejetée ou envoyée. »

#### Dessous

- **La pause est réelle.** Après l'estimation, le workflow de story de René s'arrête sur un `interrupt()` de
  LangGraph et attend la réponse du PO. Rien avant n'écrit dans Plane, et c'est le seul chemin vers Plane : aucun autre
  écran et aucun outil de l'assistant ne peut créer un élément de travail. La story en pause est enregistrée en base :
  elle survit à un redémarrage. [La validation avant Plane](/fr/app/method/#la-validation-avant-plane).
- **Une story, un élément de travail.** L'élément porte l'identifiant de la story comme identifiant externe ; un envoi
  qui s'exécute deux fois retrouve l'élément déjà créé au lieu d'en créer un second. Sa description porte l'estimation
  et nomme les identifiants des retours derrière la story.
- **Les mots du PO, pas les preuves.** À la validation, les identifiants des preuves restent tels que le code les a
  fixés, et la persona est vérifiée. Quand le PO a changé les mots, le verdict et l'estimation sont marqués comme
  portant sur le texte de René ; les points restent, et le PO peut ajuster l'Effort de la demande dans
  [Priorisation](/fr/app/prioritization/#corriger-le-classement).
- **Une story estimée nourrit le classement.** Dès qu'une demande a une story estimée, ses points remplacent la
  taille de T-shirt de René comme Effort de la demande.
