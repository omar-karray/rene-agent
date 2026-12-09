---
title: "Prioritization"
description: "How to read the plan: the horizon, the features and bugs blocks, the score columns, flags and the reason behind each rank."
sidebar:
  order: 100
---

« Priorisation » (Prioritization) answers one question: in what order do we build? This page is for the PO. It explains how to read the plan on `/priorisation`: the horizon card, the features and bugs blocks, every column, the flags, the reason behind each rank and the quadrant chart. Changing something (a lens, a what-if, a pin, a correction) is on [Adjusting the plan](/app/adjusting-the-plan/); the formulas are in [The RICE score](/method/rice/) and [The plan: horizon, MoSCoW, reserve](/method/plan/).

A **request** (« demande ») is a feature or a bug that one or more needs ask for. The **plan** is the ordered list of features for the **horizon**, plus the bugs in their reserve. The **horizon** is the number of sprints the plan fills.

<img src="/screens/en/light/prioritization.png" alt="The Prioritization screen: the horizon card with the next-sprint line, then the features and, under them, the bugs." class="dark:sl-hidden" loading="lazy" />
<img src="/screens/en/dark/prioritization.png" alt="The Prioritization screen: the horizon card with the next-sprint line, then the features and, under them, the bugs." class="light:sl-hidden" loading="lazy" />

## What the plan is

The plan puts every feature request in an order and says which ones fit the horizon. The « Plan » tab shows it in two blocks, one under the other: the features, in plan order, then the bugs, triaged by severity in their own reserve. A bug never enters the feature ranking.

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

The page header reads « Priorisation ». Under it a line says who judged the plan: René's provenance chip and « Évaluations : run #n, date ». Before any run it says « Aucune priorisation encore : lancez-en une pour obtenir un plan. » Two buttons sit in the header: « Recharger le plan » (read the plan again) and « Relancer la priorisation » ([Running the prioritization](#running-the-prioritization)). Two tabs, « Plan » and « Valeur / effort » (the label of the group is « Vue du plan »), switch between the plan and the [quadrant chart](#the-quadrant-chart). The legend of the whole product applies: what René judged or wrote is violet, what code computed is neutral ([Reading a screen](/app/reading-a-screen/)).

## The horizon card

Under the plan's settings, one card states the horizon in one computed sentence: « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». In the demo data the horizon is 3 sprints of 40 points: 120 points in all, of which 20 % (24 points) are kept for bugs and 96 points are the **feature capacity**. On the right the card says how much is committed: « 96 points engagés sur 96 pour les fonctionnalités ».

Under the sentence, a bar (« Capacité de l'horizon ») shows the capacity in segments, each with its points in the hover text and the legend: « Must : 53 points », « Should : 20 points », « Could : 23 points », « Libre » (free, hollow) and « Réserve bugs » (hatched). A vertical line marks the **next-sprint line** with its label, « Prochain sprint : 32 points ». The next sprint holds 32 points because a sprint of 40 points keeps 20 % for bugs.

When the PO tries another number of sprints, the card shows its own sentence with the badge « Horizon d'essai, rien n'est enregistré : l'horizon se règle dans la stratégie. » ([Trying another number of sprints](/app/adjusting-the-plan/#trying-another-number-of-sprints)).

## Features and bugs

The « Plan » tab holds two blocks at full width, one under the other. Each opens with a header that folds it: its title and a short count, « Fonctionnalités · 55 » and « Bugs · 18 · 11 S1 » in the demo data (the S1 count shows only when S1 bugs wait). Click a header, or press <kbd>Enter</kbd> on it, to fold or unfold its block. Both are open the first time; the browser remembers which are folded. While a [what-if](/app/adjusting-the-plan/) runs, the frame around the two blocks is dashed, like the simulation's banner.

The first block, « Fonctionnalités » (Features), lists the feature requests in plan order. Its hint says: « Dans l'ordre du plan : MoSCoW d'abord, RICE à l'intérieur de chaque catégorie. Le rang RICE reste en colonne. Les demandes épinglées au prochain sprint passent en tête. » Each category opens with a header row naming it and its points:

| Category | Header | Meaning |
|---|---|---|
| « Must » | « Must » and its points | Required in the horizon |
| « Should » | « Should » and its points | Important, after the Musts |
| « Could » | « Could » and its points | Desirable, after the Shoulds |
| « Pas cet horizon » | « Au-delà de la capacité de l'horizon, ou proposées en Won't : à revoir au prochain horizon. » | Does not fit the horizon, or René proposed Won't |

The category rule is cumulative: Musts take at most 60 % of the feature capacity, Musts and Shoulds together at most 80 %, all three at most 100 %; what does not fit goes to « Pas cet horizon ». A Must that does not fit is demoted, and the reason is kept ([The columns](#the-columns), [Why this rank](#why-this-rank)). In the demo data, 6 features are Must (53 points of 57.6 allowed), 3 are Should and 3 are Could, and the 43 others are « Pas cet horizon ».

A dashed line, « Ligne du prochain sprint · 32 points au-dessus », cuts the list after the last request that fits the next sprint; the requests above it carry the badge « Prochain sprint ». Code never puts a « Pas cet horizon » request above it. When requests are pinned above the line with more points than the sprint holds, the block says « 41 points épinglés pour 32 de capacité : toutes les demandes épinglées restent dans le prochain sprint. » (the numbers vary). Under the table, « Non classées » (Not ranked) lists the requests the plan cannot place yet (« Les demandes que le plan ne peut pas encore placer, et pourquoi. »), each with its reason: « Aucun retour d'un compte client identifié : Reach ne peut rien compter », « Pas encore évaluée par René : relancez la priorisation » or « L'évaluation de René a échoué deux fois au dernier passage ». When the plan is empty it says « Aucune fonctionnalité dans le plan pour l'instant. »

The second block, « Bugs », lists the bugs by severity, in the reserve: « Triés par gravité, dans la réserve. Un bug n'est jamais classé avec les fonctionnalités. » A second line says where they go: « Les bugs ne partent pas dans Plane : transmettez-les à l'équipe. » (Bugs are not sent to Plane: hand them to the team.) René triages the bugs; passing them on to the team is the PO's job. When S1 bugs wait, a banner says « 11 bugs S1 à traiter maintenant » (the number varies), and the header keeps the count, « 11 S1 », when the block is folded. Each bug shows its badge (« Bug · S1 »), its title and its facts: « bloquant », « large », the number of accounts, the accounts by segment (« TPE / PME », « ETI », « Grand compte ») and « dernier signalement le … ». With no bug, the block says « Aucun bug en triage. » [Requests](/app/requests/#bugs-and-severity) explains the severities.

## The columns

The features table has one row per request and these columns, left to right:

| Column | What it shows | Who computes it |
|---|---|---|
| « N° » | The place in the plan | Code |
| « Demande » | The title (opens the request in the [side panel](/app/side-panel/)), then badges: « Prochain sprint », « au backlog : CAD-<n> » when matched to a work item, « signal isolé » when no theme holds it, « Évaluée avant les derniers retours » for a stale judgment, and the flags | René writes the title; code the rest |
| « Rang RICE » | The rank by RICE score alone, without MoSCoW | Code |
| « RICE » | The score, to two decimals | Code |
| « Reach » | Distinct accounts that express the need (« 7 comptes »); a second line, « thème : n comptes », when the theme has more accounts than the request | Code |
| « Impact » | René's level: « Minimal », « Faible », « Moyen », « Fort » or « Massif » (violet); a small « PO » mark when the PO set it | René judges; code turns it into a number |
| « Confiance » | « faible », « moyenne » or « forte » | Code |
| « Effort » | Points, with the source tag | Code |
| « Depuis » | Movement since the previous run | Code |
| (button) « Pourquoi ? » | Opens [the explanation](#why-this-rank) | |

**The effort tag** says where the points come from: « PO » (hover: « Valeur fixée par vous »), « stories » (« Somme des points de ses stories validées ») or « René » (« Taille estimée par René », in violet). **The movement** compares the place with the previous run: « nouvelle » (new in the plan), « = » (same place), « ↑3 » (up three places) or « ↓2 » (down two places). A violet dot before a title means René proposes a change to this request and waits for the PO in the chat (« René propose un changement : voyez la conversation »). A small pin before a title is the PO's pin on the next sprint ([Pins](/app/adjusting-the-plan/#pins)). A request whose staff-written feedback was counted says « Relayé par l'équipe ».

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

The button « Pourquoi ? » on a row (named « Pourquoi cette place : … » for assistive technology) opens the request in the side panel, at « Pourquoi ce rang ? » (Why this rank?). The panel is the same from the plan, the request page and the catalogue. From top to bottom:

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

## The quadrant chart

The tab « Valeur / effort » plots every feature of the plan as a dot: value on the vertical axis (« Valeur (R × I × C) », Reach × Impact × Confidence) and effort on the horizontal axis (« Effort (points) »). Each dot is labelled with its plan position; a hover shows its title, value and effort. Two dashed lines mark the medians of value and effort over the plan, and the caption states them: « Lignes : médianes de la valeur (5) et de l'effort (5). » The lines cut the chart in four zones: high value and low effort at the top left (the cheap wins), high value and high effort at the top right (the big bets), low value and low effort at the bottom left (small fill-ins), low value and high effort at the bottom right (the costly ones). The chart is read by eye; the position is code's. A text alternative says « Graphique valeur / effort de 55 demandes, détaillé dans les listes ci-dessous. » When nothing is ranked: « Rien à placer : aucune fonctionnalité classée. » [The RICE score](/method/rice/#value--effort) explains the value and effort axes.

## Running the prioritization

The button « Relancer la priorisation » asks René to judge again. Its hover text says: « René réévalue les demandes nouvelles ou modifiées ; les autres gardent leur évaluation. Quelques minutes. » A run reads the feedback and judges only new or changed requests. A progress panel titled « Priorisation · run #n » follows six steps, each with a state (« en attente », « en cours », « terminé », « en échec », « non exécuté »):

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
- [The plan: horizon, MoSCoW, reserve](/method/plan/): the rules that fill the horizon.
- [Requests](/app/requests/): the catalogue the plan draws from.
