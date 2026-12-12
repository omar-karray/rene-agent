---
title: "René App"
description: "The six screens of René App, the header, and the loop a Product Owner follows from reading feedback to pushing a story."
sidebar:
  order: 10
---

René App is the Product Owner's (PO's) web application at Cadenza, a fictional project-management SaaS. René is the copilot inside it: he reads the customers' feedback (e-mails, Intake tickets in Plane, comments under backlog items and messages left inside the app), groups it into themes and requests, ranks what to build, and drafts user stories. The PO reads, corrects and decides: only a story the PO has approved ever reaches the Plane backlog. This page gives the map: the six screens, the loop the PO follows, the header, and what follows the language switch. The product speaks French by default, so screen names are quoted as they appear, with an English gloss.

## The six screens

The header's navigation follows the PO's chain from left to right. Each screen answers one question.

| Screen | Address | What you do there | Page |
|---|---|---|---|
| « Tableau de bord » (Dashboard) | `/` | See what changed since your last visit and what needs you | [Dashboard](/app/dashboard/) |
| « Flux » | `/flux` | Read the feedback as it arrives, next to the Plane backlog | [Flux](/app/flux/) |
| « Analyse » (Analysis) | `/analyse` | Read the themes René found, rising themes, and the requests outside any theme | [Analysis: themes](/app/analysis/) |
| « Demandes » (Requests) | `/demandes` | Browse every feature and bug request, with its evidence | [Requests](/app/requests/) |
| « Priorisation » (Prioritization) | `/priorisation` | Read the plan, understand each rank, try a lens or a pin | [Prioritization](/app/prioritization/) |
| « Stories » | `/stories` | Draft, review, approve and send user stories to Plane | [Stories](/app/stories/) |

Two more pages sit outside the chain: « Réglages » (`/reglages`), reached by the gear, and « État du système », its last section ([Settings and system status](/app/settings/)).

Old links still open the right screen: a link to `/insights` or `/themes` opens « Analyse »; a link to a theme (`/themes/<n>`) opens its page under « Analyse »; `/demandes?tab=…` opens « Priorisation »; `/etat` opens « Réglages » at its system status section.

## The PO's loop

The PO reads the feedback, understands what René made of it, decides the order, writes the stories, and pushes them to Plane after approving them. René proposes at every step; the amber step is the PO's, and only the approval writes to Plane.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From customer feedback to the Plane backlog
  accDescr: Customer feedback arrives from four channels. René reads each item and groups the needs into requests and themes. Code ranks the requests. René drafts a story for a request. The PO reviews and approves it; only then is a work item created in Plane.
  feedback[Feedback<br/>e-mail, Intake, comments, in-app]
  read[Read the feedback]
  group[Group requests and themes]
  rank[Rank the requests]
  draft[Draft a story]
  approve[The PO approves]
  plane[Work item in Plane]
  feedback --> read --> group --> rank --> draft --> approve --> plane
  class feedback src
  class read,group,rank,draft step
  class approve po
  class plane ext
```

<figcaption>The PO reads, understands, decides, writes and pushes; only the approval writes to Plane.</figcaption>
</figure>

1. **Read.** « Tableau de bord » says what changed; « Flux » shows the messages and the backlog items they lead to.
2. **Understand.** « Analyse » shows the themes René grouped; « Demandes » lists the requests that came out of them. The PO can rename, merge or move what René grouped ([Changing the analysis](/app/changing-the-analysis/)).
3. **Decide.** « Priorisation » orders the features over the next sprints and keeps a reserve for bugs. The PO corrects the judgments that drive the order ([Adjusting the plan](/app/adjusting-the-plan/)).
4. **Write.** « Stories » holds the drafts René wrote for the requests at the top, checked and estimated. The PO fixes the words.
5. **Push.** The PO approves a story; only then does it become a work item in Plane, its description naming the customer feedback behind it.

Three kinds of work happen on every screen, and the screens keep them apart so the PO can tell who did what: René reads and writes (text a language model wrote, in violet), code counts and computes (numbers, ranks, dates, never by the model), and the PO decides. [Reading a screen](/app/reading-a-screen/) describes the marks.

## The header

The header is the same on every screen, from left to right:

- **The wordmark**, « René » with the line « Le copilote des PO » under it; a click opens « Tableau de bord ».
- **The navigation**, a region named « Écrans » (Screens): the six screens, the current one in full ink with a rule under it. Below 1024 px wide, the six screens move into a menu button named « Ouvrir le menu des écrans » (Open the screens menu), with the current screen checked.
- **The documentation link**, « Documentation » (« Docs » when the product is in English) with an outward arrow, opens this documentation in a new tab: the French pages for the French product, the English pages for the English one.
- **The gear**, named « Réglages » (Settings), opens the settings screen.
- **The language menu**, « Langue », with « Français » and « English ».
- **The theme menu**, « Thème », with « Clair » (light), « Sombre » (dark) and « Système » (follow the computer).
- **The account menu**, an avatar at the right end. Signed in, it shows the person's initials and is named « Ouvrir le menu du compte (&lt;name&gt;) » (Open the account menu). It opens the person's name, e-mail address and role (« Administrateur » or « Relecteur », Administrator or Reviewer), then « Réglages » (Settings) and « Se déconnecter » (Sign out). On a machine without sign-in it shows a person icon and opens « Session locale » (Local session); its « Se déconnecter » (Sign out) opens a preview of René's sign-in page. The account menu is described on [Settings and system status](/app/settings/#the-header-menus).

The header stays at the top while the page scrolls. Every screen ends on a footer line that credits the product's author. The menus are described on [Settings and system status](/app/settings/).

## René is in every screen

René's chat window opens from a pill at the bottom left of every screen, « Demander à René » (Ask René), or with <kbd>⌘</kbd> <kbd>K</kbd> (<kbd>Ctrl</kbd> <kbd>K</kbd> on Windows and Linux). It answers questions about the same data, with every source one click away, proposes changes that apply only when the PO says « oui », and drafts stories. It stays open while the PO moves from screen to screen, and it never covers the side panel. See [René, the assistant](/assistant/).

## What is French, what follows the switch

The product's labels follow the language menu: French by default, English on request. What René writes stays in French in both languages: the themes' names, the requests' titles, the readings, the explanations, the stories and the chat's answers. The customers' messages are shown as they were written. Dates and numbers follow the interface language.

The demo is fictional: Cadenza, its accounts, its feedback and the Plane project are invented, and the demo runs on a fixed clock, so « the last 14 days » means the same days on every run.

## Related

- [Reading a screen](/app/reading-a-screen/): the violet, the chips, the evidence ids and the shortcuts shared by every screen.
- [The side panel](/app/side-panel/): the panel that opens every object of the chain.
- [René, the assistant](/assistant/): the chat window, the skills and the proposals.
- [René's method](/method/): every rule René applies, with a worked example.
