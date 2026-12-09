---
title: "Dashboard"
description: "The dashboard (Accueil): what happened since your last visit, block by block."
sidebar:
  order: 40
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## What the dashboard shows

<!-- to write: the window since the last visit -->

## The blocks

<!-- to write: one H3 per block; what it counts, how (code, not the model), what a click opens -->

### Figures

<!-- to write: the figures block -->

### Bugs

<!-- to write: the bugs block -->

### Rising themes

<!-- to write: the rising themes block -->

### Stories

<!-- to write: the stories block -->

### Who speaks

<!-- to write: the who-speaks block -->

## Empty and quiet days

<!-- to write: what each block says when there is nothing -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Two screens open the week. The « Tableau de bord » (*Dashboard*) says what needs the PO today; « Flux » shows what
customers actually wrote and where each message led in the backlog.

#### Tableau de bord

The home screen, at `/`. Its subtitle speaks to the PO: « Ce qui a changé depuis votre dernière visite et ce qui
attend votre décision : les bugs à traiter, les thèmes en hausse, les stories à relire. » (*What has changed since
your last visit and what waits for your decision: the bugs to handle, the rising themes, the stories to review.*) No
model is called to draw this page: every number on it comes from the API as counted.

The page reads from top to bottom, from the broadest to the most precise: a few figures, then one block per kind of
object, then who is writing in.

<figure class="diagram">

```mermaid
flowchart TB
  accTitle: The layout of the Tableau de bord
  accDescr: Four figures in one strip on top. Below, two columns, the bugs to handle on the left, the rising themes and the stories to review on the right. Then who is speaking, across the page.
  figures[En chiffres<br/>4 figures, each a link]
  bugs[Bugs à traiter<br/>S1 then S2]
  rising[Thèmes en hausse]
  stories[Stories à relire]
  who[Qui parle<br/>channels and accounts]
  figures --> bugs
  figures --> rising --> stories
  bugs --> who
  stories --> who
  class figures src
  class bugs,rising,stories step
  class who src
```

<figcaption>Bugs on the left, themes and stories on the right: one kind of object per block, never mixed.</figcaption>
</figure>

##### Since your last visit

Under the subtitle, « Depuis votre dernière visite » (*Since your last visit*) with its dates. In the demo, the last
visit is fixed at 7 days before the demo's today, so the window is the same on every run.

##### The figures

One strip of four figures, each with one fact beside it, each opening its screen. A number shown in a block below is
not repeated here: the bugs have no figure, their block says how many there are.

| Figure | The number | Beside it | Opens |
|---|---|---|---|
| « Nouveaux retours » (*New feedback*) | Feedback received since the last visit | From how many accounts | « Flux » |
| « Thèmes » (*Themes*) | Themes today | How many appeared since the last visit | « Analyse » |
| « Demandes » (*Requests*) | Requests today | How many are ranked | « Demandes » |
| « Stories » | Stories drafted | How many are in Plane | « Stories » |

##### The blocks

Each block holds one kind of object and says, in its heading, its name, how many there are, and in what order they
come. « Voir tout » (*See all*) opens the screen that holds them all. Each line opens its object in the
[side panel](/app/reading-a-screen/#the-side-panel); the page stays where it is.

- **« Bugs à traiter »** (*Bugs to handle*): the bug requests in S1, then in S2; at equal severity, the one that
  touches the most accounts first. A line shows the severity, René's title, the request's key (REQ-…), how many
  reports came in since the last visit (« +6 signalements depuis votre visite »), « Nouveau » (*New*) when the bug
  was first reported since then, and the accounts that reported it. Up to twelve lines; a link says how many more
  wait in Priorisation.
- **« Thèmes en hausse »** (*Rising themes*): the themes marked « En hausse » in Analyse, the largest rise first. A
  line shows the theme's name, bars for its last 8 weeks (the last two, the 14 days that count, in amber), and the
  rise itself: « 34 contre 18 », the feedback of the last 14 days against the 14 before.
- **« Stories à relire »** (*Stories to review*): the stories René wrote that wait for the PO's approval before
  going to Plane. A line shows the story's title, its key (US-…), its INVEST verdict and its estimate in points.

An empty block says so in one line, for example « Aucun bug S1 ou S2 : rien ne bloque vos clients aujourd'hui. » (*No
S1 or S2 bug: nothing blocks your customers today.*)

How a bug gets S1 or S2, and when a theme counts as rising, are code rules with fixed thresholds:
[bug triage](/app/method/#bug-triage-s1-to-s3) and [rising themes](/app/method/#rising-themes-spike).

##### Who is speaking

**« Qui parle »** (*Who is speaking*), across the page: since the last visit, the share of new feedback by channel
beside the most active accounts, how many messages came from no known account, and how many were flagged as
instructions addressed to an AI. « Voir les n plus récents » (*See the n most recent*) opens the new messages in the
side panel; « Voir tout » opens Flux.

##### On a narrow screen

The figures fold into two columns and the blocks stack in one: bugs, rising themes, stories, then who is speaking.

#### Flux

Flux puts both ends of the chain on one screen: « Les retours clients à gauche, à mesure qu'ils arrivent, avec la
lecture de René ; le backlog Plane à droite. » (*Customer feedback on the left as it arrives, with René's reading; the
Plane backlog on the right.*) Each side answers the other.

Two quiet buttons in the header open the tools behind the page in a new tab: « Ouvrir Mailpit » (*Open Mailpit*), the
support inbox where customers' e-mails arrive, and « Ouvrir Plane » (*Open Plane*), the team's workspace with the
backlog. Their addresses come from the API (`GET /system/links`, read from `MAILPIT_PUBLIC_URL` and
`PLANE_PUBLIC_URL`); a tool with no address, such as Mailpit in production, shows no button.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How the two sides of Flux answer each other
  accDescr: Clicking a feedback item on the left opens it in the side panel and lights the backlog items it leads to on the right. Clicking a backlog item on the right keeps only the feedback behind it on the left, under a chip the PO can remove.
  feed[Customer feedback<br/>newest first]
  pick[The PO clicks<br/>a feedback item]
  lit[Its backlog items<br/>lit on the right]
  choose[The PO clicks<br/>a backlog item]
  behind[Only the feedback<br/>behind it on the left]
  backlog[Plane backlog<br/>read-only]
  feed --> pick --> lit
  backlog --> choose --> behind
  class feed src
  class backlog ext
  class pick,choose po
  class lit,behind step
```

<figcaption>Left to right: where a message led. Right to left: which messages stand behind an item.</figcaption>
</figure>

##### The feedback, on the left

Every customer message from the four channels, newest first, loaded as the PO scrolls (« Vous avez tout vu. », *You
have seen everything*, at the end). Each row shows the channel, the date, the account (or « Sans compte identifié »,
*No known account*; « relayé par l'équipe », *relayed by the team*, when Cadenza staff wrote it for a customer), an
excerpt of the text, René's reading on one quiet violet line (type, urgency out of 3, theme), and the backlog items
the message leads to. A message René has not read yet says « Pas encore lu
par René »; one that tried to instruct an AI is marked « Signalé » (*Flagged*).

The filters sit above the list:

- **« Rechercher… »** searches the text of the messages.
- **The period**: « Toute la période » (*All time*), or the last 7, 30 or 90 days.
- **The type**, as René read it: « Bug », « Demande de fonctionnalité » (*Feature request*), « Ergonomie »
  (*Usability*), « Question », « Compliment » (*Praise*), « Risque de départ » (*Churn risk*).
- **The channels**, each a toggle: « E-mail », « Ticket Intake », « Commentaire Plane », « In-app ».

« Effacer les filtres » (*Clear filters*) resets them all.

##### The backlog, on the right

The Plane backlog, read-only, the items with the most feedback behind them first. Each row shows its state (« À
faire », « Prévu », « En cours », « Livré », « Annulé »), its reference (CAD-…), its title, how many feedback items
stand behind it, and « par René » (*by René*) when the item is a story René wrote and the PO approved. ↗ opens the
item in Plane; « Relire Plane » (*Read Plane again*) refreshes the list.

Selecting an item unfolds « Demandes liées » (*Linked requests*): the requests matched to it, with how René judged the
match (« rapprochée par René · même besoin », *matched by René · same need*, or « le couvre », « en partie »…) and
the story pushed from it. The rule behind a match is in
[the method](/app/method/#matching-the-backlog).

##### Each side answers the other

- **A feedback item clicked on the left** opens in the side panel, over the backlog column, with its
  [full view](/app/reading-a-screen/#a-feedback-item). Its row stays selected and the backlog items it leads to light
  up on the right, so closing the panel shows where it led. A backlog reference inside the panel (« CAD-185 »)
  closes the panel and shows that item.
- **A backlog item clicked on the right** keeps only the feedback behind it on the left, under a chip « Derrière
  CAD-… » (*Behind CAD-…*) that removes the filter. Behind means any of four links: a request matched to the item,
  a story René pushed to it, a comment posted under it, or a message that arrived as an Intake ticket.
- **Esc** closes the panel, then clears the chosen feedback item, then the backlog filter.

##### When Plane does not answer

The feedback stays available; the right side says « Plane ne répond pas pour l'instant. Les retours restent
consultables ; le backlog reviendra dès que Plane répondra. » with a « Réessayer » (*Try again*) button, and the left
side warns that links through comments and Intake tickets are missing for now.

##### Layout

On a wide screen (1,100 px and more) the two columns fill the window and scroll on their own; a divider sets the split
(double-click restores it), and either column folds to a thin rail with `[` and `]`. Narrower, one column at a time
under two tabs, « Retours » and « Backlog Plane ».
