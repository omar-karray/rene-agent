---
title: The Flux page
description: "Every customer feedback item on the left, the Plane backlog on the right: what customers say and what is in the backlog, on one screen, each side answering the other."
---

:::note[Built and checked live]
The page, its two endpoints and the join between them are built, tested offline on recorded Plane answers, and
checked on the running stack. One thing is still to confirm by hand: the link that opens a work item in Plane
([below](#the-link-to-plane-still-to-confirm)).
:::

The other screens each answer one question: which themes ([Insights](/product/understand/)), which order
([Prioritization](/product/prioritize/)), which story ([User stories](/product/formalize/)). A PO also asks the
question that crosses them: **"what customers say → what is in the backlog"**. Is this ticket backed by anyone? Where
did that complaint go? Flux puts both on one screen: every feedback item on the left, the Plane backlog on the
right, and the links between them made visible. It is hard rule 5, evidence everywhere, turned into a page.

## The two sides

**Left, the feed: every feedback item**, newest first, from the four channels.

- **Filters**: channels, kind, a period (the last N days, on the demo clock), and a search in the text. The count
  of matching items is shown, and more load as the PO scrolls (« Afficher les suivants », *Show the next ones*).
- **Each row**: the channel, the date, the account (the company and its segment, never a person), a short excerpt.
  Opened, the row expands in place with the whole message, René's reading in violet (kind, urgency, the needs it
  read, the key quote it kept: the [AI provenance](/product/trust/#what-the-model-wrote-shown-in-violet) of the
  other screens), its themes, its request, and the tickets it leads to, each with why: « demande rapprochée de ce
  ticket » (*request matched to this ticket*), « story poussée par René » (*story pushed by René*), « commentaire
  sous ce ticket » (*comment under this ticket*), « arrivé comme ce ticket » (*arrived as this ticket*).
- **A flagged message** (instructions addressed to an AI) is marked « Signalé » (*Flagged*) and shown as plain text;
  the needs extraction read in it are not returned, since they were kept out of naming and scoring. A message not
  read yet says « Pas encore lu par René » (*Not read by René yet*).

**Right, the Plane backlog, read-only**: the project's work items, those with feedback behind them first, the most
backed at the top.

- **Each item**: its reference (CAD-12), its title, its state (« À faire », « Prévu », « En cours », « Livré »,
  « Annulé »: *to do, planned, in progress, delivered, cancelled*), « par René » (*by René*) when it is a story René
  pushed after the PO approved it, the number of distinct feedback items behind it, the requests tied to it with
  the backlog check's verdict (« même besoin », « le couvre »…: *same need, covers it*), and ↗ to open it in Plane.
- **« Relire Plane »** (*Read Plane again*) refreshes the list at once, for example right after a push.

## Each side answers the other

- **Pick a feedback item** on the left: the tickets it leads to light up on the right, the first one scrolled into
  view. If the backlog is folded, its rail counts them (« 2 tickets liés », *2 linked tickets*).
- **Pick a ticket** on the right: the feed keeps only the feedback behind it, under a chip that removes the filter.
- **Esc** clears the chosen feedback item first, then the ticket filter.

A feedback item opens in place, not in the right-side sheet of the other screens: the sheet would cover the Plane
column, and the point of the page is to see both.

## How a feedback item reaches a ticket

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How a feedback item is tied to a Plane work item
  accDescr: A feedback item is behind a Plane work item through any of four links, each kept by name. Through its request, when the backlog check matched the request to the item. Through its request's story, when René pushed the story to Plane as that item after the PO approved it. As a customer comment posted under the item. As the Intake ticket that became the item. The first two come from our database; the last two need the Plane snapshot.
  fb[Feedback item]
  req[Request<br/>the need it backs]
  story[Story<br/>approved by the PO]
  item[Plane work item]
  fb -- evidence of --> req
  req -- matched by the backlog check --> item
  req --> story
  story -- pushed by René --> item
  fb -- comment under it --> item
  fb -- arrived as its Intake ticket --> item
  class fb src
  class req step
  class story po
  class item ext
```

<figcaption>Four ways a feedback item leads to a ticket; the page always says which one.</figcaption>
</figure>

The join is code, with no model call (`app/backlog_links.py`, tested on fakes). The request and story links live in
our database and hold even when Plane is down; the comment and Intake links need a read of Plane, because a comment
keeps its own id, not the work item it sits under. A ticket's feedback count is the number of **distinct** feedback
items behind it, whatever the link.

## The API

```
GET /feed      every feedback item, newest first; filters channel, kind (repeatable), days, q, backlog_item
GET /backlog   the Plane project's work items, read-only, joined with requests, stories, comments and Intake
```

- **`GET /feed` pages by key, not by offset**: 30 rows by default, 100 at most, and an opaque cursor for the next
  ones, on (date received, id). New feedback arriving while the PO scrolls neither repeats nor skips a row. `days`
  counts back from the demo clock (`DEMO_NOW`), like every time window in the product.
- **`q` is a plain substring search**, case-insensitive, over the stored text (which starts with the e-mail's
  subject or the ticket's title). Accents must match: « reunion » does not find « réunion ». A few hundred rows scan
  in well under a millisecond, and a substring finds exactly what the PO typed, ids and product words included;
  French full-text search would need a stemming setup, an index and a migration for no gain at this size.
- **`GET /backlog` reads Plane through `PlaneClient`** and keeps the snapshot for 60 seconds, so the page stays fast
  while the PO clicks around; concurrent readers share one read, and `?refresh=true` reads again at once. A snapshot
  costs one comment list per work item (about thirty calls for the seeded project), the price of not storing a
  comment's parent at ingestion; storing it is a later step.
- **When Plane is down**, `/backlog` answers 503 with a typed reason (unreachable, or the project does not exist
  yet) and the page says so; a failure is remembered 10 seconds, so Plane is not hammered. **The feed keeps
  working**: it shows the links our database holds and says the comment and Intake links are missing for now.
- **Nothing here writes**, to Plane or anywhere else, and no customer text is ever treated as markup: titles and
  messages are shown as plain text.

## Layout

From 1100 px wide the page is a workspace that fills the screen: the page itself never scrolls, each pane scrolls
on its own. A divider sets the split (7/12 for the feed by default), dragged with the mouse, moved with the arrow
keys, reset with a double click. Either pane folds to a narrow rail, with `[` for the feed and `]` for the backlog.
Split and fold are remembered per browser. Between 768 and 1099 px, one pane at a time under tabs; on a phone, tabs
too, and the page scrolls as usual.

## The link to Plane, still to confirm

The ↗ on a ticket opens `{plane}/{workspace}/browse/CAD-12/`, the address Plane's own « copy link » gives since its
"issues" became "work items". It was not opened on the running instance yet (doing so from a script would have
needed the PO's credentials), so it stays to confirm with one click. The format lives in one place,
`app/core/links.py`: if Plane's route differs, one line changes.

## Measured live

On the running stack, before the dataset's third wave: the feed counted 316 feedback items, with links through a request,
a story and a comment; the backlog listed 29 work items, CAD-185 first with 40 feedback items behind it, a story
René pushed, then CAD-7 with 23. After the third wave was loaded: 486 feedback items and 37 work items.
