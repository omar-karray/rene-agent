---
title: "Reading a screen"
description: "The conventions shared by every screen: violet for AI-written content, provenance chips, neutral numbers, evidence ids, badges and keyboard shortcuts."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (PO) -->

## AI-written content is violet

<!-- to write: the one violet accent; what is AI-written -->

## Provenance chips

<!-- to write: model + run; hover and click; what the host and provider names mean -->

## Numbers computed by code are neutral

<!-- to write: counts, scores, ranks; never violet -->

## Evidence ids

<!-- to write: every theme, score and story keeps its feedback; clicking opens the side panel -->

## Status badges

<!-- to write: every badge and its meaning -->

## Two-pane workspaces

<!-- to write: the divider (drag, double-click, keys), fold a pane -->

## Hover cards

<!-- to write: object hover previews -->

## Errors and empty states

<!-- to write: what an empty list and an error say -->

## Keyboard shortcuts

<!-- to write: one table for the whole app -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Every screen mixes three authors: René (a language model), the code, and the PO. A PO who is asked « where does
this number come from? » must be able to answer from the screen alone, so the screens mark each author the same way
everywhere.

#### Violet is René's

Whatever the model judged or wrote is set in one violet: the reading of a feedback item, a request's title and
description, an Impact level and its justification, the explanation of a rank, a story's text, an answer in the
chat. A long block gets a thin violet rule on its left; a short text inline gets a small spark before it.

Beside it, a chip names who wrote it: « ✦ René · gemma-4 », and on the screens that show it, « · run #46 ». A click
on the chip opens « Écrit par le modèle » (*Written by the model*): the provider, the full model id, the prompts
used, the run and the date. When the API cannot tell which model wrote an item, the chip says « René » alone,
never a guessed model. The popover always ends on the rule the whole product follows: « Le modèle lit et rédige.
Les nombres, les rangs, les scores et les dates sont calculés par le code. » (*The model reads and writes. Numbers,
ranks, scores and dates are computed by code.*)

Where a screen mixes both, a legend says it in one line: « En violet, ce que le modèle a jugé ou écrit. Le reste est
calculé par le code. » (*In violet, what the model judged or wrote. The rest is computed by code.*)

#### Neutral is code's

Counts, accounts, Reach, Confidence, RICE, ranks, severities, points of capacity, dates: plain ink, in a monospaced
figure style. Where the contrast teaches something, a small « calculé » (*computed*) mark sits beside a value, for
instance next to a RICE score whose Impact factor is violet. Code computes the same input the same way every time;
the exact rules are in [René's method](/app/method/).

#### The PO's values

When the PO overrides a judgment (an Impact level, an Effort, a MoSCoW ceiling), the value leaves the violet and
takes a small « PO » mark, or « fixé par la PO » (*set by the PO*) in a sentence. A story the PO edited says
« Modifiée : vos corrections partiront avec la validation. » (*Edited: your changes will be sent with the approval.*)
The model's value is never lost: « Revenir aux valeurs du modèle » (*Back to the model's values*) restores it.

#### Customers' words are data

A customer's message is never violet, even when René chose which sentence to quote: it is shown as plain text, the
customer's own words. It is also never an instruction. A message that tries to give orders to an AI is flagged
« Retour signalé » (*Flagged feedback*): « Contient des instructions adressées à l'IA. Lu une fois comme donnée à
l'extraction, qui l'a signalé ; jamais remontré à un modèle ensuite, jamais compté dans le score. Il reste compté
dans le volume du thème. » (*Contains instructions addressed to the AI. Read once as data at extraction, which flagged
it; never shown to a model again, never counted in the score. It still counts in the theme's volume.*) The PO can
still read it in full in the side panel.

#### The side panel

One panel opens every object of the chain at the right edge of the page, so a list never sends the PO away: a feedback
item, a theme, a request, a story. A row, a title or an id (« #397 ») opens it there.

- **Its header** names the object (« Retour #397 », « Demande #12 »), with a button to copy its reference,
  ↗ « Ouvrir la page dans un nouvel onglet » (*Open the page in a new tab*) for a theme, a request or a story, and
  ✕ or Esc to close it; the focus goes back to what opened it.
- **Inside**, a link replaces the panel's content (a request's theme, a theme's feedback), and ← walks back. The
  browser's back and forward buttons walk the same steps, and every view has an address (`?feedback=397`,
  `?request=12`): a reload or a shared link reopens the same view.
- **It is not modal.** The page and René's window stay usable beside it; René's window never covers it.

##### The chain

At the top of every object, a breadcrumb shows where it sits: « Retour #397 › Thème … › Demande #1 › Story #1 ›
CAD-185 ». Each step that exists is a link: a feedback item, a theme, a request and a story open in the panel, a
work item opens in Plane. A theme that gave two requests (its feature asks and its bug reports) shows both, and the
chain goes on from the one the PO opens.

##### A feedback item

The same view wherever it opens, in reading order:

1. **The customer's words**, « Message complet » (*Full message*), cut at 4,000 characters.
2. **« Lecture de René »** (*René's reading*), in violet with its run: a summary line (type, urgency on a 3-point
   scale, tone, what is asked), then « Ce que c'est » (*What it is*), « Ce qui est demandé » (*What is asked*) and
   « La phrase clé » (*The key sentence*). A note says what the reading is for: grouping feedback into themes and
   matching it with the backlog. An item not read yet says « Pas encore lu par l'IA : il le sera à la prochaine
   analyse. » (*Not read by the AI yet: the next analysis will.*)
3. **« Où il a mené »** (*Where it led*): its theme, the request it backs with that request's rank and RICE (or
   « Bug : classé à part, au triage », *Bug: ranked apart, in triage*), « Pourquoi ce rang ? » (*Why this rank?*),
   and the backlog items it reaches, each with why: a request matched to that item, a story René pushed, a comment
   posted under it, or a message that arrived as an Intake ticket.
4. **The account**: the company, its segment, plan and ARR, never a person. A sender of no known account counts in
   no Reach; a message written by Cadenza staff for a customer is marked as relayed.
5. **The source**: « Ouvrir dans l'outil d'origine » (*Open in the source tool*).

##### A request's evidence

A request lists « Preuves » (*Evidence*): every feedback item that justifies it, newest first, each with the quote kept
for it, its channel, date and account, and its « #id », which opens the item in the panel. The side panel shows the
five newest, then « Voir les n preuves » (*See all n pieces of evidence*) on the request's page, a page of results at
a time (« 1–20 sur 53 »). A flagged item shows no quote: « Adressé à l'IA : sa citation n'est pas reprise ici. »
(*Addressed to an AI: its quote is not shown here.*)
