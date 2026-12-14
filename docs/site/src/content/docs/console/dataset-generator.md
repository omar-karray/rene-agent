---
title: Dataset generator
description: What the dataset generator writes, what each field of its form does, where a batch is stored, and how to review and load the items into René's channels.
sidebar:
  order: 140
---

The Dataset generator page of the console (`/console/generate`) drafts more fictional feedback for the demo company Cadenza, lets the PO review each item, and loads the accepted ones into the channels René reads. It is a development tool outside René: the page carries the tag "dev tool · outside René".

The page shows the text "Drafts more fictional Cadenza feedback from the canon (world, wiki, writing guide) on the cloud model. It never reads René's data and never changes the wiki or Cadenza's features; new companies and people are invented on `.test` domains. Review each item and load the accepted ones into their channels: Ingest starts by itself, then run the analysis from here."

## What the dataset generator generates

The generator produces a batch of fictional customer feedback: e-mails, Plane intake tickets, comments under backlog items and in-app messages. Code plans every item from a seed number: its channel, its kind (feature request, bug, question, praise, ux, churn risk), its company, its module, its date and its length. The cloud model (the Mistral API) only writes the text, a subject when the channel has one, the stated need in one sentence and the backlog item that covers it. The model sees only the canon: the fictional world, the wiki and the writing guide, plus the PO's optional instruction. It never sees René's database.

A batch is a feedback set for testing. New companies and people are invented on `.test` domains, so a generated item never carries a real address.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From the form to René's channels
  accDescr: Code plans the items, the model drafts them, code checks them and writes a batch file. The PO reviews the items, loads the accepted ones into their channels, then ingest reads them.
  form[Form and seed]
  plan[Plan the items<br/>code]
  draft[Draft the texts<br/>cloud model]
  check[Check the drafts<br/>code]
  file[Batch file<br/>seed/generated/]
  review[The PO accepts, edits or rejects]
  load[Load accepted items]
  channels[Mailpit, Plane, storage]
  ingest[Ingest]
  form --> plan --> draft --> check --> file --> review --> load --> channels --> ingest
  class form,file src
  class plan,check,load,ingest step
  class draft,channels ext
  class review po
```

<figcaption>Code plans and checks; the model only writes the text; nothing enters a channel before the PO accepts it.</figcaption>
</figure>

The generation runs as six steps, shown live under the form:

| Step | Who runs it | What it does |
|---|---|---|
| `plan` | code | One slot per item, deterministic from the seed number. |
| `context` | code | For each slot, the wiki page and backlog of its module, the author's persona and, for a comment, the item it sits under. |
| `invent_companies` | model | Names, fields, cities, `.test` domains and people of the new companies. "not needed" when no item asks for a new company. |
| `draft` | model | One structured call per item, in parallel. The progress bar counts the drafts. |
| `check` | code | Rejects a draft with a real name, an address, a URL, a phone number, a wrong language, a wrong length or a near-duplicate. A failing draft goes back to the model once with the reasons; a second failure drops the item. |
| `write` | code | Writes the batch file with the labels code derived from each slot. |

Step states are "waiting", "running", "done", "failed" and "not needed".

## Parameters of the generator form

The form is the card "New batch". Its subtitle reads "Code plans every item from the seed (channel, kind, company, module, date); the model only writes the text." The top right shows "writes with" and an amber chip with the model. The model is chosen in "Assignments" ([Assignments](/console/assignments/)), where it lists Mistral models only: the generator writes on the cloud model, behind masking. A read-only account sees the form actions greyed with the title "Admins only: this account is read-only". The form fields:

| Field | Control | Meaning |
|---|---|---|
| "Items" | number, 1 to 30 (hint "1 to 30") | How many items to generate. Default 5. |
| "Injections" | number, 0 to 5 (hint "flagged suspicious_instruction") | How many items contain an instruction aimed at the AI, to test the guard. Default 0. Must not exceed "Items". |
| "Window" | number, 1 to 56 (hint "days before DEMO_NOW") | The generated items are dated within this many days before the demo clock. Default 14. |
| "Seed" | number, 0 and up (hint "same seed, same plan") | The seed of the plan. A button "Random seed" draws a random one. Default 1. |
| "New companies · N %" | slider, 0 to 100 in steps of 10 (hint "share of items from invented companies (.test domains)") | The share of items that come from invented companies. Default 30 %. |
| "Channels" | "auto" or "custom" switch | "auto" uses the frozen dataset's mix, shown as percentages (E-mail, Plane intake, Plane comment, In-app). "custom" shows one weight number per channel. Weights are relative, not counts. |
| "Kinds" | "auto" or "custom" switch | Same for the kinds: `feature_request`, `bug`, `question`, `praise`, `ux`, `churn_risk`. |
| "Focus modules" | one toggle chip per product module | Restricts the items to the chosen modules. The label on the right reads "none: all modules" or "N chosen". Hovering a chip shows the module id and its status. |
| "Instruction (optional) · n/500" | text area, 500 characters at most | A free sentence in French that steers what the model writes. Code still plans kind, channel, module and labels. The text must hold no address, URL or phone number. |
| instruction examples | three dashed chips | One click copies an example sentence into the instruction field. |

The submit button reads "Generate N items" (singular for one). Writes: calls the cloud model provider (Mistral API) and writes one batch file to `seed/generated/`. The text under the button says "Only the canon and your instruction are sent: world, wiki, writing guide. Never René's data." or the reason the button is disabled:

- "The cloud model is not configured: MISTRAL_API_KEY in .env."
- "More injection items than items."
- "The instruction is longer than 500 characters."
- "A generation is running." (only one generation runs at a time)

The page calls `GET /console/generate/options` to build the form, `POST /console/generate` to start a batch (answer 202; 409 while another generation runs, 422 for an unknown module, 503 when the cloud model is not configured) and `GET /console/generate/job` every 0.7 seconds while it runs. If a start fails, the error message is shown under the button.

Under the form, once a batch exists, a strip shows the batch name, a state ("running" while it works, "written" when done, "failed" if it stopped), the number of items and the seed, and the six steps with their timing.

The same generation runs from a terminal: `uv run python -m app.seedgen --count 5 --seed 7` in `api/` (needs `MISTRAL_API_KEY`; writes the batch without review).

## Where the generator output goes

Each generation writes one YAML file, `seed/generated/<batch>.yaml`, with a name like `gen-<date>-<time>-<tag>`. The file holds everything needed to judge and reproduce the batch: the settings and seed, the model and the prompt versions, the token counts the provider reported, the invented companies, every item with its intended labels, the items dropped by the checks and why, and the PO's review state. Writes are atomic, so a crash never leaves half a batch. The review state lives in the file, so a page reload keeps it. While no batch exists, the page shows "No batch yet. Generate one above; it is written to `seed/generated/`."

Item ids look like `GEN-<tag>-<n>` and invented company ids like `GACC-<tag>-<n>`. In Plane, a loaded item is told apart by its source `cadenza-generated`.

## Reviewing the generated items

The "Review" card opens on the newest batch. Its header holds:

| Control | What it does |
|---|---|
| "Batch" select | Picks a batch file. Each option reads `<batch> · <n> items · <n> accepted`, plus `· <n> loaded` once some are loaded. |
| counters | The number of accepted, rejected and pending items. |
| "Load accepted (N)" | Opens the load dialog. Disabled while no accepted item is waiting. Writes: see "Loading accepted items" below. |

Below the header, a strip shows the model chip, the number of calls, the tokens ("`<n>` in · `<n>` out", or "tokens not reported"), the duration, the seed, the injection count, the new-company share and the prompt versions used. When the batch had an instruction, it is shown next to the label "Instruction". A block "New companies (fictional)" lists each invented company with its industry, city, domain, plan, seats and monthly revenue, and a block "Dropped by the checks (twice)" lists the items that failed both attempts and why. If every item was dropped, the page says "Every item of this batch was dropped by the checks."

The left column lists the items: a coloured dot for the review state (pending, accepted, rejected), the id, the channel, the kind, a loaded icon, a warning dot and the first two lines of the text. The right panel shows the selected item:

| Part | Content |
|---|---|
| badges | The channel, the kind, flags such as `suspicious_instruction`, "redrafted" (passed the checks on the second draft) and "edited". |
| state | The review state, or "loaded" with the load time. |
| facts | "Expected outcome", "Module", "Account" (marked "new" for an invented company), "Segment", "Author", "Role", "Written" (days ago and time), "Sentiment · urgency", "Words" (count against the allowed range, in red when out of range) and "Backlog match". |
| "Need" | The need the item states, in one sentence. |
| warnings | Findings of the checks, in an amber list. |
| text | The subject and the body, or the comment's target item. |

The decision buttons of an item:

| Button | Effect |
|---|---|
| "Accept" | Marks the item accepted and moves to the next pending item. Writes: the review state in the batch file (`PUT /console/generate/batches/{batch}/items/{item}`). |
| "Reject" | Marks it rejected. Writes: the review state in the batch file. |
| "Edit" | Opens the subject ("Subject") and body ("Body") for editing. The note reads "Saving runs the checks again; what they find shows as warnings." |
| "Save and accept" | Saves the edit and accepts. Writes: the edited text and its state in the batch file. |
| "Cancel edit" | Leaves the edit without saving. |
| "Reset" | Returns an item to pending. Writes: the review state in the batch file. |

A loaded item is locked: the page shows "Loaded into its channel: the text stays as sent." and the API answers 409 to any change. A failed save shows "Not saved: <message>".

## Loading accepted items

"Load accepted (N)" opens a dialog titled "Load N accepted items?" (singular for one). It explains: "Each goes to its channel the way a customer would send it, tagged `cadenza-generated`. Idempotent: what is already there is kept." It lists what goes where: "accounts" (the new companies, in René's database first) and, per channel, a count with its destination:

| Channel | Destination |
|---|---|
| `email` | an e-mail to the support inbox (Mailpit) |
| `intake` | a Plane intake ticket |
| `comment` | a Plane comment under its backlog item |
| `inapp` | an in-app drop in storage |

The dialog adds "Ingest then starts by itself; the analysis waits for your go." Its buttons are "Cancel" and "Load". Writes: new accounts in René's database, then e-mails in Mailpit, tickets and comments in Plane and drops in storage (`POST /console/generate/batches/{batch}/load`); it then starts an ingest run and records the load in the activity stream.

The load is refused while an ingest, an analysis, a prioritize run or a generation is running (409), when the Plane project or a backlog item is missing (503, run `make seed`) and when Plane, Mailpit, storage or the database fails midway (502; what was written stays, and the next load writes the rest). A refusal shows "Load refused: <message>".

After a successful load the page shows a green box with the count ("N items in their channels"), the writes per channel (`accounts +n`, then each channel, with "(n already)" for items already present) and a line saying which ingest run is reading the items. When the ingest could not start, the line says why and points to the Runs page.

Below it, the live ingest appears in a panel "Ingest #<n>" with a "running", "done" or "failed" badge, a link "steps and calls in Runs", and the ingest report when done. A button "Lancer l'analyse" starts the analysis on the new feedback. Writes: starts the analysis run (`POST /analysis/run`), which reads each new feedback on the model assigned to Analysis and writes requests and themes. When the analysis created or changed requests, a prioritization starts by itself after it, as its own run. The button is disabled with the reason "Waits for the ingest to finish.", "The ingest failed: see its error above, then run it from the Runs page.", "A run is going on: one at a time." or "Checking what runs…". The analysis then shows in a second panel "Analysis #<n>" with the same live view. A refusal shows "Analysis refused. HTTP <status>: <message>". The panel's own line says that Prioritize stays on the Runs page; that is out of date, since the analysis chains a prioritization.

## Relation to Flux's "Recevoir un retour client"

The product's Flux screen has its own button, « Recevoir un retour client » (Receive a customer feedback), that uses the same generator on one item. The item is dated now (the real clock, not `DEMO_NOW`), is written by the generator or by the tester, is reviewed, goes to its channel, is read by ingest, then is left unread or sent into the analysis. It is open to admins and reviewers; the console's generator stays an admin's. It has its own model chip, which offers the catalog's verified models (self-hosted ones included, a cloud one behind masking). Only one Flux flow runs at a time, and it is refused while a console generation, a load, an ingest, an analysis or a prioritization runs.


Source: `web/app/console/generate/page.tsx`, `web/app/console/generate/generate-page.tsx`, `web/app/console/generate/generate-form.tsx`, `web/app/console/generate/batch-review.tsx`, `web/app/console/generate/after-load.tsx`, `web/app/console/generate/api.ts`, `api/app/seedgen/routes.py`, `api/app/seedgen/graph.py`, `api/app/seedgen/plan.py`, `api/app/seedgen/batch.py`, `api/app/seedgen/checks.py`, `api/app/seedgen/__main__.py`
