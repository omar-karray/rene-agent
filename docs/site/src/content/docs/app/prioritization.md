---
title: "Prioritization"
description: "How to read the plan: the horizon, the lanes, the score columns, flags and the reason behind each rank."
sidebar:
  order: 100
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## What the plan is

<!-- to write: features in plan order plus the bug reserve; René ranks, code computes -->

## The horizon card

<!-- to write: sprints x points, feature capacity, reserve, next-sprint line -->

## The lanes

<!-- to write: Must / Should / Could / « Pas cet horizon », bugs -->

## The columns

<!-- to write: one row per column -->

## Flags

<!-- to write: single-account pressure, weak signal, suspicious evidence excluded -->

## Stale judgments

<!-- to write: when a judgment is older than the latest feedback -->

## Why this rank

<!-- to write: the « Pourquoi ce rang ? » panel -->

## The quadrant chart

<!-- to write: value vs effort -->

## Running the prioritization

<!-- to write: progress -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

« Priorisation » (*Prioritization*) answers one question: in what order do we build? Its subtitle says who does what:
« Le code classe les fonctionnalités (RICE, MoSCoW, valeur/effort) ; René juge l'Impact, et la taille quand le
backlog n'en donne pas. Les bugs ne sont jamais classés : le code les trie par gravité. » (*Code ranks the features
(RICE, MoSCoW, value/effort); René judges Impact, and size when the backlog gives none. Bugs are never ranked: code
triages them by severity.*)

Two tabs split the page: « Classement » (*Ranking*), the feature requests in order, and « Bugs · triage », the bugs
by severity. Each tab shows its count.

#### Who judges, who computes

René makes the judgments a PO would argue about, once per run; code turns them into a ranking, and redoes it
instantly whenever the PO changes an input.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How a ranking is made
  accDescr: Each feature request comes with its feedback. René judges each request once per run: an Impact level citing the feedback, a T-shirt size when no story is estimated, and a MoSCoW proposal. Code counts Reach and Confidence from the feedback and computes RICE, the rank and what fits in the sprint's capacity. The PO's choices, a strategy lens, a trial capacity and corrections of Impact, Effort or the MoSCoW ceiling, go straight to code, which re-ranks with no model call.
  requests[Feature requests<br/>and their feedback]
  judge[René judges once<br/>Impact, size, MoSCoW proposal]
  compute[Code computes<br/>Reach, Confidence, RICE, rank, MoSCoW]
  ranking[The ranking<br/>every score taken apart]
  choices[The PO chooses<br/>lens, capacity, corrections]
  requests --> judge --> compute --> ranking
  requests --> compute
  choices --> compute
  class requests,ranking src
  class judge,compute step
  class choices po
```

<figcaption>The model judges once; every change the PO makes is re-ranked by code, in an instant, with no model call.</figcaption>
</figure>

- **René judges**: for each request, an Impact level on a five-step grid, citing the feedback that justifies it; a
  T-shirt size when no story of the request is estimated yet; a MoSCoW proposal; and a short explanation of the rank.
- **Code computes** everything else from the feedback itself: Reach (distinct accounts, never messages), Confidence
  (three countable checks), Effort in story points, RICE, the order, and which requests fit in the sprint's capacity.
  A model never counts, sorts or does arithmetic.

#### The controls

Above the ranking:

- **« Lentille stratégique »** (*Strategy lens*): « Aucune (un compte = 1) » (*None: one account = 1*), or one of
  the strategy's lenses. A box then says what the lens changes: « Une lentille ne change qu'une chose : dans Reach,
  chaque compte qui exprime le besoin compte pour le poids de son segment. » (*A lens changes one thing only: in
  Reach, each account that expresses the need counts for its segment's weight.*) Impact, Confidence and Effort do not
  move. The weights and the objectives each lens serves are listed in the box
  ([the lenses' rule](/app/method/#strategy-lenses)).
- **« Capacité du sprint »** (*Sprint capacity*): a trial capacity, 0 to 500 points, never saved. « Elle ne change
  que MoSCoW, jamais RICE ni le rang. » (*It changes MoSCoW only, never RICE or the rank.*)
- **« Recharger le classement »** (*Reload the ranking*) reads it again.
- **« Relancer l'analyse des priorités »** (*Re-run the priority analysis*): René re-reads every request, which takes
  a few minutes. A progress panel follows the run step by step: « Chargement des demandes », « Évaluation de
  l'impact », « Proposition MoSCoW », « Calcul du classement », « Explication des rangs », « Enregistrement des
  scores » (*Loading the requests, Assessing the impact, Proposing MoSCoW, Computing the ranking, Explaining the
  ranks, Saving the scores*), with the number of model calls and the time elapsed. The PO can leave the page; the run
  goes on and the page finds it again. A run that fails or stops saves nothing: the ranking shown stays the previous
  one. A run cannot start while another one, or a feedback analysis, is going on.

Under the controls, one line dates the judgments (« Jugements du modèle : run #n, … ») and states the capacity in
use, then the violet legend: « En violet, ce que le modèle a jugé ou écrit. Le reste est calculé par le code. »

#### Three views of one ranking

The « Classement » tab shows the same ranking in three frameworks, one tab each. The order is always code's.

##### RICE

One row per request: « Rang », « Demande », « Reach », « Impact », « Confiance », « Effort », « RICE », « MoSCoW »,
« Signaux » (*Flags*), and « Pourquoi ? » (*Why?*).

- **Reach and Confidence are read-only.** Their headers say why: « Compté à partir des retours : non modifiable. Pour
  le changer, ce sont les preuves qui changent. » (*Counted from the feedback: not editable. To change it, the
  evidence changes.*)
- **Impact is a menu**, violet while it is René's level (Minimal, Faible, Moyen, Fort, Massif), neutral with a « PO »
  mark once the PO sets it.
- **Effort is a field in points.** Enter applies, Escape cancels, so a typo never re-ranks; empty then Enter clears
  the PO's value.
- **MoSCoW** shows the category code settled on; when code demoted René's proposal to fit the capacity, the proposal
  shows first, « Must → Should ».
- **Signaux** flag what deserves a second look: « Pression d'un seul compte » (*Single-account pressure*), « Retour
  suspect écarté » (*Suspicious feedback excluded*), « Signal faible » (*Weak signal*), « Sans preuve » (*No
  evidence*).
- A request matched to an existing backlog item says so under its title (« au backlog : CAD-… »), and one no theme
  carries is tagged « signal isolé » (*single signal*).

The formulas and their numbers: [RICE](/app/method/#the-rice-score), [Reach](/app/method/#reach),
[Impact](/app/method/#impact), [Confidence](/app/method/#confidence), [Effort](/app/method/#effort).

##### MoSCoW

The requests grouped by category, Must, Should, Could, Won't, each group with its cumulative budget
(« 24 / 24 points cumulés »). The rule is printed on the page: « Must ≤ 60 % de la capacité, Must + Should ≤ 80 %,
l'ensemble ≤ 100 % : les plafonds sont cumulés. » René proposes a category; code places the Musts first, then the
Shoulds, then the Coulds, each in ranking order, and demotes what does not fit. A proposal is a ceiling: code may
demote a request, never promote it. Every placement keeps its reason (« dans la capacité du sprint », « rétrogradée :
la capacité est dépassée »…). [The capacity rule](/app/method/#moscow-and-capacity).

##### Valeur / effort

A chart of value (Reach × Impact × Confidence) against effort in points, one dot per request labelled with its rank,
and the two medians as dashed lines. The four quadrants are listed under the chart for keyboards and screen readers:
« Gain rapide » (*Quick win*), « Gros pari » (*Big bet*), « Bouche-trou » (*Fill-in*), « Gouffre » (*Time sink*).
[How a request is placed](/app/method/#the-value--effort-view).

##### Requests not ranked yet

Under the ranking, « Demandes non classées » (*Unranked requests*), each with its reason: not assessed by René yet
(or its assessment failed in the last run), or no feedback from an identified customer account, so Reach has
nothing to count.

#### Correcting the ranking

The PO corrects judgments, not counts: « Vous corrigez les jugements, pas les comptages : Reach et Confiance viennent
des retours. » (*You override judgments, not counts: Reach and Confidence come from the feedback.*)

| The PO changes | Where | What happens |
|---|---|---|
| Impact level | The RICE table's menu | Code re-ranks at once |
| Effort, in points | The RICE table's field | Code re-ranks at once |
| MoSCoW ceiling | « Pourquoi ? » panel, « Plafond MoSCoW » | Code re-places MoSCoW within capacity |
| A note on why | « Pourquoi ? » panel, « Note (pourquoi cette correction) » | Kept with the correction, 500 characters at most |

Each change is saved as the PO's own value beside René's and answered with the whole new ranking: no model is
called, the table updates in place, and the rows whose rank moved are highlighted (« Rang modifié par votre dernière
action », *Rank changed by your last action*). René's explanation may then describe an older order; it says so:
« Explication écrite pour un classement précédent : le rang ou les facteurs ont changé depuis (correction ou
lentille). » « Revenir aux valeurs du modèle » (*Back to the model's values*) clears every correction of a request.

#### « Pourquoi ? »: every score taken apart

« Pourquoi ? » opens the request in the [side panel](/app/reading-a-screen/#the-side-panel), at « Pourquoi ce rang ? »
(*Why this rank?*). From top to bottom:

1. **The formula with the request's own values**: « RICE = Reach × Impact × Confiance ÷ Effort », each factor under
   its value, Impact in violet while it is René's, the result marked « calculé ».
2. **« Les facteurs »** (*The factors*):
   - Reach: how many distinct accounts, by segment, « pondéré par la lentille » (*weighted by the lens*) when a lens
     is on, and the feedback written by the sales team for an account, listed.
   - Confidence: how many feedback items over how many channels, the level, and the three checks ticked or not:
     « Volume suffisant », « Plusieurs canaux », « Retours concordants » (*Enough volume, Several channels, Consistent
     feedback*). « Plafonnée : la pression vient d'un seul compte » when one account carries the whole request.
   - Impact: the level, René's chip (or « fixé par la PO »), and René's justification in violet.
   - Effort: the points, and whether they come from an estimated story or from René's T-shirt size.
   - A feedback item set aside because it addressed instructions to an AI is named, with « le score est le même sans
     lui » (*the score is the same without it*).
3. **« Pourquoi ce rang »**: René's explanation of the rank, in violet with its run.
4. **« Les preuves »** (*The evidence*): the ids René cited for Impact and in the explanation, the feedback relayed
   by the sales team, and the feedback set aside, as « #id » chips that open each message in the same panel.
5. **« Votre correction »** (*Your override*): the MoSCoW ceiling, the note, and the reset.

On « Priorisation », the panel follows the lens and the trial capacity shown on the page, and a correction made in
the panel lights the rows it moved.

#### Bugs · triage

A bug is never ranked: RICE weighs the value of something new, a bug is something already sold that does not work.
The tab says it plainly: « Un bug n'entre jamais dans le classement : le code le trie par gravité, du plus grave au
moins grave. » (*A bug never enters the ranking: code triages it by severity, most severe first.*)

Each bug shows its severity and the facts behind it, counted in accounts, never in messages:

| Severity | Label |
|---|---|
| S1 | « Bloquant et large » (*Blocking and wide*) |
| S2 | « Bloquant ou large » (*Blocking or wide*) |
| S3 | « Ni bloquant ni large » (*Neither blocking nor wide*) |

Then how many accounts are blocked, how many are affected (enterprise accounts among them), the dates of the first
and last report, the reports of the last 14 days, and « Voir les n signalements lus » (*Show the n reports read*). Age
is shown but never changes the severity. No model is involved: [the triage rule](/app/method/#bug-triage-s1-to-s3).

A theme's bug reports become a bug request of their own only when they come from enough accounts, or when the theme
holds nothing else; otherwise they stay in the feature request, out of its RICE score, and its panel says so.
