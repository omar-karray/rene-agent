---
title: Ingest
description: How the Ingest page loads the seed dataset and collects customer feedback from four channels, what each action writes, and the make equivalents.
sidebar:
  order: 40
---

"Ingest" (`/console/pipeline/ingest`) is the first stage of René's pipeline and holds two actions. Seed fills the PO's tools (Mailpit and Plane) and René's own accounts and storage with the fictional Cadenza dataset. Ingest then reads the four feedback channels into the feedback table, which is the input of the analysis. A feedback is one message from a customer: an e-mail, a Plane intake item, a Plane comment or an in-app message. The page follows the layout of every stage page ([Pipeline stages](/console/pipeline/)): a runner with two cells, then the tabs "Runs" and "Graph".

The page title reads "Ingest" and its line reads "René's first input: what customers write, from four channels." Neither action calls a model: both cells show "no model".

## Seed

The Seed cell is numbered 01. Its blurb reads "The frozen Cadenza dataset into accounts, storage, Mailpit and Plane, like make seed. A re-run creates 0."

- Button: "Run". It opens the dialog "Load the seed dataset?", whose text says that this writes to the PO's tools like `make seed`, and that a re-run creates nothing because anything already there is kept. The dialog lists the four targets and a "Cancel" and a "Load seed" button; only "Load seed" starts the run.
- Writes: the Cadenza dataset into René's accounts table, storage, Mailpit and Plane (table in the next section). Idempotent: what already exists is kept, so a second run creates 0.
- Endpoint: `POST /console/seed/run` answers HTTP 202 with the run id; `GET /console/seed/run` tells whether the last seed still runs.
- Refusals: HTTP 409 "the seed is already loading" if a seed runs, and "an ingest is running: load the seed once it is done" while an ingest runs.
- Last run line: "Never loaded from here (make seed keeps no run row)." when no seed run is recorded; otherwise the usual line with the count "`<n>` created, `<n>` already there", and ", failed: `<targets>`" when a target could not be reached.

The live view shows one step per target, in this order: `accounts`, `storage`, `mailpit`, `plane`. A target that cannot be reached is reported in its own entry with its error, the others still run, and the run ends "done"; the run counts as failed in the list. The result line reads "`<n>` created, `<n>` already there", then one `name +n` entry per count (accounts, storage, mailpit, plane backlog, plane intake, plane comments) or the target's error in red.

A first load takes minutes, because Plane's rate limit applies to the roughly two hundred items it creates.

## Ingest

The Ingest cell is numbered 02. Its blurb reads "The four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table. A re-run adds 0."

- Button: "Run". It starts at once, with no confirmation.
- Writes: new rows in the feedback table, and the raw payload of each new row archived in storage. No model call.
- Endpoint: `POST /ingest/run` answers HTTP 202 with the run id; `GET /ingest/run` tells whether the last ingest still runs.
- Refusals: HTTP 409 "an ingest is already running", and "the seed is loading: ingest once it is done" while the seed runs.

The graph named `ingest` has nine steps, drawn on the "Graph" tab. Four fetch steps run in parallel, then five steps in a row:

| Step | What it does |
|---|---|
| `fetch_mailpit` | Reads the support inbox of Mailpit. |
| `fetch_plane_intake` | Reads the intake items of Plane. |
| `fetch_plane_comments` | Reads the comments on Plane work items, except those under René's own work items (a story or a bug sheet he sent): René does not read what is written under his own work. |
| `fetch_storage_drops` | Reads the in-app messages dropped in storage. |
| `normalize_messages` | Waits for the four fetches and turns every item into one feedback shape. |
| `drop_duplicates` | Drops what is already stored, then repeats of the same author's same words, in this run or against what is stored, even when they arrive on another channel. The earliest one written is kept. A dropped repeat counts as "already there". |
| `save_feedback` | Inserts the new feedback rows. |
| `attribute_relayed` | Links messages written by Cadenza's own staff to the one account their text names. |
| `archive_payloads` | Archives the payload of the rows just inserted, once. |

Comments written by the team in Plane are skipped as well. A channel that fails (Plane down, storage unreachable) records an error for that channel only; the others are still ingested and the next run picks up what was missed. The result line of the live view reads "`<n>` new, `<n>` already there, `<s>` s" followed by the per-channel counts (`email`, `intake`, `comment`, `inapp`, each "+n"), and a line in red per channel with an error. A count of staff messages linked appears as "`<n>` relayed by staff linked" when above 0.

## What each action writes

| Action | Target | What it writes |
|---|---|---|
| Seed | `accounts` | The customer accounts, in René's database. |
| Seed | `storage` | The in-app comments, one drop each. |
| Seed | `mailpit` | The customer e-mails, sent to the support inbox. |
| Seed | `plane` | The Cadenza project in Plane: backlog, intake tickets and comments. |
| Ingest | `save_feedback` | One row per new feedback. |
| Ingest | `archive_payloads` | The raw payload of each new row, in storage. |

Re-running either action adds nothing that already exists: an e-mail already stored is not downloaded again, and the insert ignores a feedback already known by its channel and source reference.

## Make equivalents

Both actions run the same code as a make target, from the repository on the host:

| Console action | Make target | Notes |
|---|---|---|
| Seed | `make seed` | `make seed T=plane` loads one target only. Writes no run row, so the console's Seed cell reads "Never loaded from here". |
| Ingest | `make ingest` | Runs the `ingest` graph in its own process, synchronously; recorded as a run, with no live trace. |

Source: `web/app/console/pipeline/ingest/page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/seed.py`, `api/app/ingest/graph.py`, `api/app/ingest/routes.py`, `Makefile`
