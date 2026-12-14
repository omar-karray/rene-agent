---
title: "Prioritization"
description: "How to read the plan: the toolbar, the capacity head, the table and the cards, the features and bugs views, the score columns, flags and the reason behind each rank."
sidebar:
  order: 100
---

« Priorisation » (Prioritization) answers one question: in what order do we build? This page is for the PO. It explains how to read the plan on `/priorisation`: the toolbar, the capacity head, the table and the cards, the features and bugs views, every column, the flags and the reason behind each rank. Changing something (a lens, a what-if, a pin, a correction) is on [Adjusting the plan](/app/adjusting-the-plan/); the formulas are in [The RICE score](/method/rice/) and [The plan: horizon, MoSCoW, reserve](/method/plan/).

A **request** (« demande ») is a feature or a bug that one or more needs ask for. The **plan** is the ordered list of features for the **horizon**, plus the bugs in their reserve. The **horizon** is the number of sprints the plan fills.

<img src="/screens/en/light/prioritization.png" alt="The Prioritization screen: the horizon card with the next-sprint line, then the features and, under them, the bugs." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/prioritization.png" alt="The Prioritization screen: the horizon card with the next-sprint line, then the features and, under them, the bugs." class="light:sl-hidden" loading="lazy" />

## What the plan is

The plan puts every feature request in an order and says which ones fit the horizon. One frame holds it in three views: the features, in plan order, the bugs, triaged by severity in their own reserve, and the requests the plan cannot place yet. A bug never enters the feature ranking.

René and code share the work. René judges what a PO would argue about, once per run: an **Impact** level for each feature, a T-shirt size when no story estimates it, and a MoSCoW proposal. Code computes everything else from the feedback itself: **Reach** (distinct accounts, never messages), **Confidence**, **Effort** in points, **RICE** (Reach × Impact × Confidence ÷ Effort), the order, and what fits the capacity. A model never counts, sorts or does arithmetic, so the same inputs always give the same plan. When the PO changes an input, code recomputes the plan with no model call.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How the plan is made
  accDescr: René's judgments of Impact, size and MoSCoW ceiling feed the computation. Code computes the RICE score of each feature, places it in a MoSCoW category within the capacity, orders the plan with MoSCoW first and RICE inside each category, fills the horizon, and draws the next-sprint line.
  judge[René's judgments<br/>Impact, size, MoSCoW ceiling]
  rice[Compute RICE]
  moscow[Place in a MoSCoW category]
  order[Order the plan]
  fill[Fill the horizon]
  line[Draw the next-sprint line]
  judge --> rice --> moscow --> order --> fill --> line
  class judge src
  class rice,moscow,order,fill,line step
```

<figcaption>René's judgments are inputs; every step after them is computed by code.</figcaption>
</figure>

## The toolbar

The page header reads « Priorisation ». Under it, one toolbar line holds the plan's settings on the left and the run on the right (on a narrow window the run takes a second line).

- **« Lentille stratégique »** (Strategic lens, labelled « Lentille » beside the menu): « Aucune (un compte = 1) » or one of the strategy's lenses, which weights Reach by customer segment. [Adjusting the plan](/app/adjusting-the-plan/) explains it.
- **« Horizon »**: the number of sprints the plan fills. The first choice is the strategy's own, marked « (réglage) »; any other number is a trial that is never saved.
- **« ? »** (« Comment le plan se lit »): a pop-over that says, in one sentence each, what the lens, the horizon and the next-sprint line change, then what the features and the bugs views hold.
- **The run's status.** At rest: René's provenance chip, the day of the last run and, when some requests were judged before the latest feedback, a count such as « 13 à revoir ». That count is a filter: it keeps only those requests (« N'afficher que les demandes à revoir »), and a second click brings back the whole plan (« Afficher tout le plan »). Its hover text reads « Évaluations : RUN-<n>, date ». Before any run it says « Aucune priorisation encore ». While a run works, René's mark moves, the current step is named in violet with its progress (« 3 / 6 ») and the elapsed time. When it ends it says « Classement mis à jour » with the run's key, or « Échec : le plan d'avant reste en place ». « Détails » opens the progress panel ([Running the prioritization](#running-the-prioritization)).
- **« Relancer la priorisation »**: asks René to judge again.

The legend of the whole product applies: what René judged or wrote is violet, what code computed is neutral, what the PO set carries the PO's mark ([Reading a screen](/app/reading-a-screen/), [Your edits and René's](/app/your-edits/)). When the plan is empty before the first run, the frame says so and offers the run button.

## The capacity head

The first line of the plan's frame states the horizon in one computed sentence: « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». In the demo data the horizon is 3 sprints of 40 points: 120 points in all, of which 20 % (24 points) are kept for bugs and 96 points are the **feature capacity**. On the right the head says how much is committed: « 96 points engagés sur 96 pour les fonctionnalités » (shortened to « 96 / 96 engagés » on a narrower table, and left out on a very narrow one).

Under the sentence, a bar (« Capacité de l'horizon ») shows the capacity in segments, each with its points in the hover text and the legend: « Must : 53 points », « Should : 20 points », « Could : 23 points », « Libre » (free, hollow) and « Réserve bugs » (hatched). A vertical line marks the **next-sprint line** with its label, « Prochain sprint : 32 points ». The next sprint holds 32 points because a sprint of 40 points keeps 20 % for bugs.

When the PO tries another number of sprints, or runs a what-if, the head is drawn again from the trial plan with the sentence « Horizon d'essai : … » and a dashed outline, and nothing is saved ([Adjusting the plan](/app/adjusting-the-plan/#trying-another-number-of-sprints)).

## Features and bugs

The plan sits in one frame that fills the height under the toolbar and scrolls inside, its head staying in view. Under the capacity head, a **view bar** (« Vue du plan ») switches between three views, each with its count: « Fonctionnalités », « Bugs » (with its S1 count when S1 bugs wait, for example « Bugs · 18 · 11 S1 ») and « Non classées ». On the right of the bar, the sort is stated, « Triées par le plan : MoSCoW, puis RICE », and a switch « Affichage du plan » chooses the body: « Tableau » (Table, the default) or « Cartes » (Cards). The browser remembers that choice. Changing the view or the body keeps an open side panel and a running what-if. While a [what-if](/app/adjusting-the-plan/) runs, the frame is dashed, like the simulation's banner.

### The table

The « Fonctionnalités » view lists the feature requests in plan order. Its hint says: « Dans l'ordre du plan : MoSCoW d'abord, RICE à l'intérieur de chaque catégorie. Le rang RICE reste en colonne. Les demandes épinglées au prochain sprint passent en tête. » Each category opens with a header row naming it, its points and its budget:

| Category | Header | Meaning |
|---|---|---|
| « Must » | « Must » and its points | Required in the horizon |
| « Should » | « Should » and its points | Important, after the Musts |
| « Could » | « Could » and its points | Desirable, after the Shoulds |
| « Pas cet horizon » | « Au-delà de la capacité de l'horizon, ou proposées en Won't : à revoir au prochain horizon. » | Does not fit the horizon, or René proposed Won't |

« Pas cet horizon » and « Non classées » are folded groups: a click on their header (« Afficher » / « Replier ») opens or folds them, and the browser remembers which are folded. The category rule is cumulative: Musts take at most 60 % of the feature capacity, Musts and Shoulds together at most 80 %, all three at most 100 %; what does not fit goes to « Pas cet horizon ». A Must that does not fit is demoted, and the reason is kept ([The columns](#the-columns), [Why this rank](#why-this-rank)). In the demo data, 6 features are Must (53 points of 57.6 allowed), 3 are Should and 3 are Could, and the 43 others are « Pas cet horizon ».

A dashed line, « Ligne du prochain sprint · 32 points au-dessus », cuts the list after the last request that fits the next sprint; the requests above it carry the badge « Prochain sprint ». Code never puts a « Pas cet horizon » request above it. When requests are pinned above the line with more points than the sprint holds, the frame says « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (the numbers vary).

On hover or keyboard focus, a row shows two actions: « Pourquoi ce rang ? » (opens [the explanation](#why-this-rank)) and « Demander à René » (writes « Pourquoi … est 1re ? » in René's chat, to send). A violet dot before a title means René has a change waiting for the PO in the chat: « René propose : … », with « La carte attend dans la conversation. » and « Ouvrir la carte ». While an analysis or a prioritization works, the Impact cell of a request René judges shows his step ([René at work](/app/rene-at-work/)).

The table never scrolls sideways: it drops columns as it gets narrower (see [The columns](#the-columns)).

### The cards

« Cartes » shows the same plan as three columns along time, each card being a request in the same words as a table row (its place, key, RICE, title, then its parts such as « 3 comptes · Massif · forte · 5 pts stories », then its MoSCoW tag, backlog item, stories and movement):

- **« Prochain sprint »**: what is above code's line, with the sprint's capacity in its head (« capacité 32 points »).
- **« Ensuite »**: the rest of the horizon, in plan order (« sprints 2 et 3 » in the demo data): Must, then Should, then Could.
- **« Pas cet horizon »**: beyond the capacity, or proposed as Won't; the column folds, and its cards are compact.

At the foot of the first two columns, a band reads « Réserve bugs · 20 % par sprint » (the share is the strategy's); in « Prochain sprint » it also says « 11 S1 à traiter maintenant » (the number varies) and « Voir les bugs » opens the bugs view.

The rank is code's, so a card cannot be sorted by hand. **A card dragged to another column** opens the what-if with the one change that column means, and nothing is saved: on « Prochain sprint », the pin; from it to « Ensuite », the pin removed; on « Pas cet horizon », the Won't ceiling; from it back to « Ensuite », René's own ceiling. A note over the column says what the drop proposes (« Déposer : proposer « Mettre dans le prochain sprint » »). The card moves where code's preview puts it and leaves a ghost, « REQ-<n> était ici · n° 4 », until the PO applies or abandons the simulation ([Adjusting the plan](/app/adjusting-the-plan/)). A card dropped in its own column springs back with « Le rang est calculé par le code : déposez la carte dans une autre colonne pour proposer un changement. » A drop that changes nothing says « Ce dépôt ne changerait rien au plan : la carte revient à sa place. » With the keyboard: <kbd>Space</kbd> picks a card up, the left and right arrows carry it from column to column, <kbd>Space</kbd> or <kbd>Enter</kbd> drops it and <kbd>Esc</kbd> puts it back; <kbd>Enter</kbd> on a card at rest opens its request.

### Bugs

The « Bugs » view lists the bugs by severity, in the reserve: « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. » A banner counts the S1 bugs, « 11 bugs S1 à traiter maintenant » (the number varies). No line cuts the list, since bugs carry no points. In the table, the columns are « Gravité » (the badge; the PO's own severity carries a person mark), the key, the title, « Comptes » (accounts), « Dernier » (the last report), « Statut » (« à trier », « à corriger » or « ne sera pas corrigé ») and « Fiche » (where the bug sheet stands). On hover, « Rédiger la fiche » writes « Rédige la fiche du bug REQ-<n>. » in René's chat, to send, and « Demander à René » asks a question about the row. A folded group, « Sortis de la voie » (« corrigés dans Plane, ou « ne sera pas corrigé » »), holds the bugs that left the reserve. In the cards body, the bugs are cards in three columns, S1, S2 and S3 (« À traiter maintenant, quoi que tienne la réserve. », « Dans la réserve, par comptes touchés. », « Dans la réserve, après les S2. »); they cannot be dragged. With no bug, the view says « Aucun bug en triage. » The sheet, its journey to Plane and the PO's decisions are in [Bugs and bug sheets](/app/bugs/); [Requests](/app/requests/#bugs-and-severity) explains the severities.

### Not ranked

« Non classées » lists the requests the plan cannot place yet (« Les demandes que le plan ne peut pas encore placer, et pourquoi. »), each with its reason: « Aucun retour d'un compte client identifié : Reach ne peut rien compter », « Pas encore évaluée par René : relancez la priorisation » or « L'évaluation de René a échoué deux fois au dernier passage ». This view is a table in both bodies. When the plan is empty it says « Aucune fonctionnalité dans le plan pour l'instant. » When the plan cannot be loaded, the frame says « Le plan n'a pas pu être chargé. » with « Rien n'est perdu : le dernier plan reste enregistré. » and « Réessayer ».

## The columns

The features table has one row per request and these columns, left to right. At full width every column shows; under about 980 px of table, « Rang RICE » and « Confiance » leave, and under about 760 px only the place, the request, « RICE », « Effort » and « Depuis » stay (what the request panel shows anyway is one click away).

| Column | What it shows | Who computes it |
|---|---|---|
| « N° » | The place in the plan | Code |
| (key) | The request's key, with no header | Code |
| « Demande » | The title (opens the request in the [side panel](/app/side-panel/)), then badges: « Prochain sprint », « au backlog : CAD-<n> » when matched to a work item, « signal isolé » when no theme holds it, « Évaluée avant les derniers retours » for a stale judgment, and the flags | René writes the title; code the rest |
| « Rang RICE » | The rank by RICE score alone, without MoSCoW | Code |
| « RICE » | The score, to two decimals | Code |
| « Reach » | Distinct accounts that express the need (« 7 comptes »); a second line, « thème : n comptes », when the theme has more accounts than the request | Code |
| « Impact » | René's level: « Minimal », « Faible », « Moyen », « Fort » or « Massif » (violet); a small « PO » mark when the PO set it (« fixé par la PO ») | René judges; code turns it into a number |
| « Confiance » | « faible », « moyenne » or « forte » | Code |
| « Effort » | Points, with the source tag | Code |
| « Backlog » | The matched or created work item in Plane | Code |
| « Stories » | The request's stories | Code |
| « Depuis » | Movement since the previous run | Code |

The title and the Impact cells carry René's mark in their header, since he writes the first and judges the second. **The effort tag** says where the points come from: « PO » (hover: « Valeur fixée par vous »), « stories » (« Somme des points de ses stories validées ») or « René » (« Taille estimée par René », in violet). **The movement** compares the place with the previous run: « nouvelle » (new in the plan), « = » (same place), « ↑3 » (up three places) or « ↓2 » (down two places). A violet dot before a title means René proposes a change to this request and waits for the PO in the chat (« René propose un changement : voyez la conversation »). A small pin before a title is the PO's pin on the next sprint ([Pins](/app/adjusting-the-plan/#pins)). A request whose staff-written feedback was counted says « Relayé par l'équipe ».

In the demo data the first request, « Journaliser et exporter les actions des administrateurs », is n° 1 with RICE rank 8: it is a Must, Reach 7 accounts, Impact « Massif » (3), Confiance « forte » (1.0) and effort 8 points from René's size L, so its RICE is 7 × 3 × 1.0 ÷ 8, about 2.6. The second, « Mettre en œuvre l'authentification unique via SAML », has Reach 6, the same Impact and Confiance, and an effort of 8 points taken from its story. The third, « Garantir l'hébergement des données dans l'Union européenne », has an effort of 13 points from René's size XL.

## Flags

A flag marks a request that deserves a second look. Code sets it from the evidence; it never changes the order by itself.

| Flag | Meaning |
|---|---|
| « Pression d'un seul compte » (single-account pressure) | One account carries the whole request; the Confidence is capped and René's MoSCoW proposal cannot be above Could |
| « Signal faible » (weak signal) | Little evidence; the same cap applies |
| « Retour suspect écarté » (suspicious feedback excluded) | A feedback addressed instructions to an AI and was set aside; the score is the same without it |
| « Sans preuve » (no evidence) | No analysed feedback supports the request |
| « Relayé par l'équipe » (relayed by the team) | Some feedback was written by Cadenza staff on behalf of the account |

The capped confidence reads « Plafonnée : la pression vient d'un seul compte ». A MoSCoW ceiling lowered by a weak signal reads « abaissé : signal faible (un seul compte ou peu de preuves) ». In the demo data, the first request carries « Retour suspect écarté »: one feedback that contained instructions to an AI was set aside, and the explanation names it.

## Stale judgments

René judges a request once per run. When feedback arrives after the judgment, the request shows the badge « Évaluée avant les derniers retours », and the header counts how many: « 1 évaluation antérieure aux derniers retours ». New requests René has not judged yet are counted as « n nouvelles demandes non évaluées ». Counts, scores and ranks always follow the latest feedback; only René's judgments (Impact, size, MoSCoW proposal) wait for the next run. The explanation panel says it too: « Évaluée avant les derniers retours de cette demande : relancez la priorisation pour la réévaluer. » The explanation René wrote can also be stale: « Écrite pour un plan précédent ; depuis, ont changé : … » followed by the facts that changed (« les besoins », « les comptes », « le Reach », « la confiance », « le RICE », « le rang RICE », « la place dans le plan », « la catégorie », « la lentille », « l'horizon »).

## Why this rank

The action « Pourquoi ce rang ? » of a row or a card (named « Pourquoi cette place : … » for assistive technology) opens the request in the side panel, at « Pourquoi ce rang ? » (Why this rank?). The panel is the same from the plan, the request page and the catalogue. From top to bottom:

1. **The place**: « n° 2 sur 55 », « rang RICE 11 », the category badge, « Prochain sprint » if it fits, the movement, then the formula with the request's own values, « RICE = Reach × Impact × Confiance ÷ Effort », each factor under its value, Impact in violet while it is René's, the result marked « calculé ». The flags and the stale warning follow, then the pin control ([Pins](/app/adjusting-the-plan/#pins)).
2. **« Pourquoi ce rang ? »**: **« L'explication de René »**, in violet with its provenance chip and the cited feedback; or, when none is written, « René n'a pas encore expliqué cette place : les explications sont écrites pour les demandes de l'horizon, et à la demande pour les autres. » with the button « Expliquer » ([Asking for an explanation](/app/adjusting-the-plan/#asking-for-an-explanation)). Under it, the detail code wrote, titled « Le détail, calculé par le code », in blocks (an empty block is left out): « Ce qui fixe sa place », « Ce qui la porte », « Ce qui la freine » and « Ce qui la ferait monter » (marked « hypothèses, pas des faits »).
3. **« Les facteurs »**:
   - Reach: « 7 comptes distincts », « pondéré par la lentille » when a lens is on, the accounts by segment, the theme (« Thème « … » : n comptes en tout »), the request's siblings (« Ses autres demandes : »), and the feedback written by staff.
   - Confiance: « n comptes sur n canaux », its level and value, and four checks, ticked or not: « Assez de comptes », « Plusieurs canaux », « Retours concordants » and « Besoin confirmé par la documentation ».
   - Impact: the level, René's chip (or « PO »), the objective it serves (« sert O1 ») and René's justification in violet, with the feedback cited.
   - Effort: the points and their source: « fixé par vous », « somme de ses stories validées » (with the stories listed) or « taille estimée par René · taille L ».
   - A feedback set aside is named: « … écarté : instructions adressées à l'IA ; le score est le même sans lui. »
4. **« Plafond MoSCoW »**: « Placée en Must · dans la capacité », with René's proposal (« proposé par René : Must »), the cap if one applied, and the PO's own ceiling (« votre plafond : … »). The reasons for a placement are « dans la capacité », « rétrogradée : sa catégorie est pleine », « au-delà de la capacité de l'horizon » and « proposée en Won't ». When René could not propose a category: « René n'a pas pu proposer de catégorie : le plafond est Must. »
5. **« Simuler »** and **« Votre correction »**: the what-if fields and the PO's current correction ([Adjusting the plan](/app/adjusting-the-plan/)).

For a bug, the panel says « Bug S1, dans la réserve : trié par gravité, jamais classé avec les fonctionnalités. » and a request outside the plan says « Pas dans le plan. »

<!-- screen: app-why-panel.png -->

## Running the prioritization

The button « Relancer la priorisation » asks René to judge again; « Détails » in the status opens the progress panel while it runs. Its hover text says: « René réévalue les demandes nouvelles ou modifiées ; les autres gardent leur évaluation. Quelques minutes. » A run reads the feedback and judges only new or changed requests. A progress panel titled « Priorisation · RUN-<n> » follows six steps, each with a state (« en attente », « en cours », « terminé », « en échec », « non exécuté »):

1. « Chargement des demandes » (loading the requests)
2. « Évaluation de l'impact » (judging the Impact)
3. « Proposition MoSCoW » (proposing the MoSCoW ceiling)
4. « Calcul du plan » (computing the plan)
5. « Explication des places » (explaining the places)
6. « Enregistrement des évaluations » (saving the judgments)

The panel shows the number of model calls (with those that failed), « Temps écoulé : … » and, for a failed step, « Erreur : » with the technical detail. It says « René évalue les demandes nouvelles ou modifiées, une à la fois. Vous pouvez quitter la page : la priorisation continue, et la page la retrouve à votre retour. » The PO can leave the page; the run goes on and the page finds it again. When it ends, the plan reloads and the panel says one of:

- « Terminé : le plan ci-dessous est celui de ce run. » followed by « n demandes évaluées, n évaluations reprises » (and the number that failed);
- « La priorisation a échoué : le plan ci-dessous est toujours celui d'avant. »;
- « Le modèle ne répond plus : la priorisation s'est arrêtée avant la fin. Ce qui a été évalué est enregistré. »;
- « Le suivi en direct de ce run n'est plus disponible. Rechargez le plan dans quelques minutes. ».

A run cannot start while another prioritization or an analysis is going on: the screen says « Une priorisation ou une analyse est déjà en cours : attendez qu'elle se termine. », « Une priorisation était déjà en cours : voici où elle en est. » or « L'analyse des retours est en cours : relancez la priorisation quand elle sera terminée. » Errors the API returns appear as an inline note; the common wording is in [Reading a screen](/app/reading-a-screen/#errors-and-empty-states).

## Related

- [Adjusting the plan](/app/adjusting-the-plan/): lens, sprints, what-if, pins, corrections.
- [The RICE score](/method/rice/): Reach, Impact, Confidence, Effort and value / effort.
- [Bugs and bug sheets](/app/bugs/): the « Bugs » view, severity, status and the sheet.
- [René at work](/app/rene-at-work/): the live Impact cells while René judges.
- [The plan: horizon, MoSCoW, reserve](/method/plan/): the rules that fill the horizon.
- [Requests](/app/requests/): the catalogue the plan draws from.
