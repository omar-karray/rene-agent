---
title: "Dataset generator"
description: "How the console generates seed feedback: what it produces, its parameters and where the output goes."
sidebar:
  order: 140
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## What it generates

<!-- to write: output -->

## Parameters

<!-- to write: list -->

## Where the output goes

<!-- to write: folder -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The Generate screen (`/console/generate`) grows the data on demand: it drafts **fictional** customer feedback for
Cadenza, the owner reviews each item, and the accepted ones go into the channels René collects from, as customers
would send them. It is a developer tool outside René ([ADR-050](/core/)): René never calls it, it never
reads René's database, and nothing René does depends on it. The frozen dataset is never touched, so its evaluations
do not move.

#### Why the cloud model, and why it is safe here

The generator writes with the cloud model, which the form shows as « writes with … ». That is allowed because nothing
real is ever sent: a guard in front of the client admits only pieces of the **canon** (the
fictional world's files, the Cadenza wiki, the writing guide), short tokens (ids, numbers, dates), the run's own
answers, and the owner's instruction. Any other text, a feedback from the database for instance, is refused before a
byte leaves the machine; e-mail addresses and phone numbers are scrubbed anyway. René's own agent still refuses the
cloud model until personal data is masked, and a test proves it. Code: `api/app/seedgen/guard.py`.

#### The form

« New batch » takes:

| Field | Bounds | What it sets |
|---|---|---|
| Items | 1 to 30 | How many items to write |
| Injections | 0 to 5 | How many carry an instruction addressed to an AI (prompt-injection test material, labelled as such) |
| Window | 1 to 56 days | How far before the demo clock the items are dated |
| Seed | any number, or a random one | Same seed, same settings, same canon: the same plan, item for item |
| New companies | 0 to 100 % | The share of items from invented companies (with `.test` domains) |
| Channels | weights, or the dataset's mix | E-mail, Plane intake, Plane comment, in-app |
| Kinds | weights, or the dataset's mix | Bug, feature request, UX, question, praise, churn risk |
| Focus modules | none or several | Cadenza modules the items are about; none means all |
| Instruction | optional, 500 characters at most | Steers the wording (see below) |

**Code plans, the model writes.** From the seed, code decides everything countable for each item: channel, kind,
module, account (an existing one or a new company), author, date and time, length, sentiment, urgency, and whether it
carries an injection. Mixes are dealt exactly (« 40 % e-mail » over 10 items is 4 e-mails). The model only writes the
words: the text and its subject, an invented author when the plan asks for one, the need in a sentence, the backlog
item that covers it. The labels come from the plan, never from the model.

**The instruction** is an optional sentence in French that steers what the model writes (« des retours qui
mélangent plusieurs demandes »). It never changes what code planned: counts, kinds, channels and labels come from the
mixes and modules. It is refused if it holds an e-mail address, a link or a phone number, since the data is
fictional and the prompt goes to the cloud. It is stored with the batch's settings and shown on the batch. Code:
`api/app/core/instruction.py`.

#### The run

« Generate N items » starts a run in the background, followed live step by step: `plan` (code), `context` (code: the wiki
page and backlog of each item's module, the author's persona), `invent_companies` (model, only when the plan asks
for new companies), `draft` (model, one call per item), `check` (code), `write` (code). Only one generation runs at a
time; without a cloud model configured, the form says so and cannot start.

The **checks** refuse a draft that is not French, outside its length band, carries a real company or product name,
an address outside `.test`, a link or a phone number, touches a topic reserved for the demo's planted signals, has an
injection where none was planned (or none where one was), or repeats a text of the frozen dataset or of an earlier
batch (compared locally; those texts are never sent). A refused draft goes back to the model once with the reasons;
refused twice, it is dropped and the batch says why.

#### Review and load

Each batch is a YAML file (`seed/generated/<batch>.yaml`) that holds everything to judge and reproduce it: the
settings and seed, the model and prompt versions, the token usage, the new accounts, every item with its labels, the
dropped items, and the review state. A reload reads it back. Every id carries the batch's tag (`GEN-…` items,
`GACC-…` accounts), so a generated item is told apart everywhere.

The review list shows each item with its plan (expected outcome, module, account, segment, author, date, sentiment
and urgency, word count, backlog match) and the need the model wrote. For each item:

- **Accept**, **Reject**, or **Edit** (subject and body; saving runs the checks again, and what they find shows as
  warnings). Each click is saved in the batch file.
- An item already loaded is locked: the file must keep saying what was sent.

« Load accepted » asks for confirmation, then sends each accepted item through the same doors as the seed: new
accounts into our database first, an e-mail to the support inbox, a Plane intake ticket or a comment under its
backlog item, an in-app drop, each tagged `cadenza-generated`. Loading is idempotent (what is already there is
kept) and refused while a generation, a load, an ingest, an analysis or a prioritize run goes on. Then run **Ingest**
from the [Runs](/console/runs/) page, and the new items enter René's pipeline like any other feedback.

Code: `api/app/seedgen/` (the graph, the plan, the checks, the loader), `web/app/console/generate/`.
