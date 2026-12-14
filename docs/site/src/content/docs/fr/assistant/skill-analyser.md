---
title: "/analyser : analyser les retours"
description: "Comment la compétence /analyser parcourt les nouveaux retours dans la discussion, en deux étapes : les besoins, puis où va chacun."
sidebar:
  order: 70
---

La compétence `/analyser` (« Analyser les retours ») mène l'analyse guidée depuis la discussion : René lit les retours pas encore lus, un à la fois, et la Product Owner (la PO) règle chacun en deux étapes. Cette page s'adresse à la PO qui préfère le faire dans la conversation plutôt que de laisser tourner une analyse complète. La même analyse, vue depuis les écrans, est sur [Analyse guidée](/fr/app/guided-analysis/).

## Ce que fait /analyser

C'est le code qui mène l'analyse, pas le modèle. Il lit le retour suivant et la PO répond sur des cartes. René répond aux questions de la PO entre deux décisions et ne fait jamais avancer la session. Il y a une session à la fois.

Pour chaque retour, deux étapes :

1. **Étape 1, les besoins** (« étape 1 sur 2 : les besoins »). René a lu le retour et liste ses besoins. La PO les lit, en juge un autrement, en fait un bug ou une fonctionnalité, en retire un, ou en ajoute un (« Ajouter un besoin », en citant les mots du retour). Les mots d'un besoin se modifient dans le panneau. Puis « Valider les besoins ».
2. **Étape 2, où va chaque besoin** (« étape 2 sur 2 : où ils vont »). Le code a choisi une route pour chaque besoin encore en jeu, y compris ceux auxquels la documentation répond déjà ; dessous, René écrit une phrase de pourquoi (« Pourquoi »). Une route est : rejoindre une demande existante (« peut rejoindre … »), devenir une nouvelle demande (une fonctionnalité ou un bug, avec un titre que René a écrit et que la PO peut changer, et un thème facultatif), ou ne rejoindre rien pour l'instant (« Plus tard » ou « Sans suite »). Un besoin auquel la documentation répond (« Déjà possible », « Déjà livré ») est aussi sur la carte, avec sa citation et sans phrase de René : il ne prend aucune demande et « Valider » n'écrit rien pour lui, mais la PO peut quand même le ranger. La PO accepte la route de René ou en choisit une autre : une autre demande (cherchée par clé ou par mots), une nouvelle demande, ou nulle part pour l'instant. Chaque choix est envoyé aussitôt. Puis « Valider » (« Valider les n » quand il y a plusieurs besoins).

## Démarrer

- Un `/analyser` nu, quand des retours nouveaux et des retours partiellement lus attendent, demande lesquels d'abord : « n nouveaux retours et p retours partiels attendent (…). Je commence par les nouveaux, ou je reprends d'abord les partiels ? », avec les boutons « Les nouveaux » et « Les partiels ». Avec un seul type, il commence par lui. Un retour laissé « Plus tard » est partiel.
- `/analyser FB-<n>`, ou « analyse FB-<n> » en mots, analyse ce retour : le code charge la compétence et ouvre la session. Les retours nommés forment toute la file, dans l'ordre. Un retour déjà analysé fait l'objet d'une question : « FB-<n> est déjà analysé. Souhaitez-vous que je le réanalyse ? ». Un retour qui n'existe pas est signalé (« Je ne trouve pas FB-<n> : pouvez-vous vérifier le numéro ? ») ; un retour « hors analyse » aussi, avec une proposition de le remettre (« FB-<n> est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ? ») ; un retour en cours d'analyse par une autre personne l'est aussi (« FB-<n> est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré. »). Rien ne démarre sur un retour nommé qui est refusé.
- Si la session est arrêtée, la commande la reprend. Si une carte attend déjà, la commande la montre de nouveau, et un retour nommé entre-temps rejoint la file et passe juste après.
- Quand rien n'est à lire : « Aucun retour à analyser : tous sont analysés. »

« Flux » envoie la commande à la place de la PO. Après « Recevoir un retour client », une fois le nouveau retour lu, la discussion de René s'ouvre et envoie d'elle-même `/analyser FB-<n>` ; si une réponse s'affiche encore à ce moment, la commande est placée dans la zone de saisie pour que la PO l'envoie. Voir [Flux](/fr/app/flux/).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Les deux étapes de /analyser
  accDescr: Le code ouvre le retour suivant. Étape 1 : René a listé les besoins et la PO les valide. Étape 2 : le code a choisi une route pour chaque besoin et René l'explique ; la PO valide ou choisit une autre route. Puis la PO prend le retour suivant ou s'arrête. Plus tard garde les besoins d'un retour pour plus tard et le rend partiel.
  next[Retour suivant]
  needs[Étape 1<br/>les besoins]
  routes[Étape 2<br/>où va chacun<br/>René dit pourquoi]
  done[Analyse terminée]
  later[Plus tard<br/>retour partiel]
  choice[Retour suivant<br/>ou Arrêter là]
  next --> needs
  needs -- Valider les besoins --> routes
  needs -- Plus tard --> later
  routes -- Valider --> done
  routes -- Plus tard --> later
  done --> choice
  later --> choice
  choice --> next
  class next src
  class needs,routes step
  class done,later,choice po
```

<figcaption>Le code fait avancer la session ; la PO valide chaque étape ; « Plus tard » garde les besoins pour plus tard.</figcaption>
</figure>

## Une étape dans la discussion

Une étape apparaît dans le fil comme un bloc dessiné par le code, en encre neutre (pas en violet) : il ne porte pas de puce de modèle, parce que c'est le code qui l'a écrit. Les mots de René dans la carte (un besoin, un titre, son pourquoi) restent en violet.

Une carte montre, dans l'ordre : le retour et son compte, où en est la session (« Retour 2 sur 5 » ; « Proposition 1 sur 2 » quand un retour en fait plusieurs), les notes de l'étape, et les réponses. Les notes comprennent « Rien à ranger : ce retour n'exprime aucune demande. », « Retour signalé (consigne suspecte) : rien n'est rédigé à partir de ses mots. », et « Ce retour porte un besoin que vous avez déjà validé : je garde votre lecture et je ne le relis pas. »

Les boutons :

| Bouton | Où | Ce qu'il fait |
|---|---|---|
| « Valider les besoins » | Étape 1 | Les besoins sont justes ; l'étape 2 s'ouvre. |
| « Valider » / « Valider les n » | Étape 2 | Applique chaque route telle que choisie. |
| « Plus tard » | Les deux | Garde les besoins du retour pour plus tard ; le retour reste partiel et ils reviennent avec les besoins à traiter. |
| « Autres choix » | Les deux | « Réanalyser » (relire le retour ; les besoins que la PO a gardés restent), « Sortir le retour de l'analyse » (il n'est plus proposé ; « Remettre dans l'analyse » le reprend). |

Une fois une étape derrière, sa carte se replie sur son en-tête : « Besoins de FB-<n> validés » (avec « n reformulés par vous »), puis « Analyse de FB-<n> terminée » avec une ligne par besoin (« rejoint », « ouvre », « plus tard, avec les besoins à traiter », « sans suite », « sans demande : déjà possible »). Une carte plus ancienne du fil se replie aussi : la dernière répond.

Un besoin rangé ou mis de côté pendant que la carte attend (dans le panneau, par exemple) est affiché comme tel et laissé tel quel : « Rangé entre-temps, « Valider » n'y touche plus : il est dans … ». Quand il ne reste rien à ranger, René dit « Plus rien à ranger pour FB-<n> : ses besoins ont été rangés entre-temps. » Après « Valider », sa ligne est « C'est fait : le besoin 1 rejoint …, le besoin 2 ouvre …, le besoin 3 attend. », avec « le besoin 4 reste sans demande : déjà possible » pour un besoin couvert, ou « Rien à ranger : … » quand rien n'a été écrit.

**Ce que veulent dire « Plus tard » et « Sans suite ».** « Plus tard » garde un besoin ouvert, dans aucune demande, et son retour partiel ; il revient. « Sans suite » le met de côté pour de bon : René ne le propose plus. La PO décide au clic, jamais René.

Quand un retour est terminé, la carte propose « Retour suivant · FB-<n> » (« Terminer la file » à la fin) et « Arrêter là ». « Arrêter là » termine la session : « D'accord, on s'arrête là. » La compétence se termine avec elle.

La PO répond sur la carte, avec les boutons. Tant qu'une carte attend, la zone de saisie est désactivée (« Répondez d'abord à la carte ») ; la PO répond, puis demande ce qu'elle veut à René. Quand la file est finie, l'étape dit « La file est terminée. » avec le décompte, « Vos décisions » (appliquées, modifiées, ignorées, passées, périmées, gardées pour plus tard, sans suite, remplacées).

### Quand une étape est refusée

Le code dit pourquoi une étape n'a rien fait au lieu de l'ignorer.

| Message | Cause |
|---|---|
| « Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours. » | La carte cliquée n'est pas la proposition que la session tient maintenant ; la discussion montre la courante. |
| « Aucune proposition n'attend votre décision. » | Une décision sans rien en attente. |
| « La session n'est pas arrêtée : rien à reprendre. » | « Reprendre » alors que la session n'est pas arrêtée. |
| « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. » | Une autre étape d'une session guidée tourne. |
| « Ce titre n'a pas pu être retenu : rien n'a été appliqué. » | Le nouveau titre est vide, trop long, ou celui qui est proposé. |
| « Cette reformulation n'a pas pu être retenue : rien n'a été appliqué. » | Les nouveaux mots d'un besoin ont été refusés. |
| « L'analyse guidée n'est pas disponible ici. » | Aucune session guidée n'est disponible. |

## Arrêter et reprendre

Une session se met en pause d'elle-même, et l'étape dit pourquoi :

- « Session arrêtée : « Reprendre » revient où vous en étiez. » quand la PO l'a arrêtée.
- « Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour. » quand le fournisseur du modèle a échoué.
- Quelques retours sont passés sans rien à proposer : « Quelques retours passés sans rien à proposer : « Reprendre » continue la file. » Dans la discussion, le code reprend lui-même ce genre de pause, jusqu'à cinq fois dans un message.
- Entre deux retours, « Retour suivant » continue la file.

« Quitter » dans la pastille de compétence quitte la compétence et laisse la session où elle en est ; `/analyser` la reprend.

Un retour qui tente de donner des instructions à une IA est signalé : « Attention : ce retour contient des consignes qui me sont adressées. Je les ignore. » René n'écrit rien à partir de ses mots et le retour n'est jamais obéi.

## À lire aussi

- [Analyse guidée](/fr/app/guided-analysis/) : le principe, les points d'entrée, et ce qu'une décision change.
- [Les compétences](/fr/assistant/skills/) : démarrer et quitter une compétence.
- [Les propositions](/fr/assistant/proposals/) : les cartes et leurs boutons.
- [Du retour au thème](/fr/method/understanding-feedback/) : comment se forment besoins, demandes et thèmes.
