---
title: Dashboard and Flux
description: "« Tableau de bord », what needs the PO today, counted by code; « Flux », every customer message beside the Plane backlog, each side answering the other."
sidebar:
  order: 10
---

Two screens open the week. The « Tableau de bord » (*Dashboard*) says what needs the PO today; « Flux » shows what
customers actually wrote and where each message led in the backlog.

## Tableau de bord

The home screen, at `/`. Its subtitle speaks to the PO: « Ce qui a changé depuis votre dernière visite, et ce qui
vous attend en premier. » (*What has changed since your last visit, and what needs you first.*) No model is called to
draw this page: every number on it comes from the API as counted.

### Since your last visit

Under the subtitle, « Depuis votre dernière visite » (*Since your last visit*) with its dates. In the demo, the last
visit is fixed at 7 days before the demo clock, so the window is the same on every run.

The weekly digest, the same summary by e-mail, has no button on this page: the API still sends it
(`POST /digest/send`).

### Today's figures

Five tiles, one number each and one line under it; each opens its screen.

| Tile | The number | The line under it | Opens |
|---|---|---|---|
| « Nouveaux retours » (*New feedback*) | Feedback received since the last visit | From how many accounts | « Flux » |
| « Thèmes » (*Themes*) | Themes today | How many are rising | « Analyse » |
| « Bugs » | Bug requests in triage | How many block customers | The bugs' triage in « Priorisation » |
| « Demandes » (*Requests*) | Requests today | How many are ranked | « Demandes » |
| « Stories » | Stories drafted | How many wait for review | « Stories » |

### À traiter

« À traiter » (*To handle*) is the PO's to-do list, in an order code fixes: « Les bugs S1, les thèmes en hausse, les
stories à relire, puis les bugs S2 » (*S1 bugs, rising themes, stories to review, then S2 bugs*). The first three
groups are always shown whole; S2 bugs fill the list up to six lines, and a link says how many more there are. Each
line opens its object in the [side panel](/app/reading-a-screen/#the-side-panel): a bug its request, a rising theme
its theme, a story its story. An empty list says so: « Rien à traiter : aucun bug S1 ou S2, aucun thème en hausse,
aucune story à relire. »

How a bug gets S1 or S2, and when a theme counts as rising, are code rules with fixed thresholds:
[bug triage](/app/method/#bug-triage-s1-to-s3) and [rising themes](/app/method/#rising-themes-spike).

### What is rising, who is speaking

- **« Ce qui monte »** (*What is rising*): the five themes whose feedback grew most over the last 14 days against
  the 14 before, the largest rise first, each with bars for its last 8 weeks. A click opens the theme in the panel.
- **« Qui parle »** (*Who is speaking*): since the last visit, the share of new feedback by channel, the most active
  accounts, how many messages came from no known account, and how many were flagged as instructions addressed to an
  AI. « Voir les n retours » (*See the n feedback items*) opens the new messages in the side panel.

At the bottom, one quiet line tells where René stands: the last analysis run, the last prioritization run (each a
link), and the model answering now.

## Flux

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

### The feedback, on the left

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

### The backlog, on the right

The Plane backlog, read-only, the items with the most feedback behind them first. Each row shows its state (« À
faire », « Prévu », « En cours », « Livré », « Annulé »), its reference (CAD-…), its title, how many feedback items
stand behind it, and « par René » (*by René*) when the item is a story René wrote and the PO approved. ↗ opens the
item in Plane; « Relire Plane » (*Read Plane again*) refreshes the list.

Selecting an item unfolds « Demandes liées » (*Linked requests*): the requests matched to it, with how René judged the
match (« rapprochée par René · même besoin », *matched by René · same need*, or « le couvre », « en partie »…) and
the story pushed from it. The rule behind a match is in
[the method](/app/method/#matching-the-backlog).

### Each side answers the other

- **A feedback item clicked on the left** opens in the side panel, over the backlog column, with its
  [full view](/app/reading-a-screen/#a-feedback-item). Its row stays selected and the backlog items it leads to light
  up on the right, so closing the panel shows where it led. A backlog reference inside the panel (« CAD-185 »)
  closes the panel and shows that item.
- **A backlog item clicked on the right** keeps only the feedback behind it on the left, under a chip « Derrière
  CAD-… » (*Behind CAD-…*) that removes the filter. Behind means any of four links: a request matched to the item,
  a story René pushed to it, a comment posted under it, or a message that arrived as an Intake ticket.
- **Esc** closes the panel, then clears the chosen feedback item, then the backlog filter.

### When Plane does not answer

The feedback stays available; the right side says « Plane ne répond pas pour l'instant. Les retours restent
consultables ; le backlog reviendra dès que Plane répondra. » with a « Réessayer » (*Try again*) button, and the left
side warns that links through comments and Intake tickets are missing for now.

### Layout

On a wide screen (1,100 px and more) the two columns fill the window and scroll on their own; a divider sets the split
(double-click restores it), and either column folds to a thin rail with `[` and `]`. Narrower, one column at a time
under two tabs, « Retours » and « Backlog Plane ».
