---
title: "Réinitialiser l'analyse"
description: "Ce que la réinitialisation de l'analyse efface et conserve, et ce qu'il faut lancer ensuite."
sidebar:
  order: 70
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user) -->

## Ce qu'une réinitialisation efface

<!-- to write: list -->

## Ce qu'elle conserve

<!-- to write: the PO's decisions -->

## Oublier aussi les décisions du PO

<!-- to write: the option -->

## Ensuite : l'analyse, puis la priorisation

<!-- to write: order -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Les retours sont l'entrée fixe de René. Tout ce que René en dérive (lectures, demandes, thèmes, scores, stories) est
jetable, et reconstruit chaque fois qu'on essaie un modèle ou un prompt. Deux parties de la page Runs servent cette
boucle : **« Reset analysis »** dans le lanceur, et **« Compared with the previous run »** juste en dessous.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: La boucle pour essayer un modèle ou un prompt
  accDescr: Les retours ne bougent pas. Reset analysis efface ce que René a dérivé, depuis le regroupement ou depuis la lecture. L'analyse puis la priorisation le reconstruisent. La page Runs compare chacune avec son passage précédent, par le code. L'opérateur change le modèle ou un prompt, puis efface de nouveau.
  feedback[Retours<br/>l'entrée fixe]
  reset[Reset analysis<br/>depuis le regroupement ou la lecture]
  analysis[Analyse]
  prioritize[Priorisation]
  compare[Comparaison avec<br/>le passage précédent]
  tune[Changer le modèle<br/>ou un prompt]
  feedback --> reset --> analysis --> prioritize --> compare --> tune --> reset
  class feedback src
  class reset,analysis,prioritize,compare step
  class tune po
```

<figcaption>Le jeu de données ne bouge jamais ; seul ce que René en dérive est reconstruit et comparé.</figcaption>
</figure>

#### « Reset analysis »

Un clic sur l'action ouvre une fenêtre de confirmation. Elle propose deux portées :

| | « From grouping » (par défaut) | « From reading » |
|---|---|---|
| Efface | Les work items de René dans Plane, les scores (corrections du PO comprises, sauf sur une demande gardée par le PO), les stories, les preuves, les liens des besoins vers les demandes, les demandes, les liens entre retours et thèmes, les thèmes (sauf ce que le PO a façonné) | La même chose, plus les lectures : les besoins trouvés dans chaque retour, les colonnes que la lecture a écrites, et les vecteurs |
| La prochaine analyse | Regroupe de nouveau les lectures gardées : aucun appel de lecture | Relit chaque retour : un appel au modèle par retour |

Les vecteurs partent avec les lectures parce qu'un vecteur est calculé à partir de ce que la lecture a trouvé : un
vecteur sans sa lecture serait périmé. **Toujours gardés :** les retours, les comptes clients, l'historique des
passages et leurs appels au modèle, et les fils de discussion du chat.

- **Les décisions du PO sont gardées.** Ce que le PO a façonné sur les pages des demandes et des thèmes (renommé,
  fusionné, déplacé, placé, « Pas une demande ») reste, avec les lectures derrière et sa priorité sur ces demandes,
  sauf si la case « Also forget the PO's decisions » est cochée. Voir [Modifier l'analyse](/fr/app/changing-the-analysis/).
- **Un aperçu chiffré.** La fenêtre compte ce que la portée choisie effacerait et garderait, maintenant, sans rien
  changer (`GET /console/reset`), et dit ce que coûtera la prochaine analyse. L'effacement ne part que du bouton de la
  fenêtre.
- **Plane d'abord, et seulement les éléments de René.** Il supprime les work items marqués de la source externe de
  René (les stories que le PO a approuvées et que René a poussées), jamais le backlog, les tickets d'intake ni les
  commentaires. Si Plane est illisible, la fenêtre le dit et l'effacement s'arrête là, avant la base de données : un
  passage qui laisserait les stories de René dans le backlog y rattacherait les nouvelles demandes. La partie base de
  données tient en une transaction.
- **Jamais pendant un passage.** L'API refuse un effacement tant qu'un passage tourne (`409`), et refuse l'analyse et
  la priorisation pendant un effacement. L'effacement est lui-même un passage, dans l'historique avec ses comptes.
- **Le même code en ligne de commande** : `make reanalyze` affiche le même aperçu et demande une confirmation tapée.
  Il refuse tant qu'un passage tient son verrou, quel que soit le processus qui le fait tourner (voir
  [Passages](/fr/console/runs/#passages-vivants-passages-interrompus)).

**Pourquoi un opérateur peut écrire dans Plane ici.** René n'écrit jamais dans Plane sans l'accord du PO. Cet
effacement n'est pas René qui écrit dans le backlog : il n'est accessible que depuis la console et `make`, jamais
depuis les graphes de René, son chat ou les écrans du produit, et il est confirmé chaque fois face à un aperçu
([ADR-049](/fr/core/)). Code : `api/app/console/reset.py`, les portées dans `api/app/domain/reset.py`.

#### « Compared with the previous run »

À la fin de chaque passage d'analyse et de priorisation, le code range un court **bilan** dans les statistiques du
passage. La console montre le dernier passage de chacun face au précédent (`GET /console/runs/comparison`), chaque
nombre et chaque écart calculés par le code (`api/app/domain/run_outcome.py`) :

- **Analyse** : les thèmes, les demandes par type, les demandes de bug par gravité, les retours lus, les retours lus
  mais dans aucun thème.
- **Priorisation** : les candidates, classées, non notées, mises de côté (les demandes de bug, que le RICE ne classe
  pas) ; puis le top dix du passage (le classement de René, avant toute correction du PO), chacune avec son rang, son
  mouvement (« ↑2 », « entered », « left ») et son score RICE avant et après ; un avertissement si les deux passages
  ont utilisé des lentilles stratégiques différentes.
- **Les deux** : ce que le passage a coûté : appels au modèle, relances, éléments encore en échec après leur
  relance, secondes.

Le classement est apparié par **le texte du titre**, parce que les identifiants changent d'un effacement à l'autre :
une demande reconstruite est une nouvelle ligne. Un titre que René écrit autrement se lit donc comme une demande qui
sort et une autre qui entre ; la console le dit à côté de la liste. Un passage sans bilan (plus ancien que la
comparaison, en échec, ou arrêté avant le classement) est signalé comme tel, et rien n'est comparé.
