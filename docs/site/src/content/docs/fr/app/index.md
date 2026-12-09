---
title: "René App"
description: "Les six écrans de René App, l'en-tête et la boucle du Product Owner, de la lecture des retours à l'envoi d'une story."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## Les six écrans

<!-- to write: table: screen (label quoted), URL, what you do there, page link -->

## La boucle du PO

<!-- to write: read, understand, decide, write, push (after approval); Mermaid flowchart LR -->

## L'en-tête

<!-- to write: wordmark, nav, settings gear, language menu, theme menu, account menu -->

## René est dans chaque écran

<!-- to write: the chat button, keyboard shortcut; link to the assistant section -->

## Ce qui reste en français, ce qui suit le sélecteur

<!-- to write: UI follows the switch; generated content stays French; old links that still open the right screen (one sentence, no history) -->

## À lire aussi

<!-- to write: links to the neighbouring pages, one line each -->

## Texte existant (à retravailler)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René est le copilote du Product Owner de Cadenza, un SaaS fictif de gestion de projet. Chaque semaine, les clients
de Cadenza écrivent à quatre endroits : des e-mails, des tickets Intake dans Plane, des commentaires sous les éléments
du backlog et des commentaires laissés dans l'application. René lit chacun de ces messages, dégage ce qui est demandé
et par quels comptes, classe ce qu'il faut construire avec RICE et MoSCoW, et rédige les user stories avec leurs
critères d'acceptation. Le PO relit, corrige et décide : seule une story validée par le PO arrive dans le backlog
Plane.

#### René propose, le PO décide

Trois sortes de travail se font sur chaque écran, et les écrans les séparent pour que le PO sache qui a fait quoi.

- **René lit et rédige.** La lecture de chaque retour, le jugement d'Impact, l'explication d'un rang, les stories :
  du texte écrit par un modèle de langage, en violet, avec une pastille qui nomme le modèle et l'exécution
  ([Lire un écran](/fr/app/reading-a-screen/)).
- **Le code compte et calcule.** Volumes, comptes, Reach, Confiance, RICE, rang, ce qui tient dans la capacité du
  sprint, gravité d'un bug, chaque date : des nombres simples, calculés de la même façon à chaque fois, jamais par le
  modèle.
- **Le PO décide.** Le PO corrige les jugements qui font le classement, retouche les mots d'une story, la valide ou la
  rejette. La validation est la seule étape qui écrit dans le backlog.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Du retour client au backlog Plane
  accDescr: Les retours arrivent par quatre canaux : e-mail, tickets Intake, commentaires Plane et commentaires in-app. René lit chaque retour et en tire des demandes. Le code classe les demandes avec RICE et MoSCoW à partir des jugements de René, et le PO peut corriger l'Impact, l'Effort et le plafond MoSCoW. René rédige une story pour une demande, vérifiée INVEST et estimée. Le PO la retouche et la valide ; alors seulement un élément est créé dans le backlog Plane.
  channels[Retours clients<br/>e-mail, Intake, commentaires, in-app]
  read[René lit chaque retour<br/>et dégage les demandes]
  rank[Le code classe les demandes<br/>RICE et MoSCoW]
  correct[Le PO corrige<br/>Impact, Effort, MoSCoW]
  draft[René rédige une story<br/>vérifiée INVEST, estimée]
  approve[Le PO retouche<br/>et valide]
  plane[Élément<br/>du backlog Plane]
  channels --> read --> rank --> draft --> approve --> plane
  correct --> rank
  class channels src
  class read,rank,draft step
  class correct,approve po
  class plane ext
```

<figcaption>René propose à chaque étape ; les étapes ambre sont celles du PO, et seule la validation écrit dans Plane.</figcaption>
</figure>

#### Les écrans, dans l'ordre d'une semaine

La navigation suit la même chaîne, de gauche à droite.

| Écran | La question à laquelle il répond | Page |
|---|---|---|
| « Tableau de bord » | Qu'est-ce qui m'attend aujourd'hui ? | [Tableau de bord et Flux](/fr/app/dashboard/) |
| « Flux » | Que disent les clients, et où cela a-t-il mené ? | [Tableau de bord et Flux](/fr/app/dashboard/#flux) |
| « Analyse », « Demandes » | Qu'a compris René, et quelles demandes en sont sorties ? | En reconstruction (voir plus bas) |
| « Priorisation » | Dans quel ordre construire ? | [Priorisation](/fr/app/prioritization/) |
| « Stories » | Qu'est-ce qui part au backlog, et avec quels mots ? | [Stories](/fr/app/stories/) |

**« Analyse » et « Demandes » sont en reconstruction.** L'analyse de René change : chaque retour sera d'abord lu en
besoins, les besoins deviendront des demandes, et les demandes seront regroupées en thèmes. Ces deux écrans seront
documentés quand ce travail sera livré. Ce que le PO peut déjà modifier sur une demande ou un thème est dans
[Modifier l'analyse](/fr/app/changing-the-analysis/).

Trois choses sont hors de la chaîne, sur chaque page :

- **René, l'assistant** : une fenêtre qui s'ouvre depuis une pastille en bas à gauche (ou ⌘K / Ctrl K) et répond aux
  questions sur les mêmes données, chaque source à un clic ([René, l'assistant](/fr/assistant/)).
- **La pastille du modèle**, dans la barre du haut : le modèle qui répond en ce moment ; elle ouvre « État du
  système ».
- **La roue dentée**, « Réglages » : le modèle et le stockage utilisés ; puis les menus de langue et de thème
  ([État du système et réglages](/fr/app/settings/)).

#### Une semaine avec René

Le lundi, le PO ouvre le « Tableau de bord » : depuis la dernière visite, combien de nouveaux retours, quels thèmes
montent, quels bugs bloquent des clients, quelles stories attendent une décision. Une ligne de « À traiter » ouvre
l'élément à côté de la liste ; « Flux » montre les messages eux-mêmes et les éléments du backlog auxquels ils mènent.
En milieu de semaine, dans « Priorisation », le PO lit pourquoi chaque demande est à son rang, corrige un Impact ou un
Effort que l'équipe connaît mieux, et voit le classement bouger aussitôt. Puis, pour les demandes en tête, René rédige
les stories ; le PO corrige les mots dans « Stories » et valide. Chaque story validée devient un élément de travail
dans Plane, dont la description nomme les retours clients qui la justifient. Les questions pour lesquelles personne
n'a construit d'écran vont à René, dans la fenêtre.

#### Bon à savoir

- **Tout est fictif.** Cadenza, ses comptes clients, leurs retours et le projet Plane sont inventés pour la démo. La
  démo tourne sur une horloge fixe : « les 14 derniers jours » désignent les mêmes jours à chaque exécution.
- **Le français d'abord.** Le produit parle français par défaut ; le menu de langue de la barre du haut passe
  l'interface en anglais. Ce que René écrit (lectures, explications, stories, réponses) reste en français, comme les
  données des clients.
- **Chaque affirmation a ses preuves.** Chaque demande, chaque score et chaque story gardent les identifiants des
  retours qui les justifient, et chaque identifiant ouvre le message qu'il désigne.
- **Les règles, exactement.** Chaque seuil et chaque formule que René applique, avec un exemple calculé par le code,
  sont dans [La méthode de René, règle par règle](/fr/app/method/).

Pour la construction de René, voir [Core](/fr/core/) ; pour la vue du développeur sur les exécutions et les appels au
modèle, voir [Console](/fr/console/).
