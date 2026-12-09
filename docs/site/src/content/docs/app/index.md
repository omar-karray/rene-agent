---
title: "René App"
description: "The six screens of René App, the header, and the loop a Product Owner follows from reading feedback to pushing a story."
sidebar:
  order: 10
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## The six screens

<!-- to write: table: screen (label quoted), URL, what you do there, page link -->

## The PO's loop

<!-- to write: read, understand, decide, write, push (after approval); Mermaid flowchart LR -->

## The header

<!-- to write: wordmark, nav, settings gear, language menu, theme menu, account menu -->

## René is in every screen

<!-- to write: the chat button, keyboard shortcut; link to the assistant section -->

## What is French, what follows the switch

<!-- to write: UI follows the switch; generated content stays French; old links that still open the right screen (one sentence, no history) -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René is the Product Owner's copilot at Cadenza, a fictional project-management SaaS. Every week Cadenza's customers
write in four places: e-mails, Intake tickets in Plane, comments under backlog items, and comments left inside the
app. René reads every one of those messages, works out what is being asked and by which accounts, ranks what to build
with RICE and MoSCoW, and drafts user stories with their acceptance criteria. The PO reads, corrects and decides:
only a story the PO has approved ever reaches the Plane backlog.

#### René proposes, the PO decides

Three kinds of work happen on every screen, and the screens keep them apart so the PO can tell who did what.

- **René reads and writes.** The reading of each feedback item, the Impact judgment, the explanation of a rank, the
  stories: text a language model wrote, shown in violet with a chip naming the model and the run
  ([Reading a screen](/app/reading-a-screen/)).
- **Code counts and computes.** Volumes, accounts, Reach, Confidence, RICE, the rank, what fits in the sprint's
  capacity, a bug's severity, every date: plain numbers, computed the same way every time, never by the model.
- **The PO decides.** The PO corrects the judgments that drive the ranking, edits a story's words, and approves or
  rejects it. Approval is the one step that writes to the backlog.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From customer feedback to the Plane backlog
  accDescr: Feedback arrives from four channels: e-mail, Intake tickets, Plane comments and in-app comments. René reads each item and turns the needs into requests. Code ranks the requests with RICE and MoSCoW from René's judgments, and the PO can correct Impact, Effort and the MoSCoW ceiling. René drafts a story for a request, checked against INVEST and estimated. The PO edits and approves it; only then is a work item created in the Plane backlog.
  channels[Customer feedback<br/>e-mail, Intake, comments, in-app]
  read[René reads each item<br/>and finds the requests]
  rank[Code ranks the requests<br/>RICE and MoSCoW]
  correct[The PO corrects<br/>Impact, Effort, MoSCoW]
  draft[René drafts a story<br/>INVEST checked, estimated]
  approve[The PO edits<br/>and approves]
  plane[Work item<br/>in the Plane backlog]
  channels --> read --> rank --> draft --> approve --> plane
  correct --> rank
  class channels src
  class read,rank,draft step
  class correct,approve po
  class plane ext
```

<figcaption>René proposes at every step; the amber steps are the PO's, and only the approval writes to Plane.</figcaption>
</figure>

#### The screens, in the order of a week

The navigation follows the same chain, left to right. Screen names stay in French here, as on screen.

| Screen | The question it answers | Page |
|---|---|---|
| « Tableau de bord » (*Dashboard*) | What needs me today? | [Dashboard and Flux](/app/dashboard/) |
| « Flux » | What are customers saying, and where did it lead? | [Dashboard and Flux](/app/dashboard/#flux) |
| « Analyse » (*Analysis*), « Demandes » (*Requests*) | What did René understand, and which requests came out of it? | Being rebuilt (see below) |
| « Priorisation » (*Prioritization*) | In what order do we build? | [Prioritization](/app/prioritization/) |
| « Stories » | What goes into the backlog, worded how? | [Stories](/app/stories/) |

**« Analyse » and « Demandes » are being rebuilt.** René's analysis is changing so that each feedback item is first
read into needs, the needs become requests, and the requests are grouped into themes. These two screens will be
documented once that work lands. What the PO can already change on a request or a theme is in
[Changing the analysis](/app/changing-the-analysis/).

Three things sit outside the chain, on every page:

- **René, the assistant**: a window that opens from a pill at the bottom left (or ⌘K / Ctrl K) and answers questions
  on the same data, with every source one click away ([René, the assistant](/assistant/)).
- **The model chip** in the top bar: which model answers right now; it opens « État du système » (*System status*).
- **The gear**, « Réglages » (*Settings*): the model and the storage in use; then the language and theme menus
  ([System status and settings](/app/settings/)).

#### A week with René

On Monday the PO opens the « Tableau de bord »: since the last visit, how many new feedback items, which themes are
rising, which bugs block customers, which stories wait for a decision. A line in « À traiter » (*To handle*) opens
the item beside the list; « Flux » shows the messages themselves and the backlog items they lead to. Mid-week, in
« Priorisation », the PO reads why each request ranks where it does, corrects an Impact or an Effort the team knows
better, and watches the ranking move at once. Then, for the requests at the top, René drafts the stories; the PO
fixes the words in « Stories » and approves. Each approved story becomes one work item in Plane, its description
naming the customer feedback behind it. Questions nobody built a screen for go to René, in the window.

#### Good to know

- **Everything is fictional.** Cadenza, its customer accounts, their feedback and the Plane project are invented
  for the demo. The demo runs on a fixed clock, so « the last 14 days » means the same days on every run.
- **French first.** The product speaks French by default; the language menu in the top bar switches the interface to
  English. What René writes (readings, explanations, stories, answers) stays in French, like the customers' data.
- **Every claim has its evidence.** Each request, score and story keeps the ids of the feedback that justify it, and
  every id opens the message it names.
- **The rules, exactly.** Every threshold and formula René applies, with a worked example computed by the code, is
  in [René's method, rule by rule](/app/method/).

For how René is built, see [Core](/core/); for the developer's view of runs and model calls, see
[Console](/console/).
