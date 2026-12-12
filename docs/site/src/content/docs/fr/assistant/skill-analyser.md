---
title: "/analyser : analyser les retours"
description: "Comment la compétence /analyser parcourt les nouveaux retours dans la discussion."
sidebar:
  order: 70
---

La compétence `/analyser` (« Analyser les retours ») mène l'analyse guidée depuis la discussion : René lit les retours pas encore lus, un à un, et propose où ranger chaque besoin. Cette page s'adresse à la Product Owner (la PO) qui préfère le faire dans la conversation plutôt que de la laisser à une analyse complète.

## Ce que fait /analyser

Taper `/analyser` ouvre l'analyse guidée ; la session tourne ici, dans la discussion, et il n'y a qu'une session à la fois. Voir [Analyse guidée](/fr/app/guided-analysis/) pour ce que l'analyse lit et ce qu'une décision change.

- Si aucune session ne tourne, la commande en démarre une.
- Si la session est arrêtée, la commande la reprend.
- Si une proposition attend déjà, la commande la montre de nouveau.
- `/analyser FB-412` (une clé de retour) démarre une nouvelle session sur ce retour en premier, quand il est non lu ; René poursuit ensuite avec les autres retours non lus, du plus ancien au plus récent. Si une session attend déjà, la commande montre cette session comme avant : la clé ne passe pas devant la file.

« Flux » envoie la commande à la place de la PO. Après « Recevoir un retour client », une fois le nouveau retour lu, la discussion de René s'ouvre et envoie d'elle-même `/analyser FB-<n>` ; si une réponse est encore en cours d'écriture à ce moment-là, la commande est placée dans la zone de saisie pour que la PO l'envoie. Pendant qu'une session est en cours, `/analyser FB-<n>` n'en démarre pas une autre : le retour rejoint la file de la session en cours, et René le prend au bout de la file. Voir [Flux](/fr/app/flux/#recevoir-un-retour-client).

C'est le code qui mène l'analyse, pas le modèle. Le code lit le retour suivant, propose où ranger chacun de ses besoins (dans une demande existante, ou dans une nouvelle demande rédigée à partir du retour) et attend la PO. Une étape lancée depuis la discussion ne fait aucun appel au modèle de René pour la décision elle-même. René ne répond qu'aux questions que la PO pose entre deux décisions.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Une étape de /analyser
  accDescr: Le code lit le prochain retour non lu et propose un rangement pour chaque besoin. La PO décide sur la carte. René répond aux questions entre deux décisions sans faire avancer la session.
  next[Prochain retour non lu]
  propose[Proposer où va chaque besoin]
  decide[La PO décide]
  apply[Appliquer ou ignorer]
  ask[René répond à une question]
  next --> propose --> decide --> apply --> next
  decide -.-> ask -.-> decide
  class next src
  class propose,apply,ask step
  class decide po
```

<figcaption>Le code fait avancer la session ; la PO décide chaque proposition ; une question ne la fait jamais avancer.</figcaption>
</figure>

## Une étape dans la discussion

Une étape apparaît dans la conversation comme un bloc dessiné par le code, en encre neutre (pas en violet) : il ne porte pas de puce de modèle, puisque c'est le code qui l'a écrit. La carte qu'il contient garde les mots de René en violet, comme partout.

Une étape montre, dans l'ordre :

1. Ce qu'a fait la dernière réponse de la PO, ou pourquoi elle a été refusée (voir plus bas).
2. Où en est la session : « Retour 2 sur 5 » avec la puce du retour, et « Proposition 1 sur 2 » quand un même retour donne plusieurs propositions.
3. Les notes de l'étape, comme « Rien à ranger : ce retour n'exprime aucune demande. » ou « Retour signalé (consigne suspecte) : René ne rédige rien à partir de ses mots. »
4. La carte de la proposition, avec ses boutons « Appliquer », « Modifier » (pour changer le titre d'une nouvelle demande avant de l'appliquer) et « Ignorer », et les boutons « Passer » et « Arrêter ».

La PO répond de trois façons, toutes lues par le code et jamais par le modèle :

- **Un bouton** de la carte. Le bouton nomme la proposition à laquelle il répond ; un clic sur une carte qui n'est plus celle à l'écran est refusé.
- **Une réponse tapée.** Dans la compétence, un message qui est exactement « oui » applique la proposition et « non » l'ignore. Les mots « passer », « arrêter » et « reprendre » font ce que font les boutons.
- **Une question.** Tout autre message est une question pour René, qui répond avec ses outils de lecture (lire un objet, lister, chercher) et termine en disant que la proposition attend toujours sa décision. Une question ne fait jamais avancer la session.

Quand la file se termine, l'étape dit « La file est terminée : chaque retour a été lu. » avec le décompte « Vos décisions » : appliquées, modifiées, ignorées, passées, périmées. Quand rien n'est à lire, elle dit « Aucun retour à analyser : tous sont déjà lus. »

### Quand une étape est refusée

Le code dit pourquoi une étape n'a rien fait, au lieu de l'ignorer.

| Message | Cause |
|---|---|
| « Cette proposition n'est plus celle à l'écran : la session a avancé (depuis Flux ou un autre message). Voici où elle en est. » | La carte cliquée n'est pas la proposition que la session tient maintenant ; la discussion montre la proposition en cours. |
| « Aucune proposition n'attend votre décision. » | Une décision alors que rien n'attend. |
| « La session n'est pas en pause : rien à reprendre. » | « Reprendre » alors que la session n'est pas arrêtée. |
| « Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée. » | Une autre étape d'une session guidée tourne. |
| « L'analyse des retours est en cours. Réessayez dans un instant, quand elle sera terminée. » | Une analyse complète est en cours. |
| « Le classement est en cours de calcul. Réessayez dans un instant, quand il sera terminé. » | Une priorisation est en cours. |
| « Une remise à zéro de l'analyse est en cours. Réessayez quand elle sera terminée. » | Une remise à zéro de l'analyse est en cours. |
| « Des stories sont en cours de rédaction. Réessayez dans un instant, quand elles seront prêtes. » | Un lot de stories est en rédaction. |
| « Titre refusé, rien n'a changé : » suivi de la raison | Le nouveau titre est vide, trop long, ou identique à celui proposé. |
| « L'analyse guidée n'est pas disponible ici. » | Aucune session guidée n'est disponible. |

## Arrêter et reprendre

« Arrêter » arrête la session sur la proposition en cours, qui reste en attente ; « Reprendre » continue à partir de là. Une session se met aussi en pause toute seule, et l'étape dit pourquoi :

- « Session arrêtée. « Reprendre » revient où vous en étiez. » quand la PO l'a arrêtée.
- « Le serveur du modèle ne répond plus. « Reprendre » relit le même retour quand il répond. » quand le fournisseur du modèle a échoué.
- Quelques retours passés sans rien à proposer : « Reprendre » continue la file. Dans la discussion, le code reprend lui-même ce genre de pause, jusqu'à cinq fois dans un même message, pour qu'un message n'attende jamais une longue file.

« Passer » ignore la proposition en cours et les suivantes du même retour ; ses besoins restent ouverts. « Quitter » sur la barre de compétence quitte la compétence et laisse la session où elle en est.

Un retour qui tente de donner des consignes à une IA est signalé : René ne rédige rien à partir de ses mots et ne lui obéit jamais.

## À lire aussi

- [Analyse guidée](/fr/app/guided-analysis/) : le principe, les points d'entrée, et ce qu'une décision change.
- [Les compétences](/fr/assistant/skills/) : démarrer et quitter une compétence.
- [Les propositions](/fr/assistant/proposals/) : la carte, « oui » et « non ».
- [Du retour au thème](/fr/method/understanding-feedback/) : comment se forment besoins, demandes et thèmes.
