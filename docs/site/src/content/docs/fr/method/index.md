---
title: La méthode de René
description: Qui juge et qui calcule chez René, et la chaîne qui transforme les retours clients en une story validée pour Plane.
sidebar:
  order: 10
---

La méthode de René est l'ensemble des règles qui transforment les retours clients en un plan classé et en user stories. Cette page s'adresse aux PO et aux relecteurs : elle dit ce que décide le modèle, ce que décide le code, et où chaque règle est expliquée.

## Qui juge, qui calcule

Le modèle lit et écrit ; le code calcule. Le partage est le même à chaque étape. Les modifications de la PO suivent la même règle : la PO décide, et le code recalcule chaque nombre sans appel au modèle.

| Le modèle (René) | Le code |
|---|---|
| Lit chaque retour et écrit les besoins qu'il contient | Compte, trie et regroupe les besoins en demandes et en thèmes |
| Juge un besoin face à la documentation (existe, livré, limite connue, défaut, nouveau) | Retrouve les sections de documentation, vérifie le verdict, tranche seul quand rien n'est assez proche |
| Nomme un thème et rédige une demande | Calcule Reach, Confiance, RICE, l'ordre, la capacité et les dates |
| Choisit un niveau d'Impact sur une grille et une taille de t-shirt pour l'effort | Transforme le niveau et la taille en nombres |
| Propose une catégorie MoSCoW pour chaque demande | Applique la règle de capacité : il peut baisser une proposition, jamais la relever |
| Rédige une user story et la critique selon INVEST | Décide si la story passe, compte les révisions, vérifie l'estimation |
| Rédige une fiche de bug (titre, impact, étapes pour reproduire, attendu, constaté) | Écrit la gravité, les comptes, les preuves et la priorité dans Plane |
| Dit, pour chaque besoin, pourquoi il va dans une demande (une phrase) | Choisit chaque route : la demande que rejoint un besoin, ou une nouvelle |

Comme le code calcule le score, les mêmes entrées donnent toujours le même rang. Comme le modèle ne compte jamais, aucun chiffre affiché ne vient d'un calcul de modèle.

## La chaîne du retour à la story

Un retour est un message d'un client : un e-mail, un élément d'Intake, un commentaire ou un message dans l'application. René le lit en besoins. La PO arrête les besoins à une première étape, puis René propose où va chaque besoin à une seconde étape, et la PO valide. Une demande regroupe les besoins qui réclament la même chose, et les thèmes regroupent les demandes voisines. Le code note chaque demande de fonctionnalité et remplit le plan. Une fonctionnalité devient une story ; un bug devient une fiche de bug. La PO valide la story ou la fiche avant que quoi que ce soit soit écrit dans Plane.

La PO intervient dans les deux premières étapes : elle peut reformuler, scinder, fusionner, ajouter ou supprimer un besoin, le faire juger autrement, le mettre de côté (« Plus tard » ou « Sans suite ») et choisir une autre route que celle de René. Voir [L'analyse guidée](/fr/app/guided-analysis/) et [Modifier l'analyse](/fr/app/changing-the-analysis/).

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Du retour à Plane, pour une fonctionnalité et pour un bug
  accDescr: Un retour est lu en besoins ; la PO arrête les besoins, René route chaque besoin vers une demande et dit pourquoi, et la PO valide. Les demandes sont regroupées en thèmes et notées ; une demande de fonctionnalité devient une story et un bug devient une fiche de bug. La PO valide l'une ou l'autre, puis elle est écrite dans Plane.
  fb[Retour]
  needs[René lit les besoins]
  step1[La PO arrête les besoins]
  step2[René route et dit pourquoi<br/>la PO valide]
  plan[Demandes, thèmes<br/>RICE, plan]
  story[Brouillon de story]
  bug[Brouillon de fiche de bug<br/>le code écrit la gravité]
  approve[La PO valide]
  plane[Élément dans Plane]
  fb --> needs --> step1 --> step2 --> plan
  plan -- fonctionnalité --> story --> approve
  plan -- bug --> bug --> approve
  approve --> plane
  class fb src
  class needs,plan,story,bug step
  class step1,step2,approve po
  class plane ext
```

<figcaption>Rien n'arrive dans Plane avant la validation de la story ou de la fiche de bug par la PO.</figcaption>
</figure>

## Les preuves partout

Chaque thème, demande, score et story garde les ids des retours qui le justifient. Chaque facteur d'un score garde ses entrées : les comptes, les canaux, les citations et les retours écartés. Le panneau « Pourquoi ce rang ? » décompose n'importe quel nombre. Un retour signalé comme consigne adressée à une IA est exclu de tous les facteurs et n'est plus jamais montré à un modèle.

## Les pages de la méthode

| Page | Ce qu'elle explique |
|---|---|
| [Du retour au thème](/fr/method/understanding-feedback/) | Besoins, ancrage, demandes, thèmes, tendances et signalements |
| [Le score RICE](/fr/method/rice/) | Comment Reach, Impact, Confiance et Effort se combinent |
| [Le plan : horizon, MoSCoW, réserve](/fr/method/plan/) | Comment le plan remplit l'horizon, la ligne du prochain sprint et les épingles |
| [Les lentilles stratégiques](/fr/method/strategy-lenses/) | Comment une lentille repondère Reach |
| [Le tri des bugs](/fr/method/bug-triage/) | Comment un bug reçoit une gravité, comment la PO la remplace, et comment une fiche de bug arrive dans Plane |
| [Les stories : INVEST, estimation, approbation](/fr/method/stories/) | Comment une story est vérifiée, estimée, modifiée et approuvée |
| [Référence de la méthode (générée)](/fr/method/reference/) | Chaque règle avec ses chiffres exacts, lus dans le code |

## Sous le capot

Le code qui applique ces règles est décrit dans [Le graphe de priorisation et le plan](/fr/core/prioritization/).
