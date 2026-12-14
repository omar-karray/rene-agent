---
title: "Ingest"
description: "How feedback from e-mail, Plane and the app becomes normalised, stored feedback."
sidebar:
  order: 50
---

This page describes the `ingest` graph: how a message from any of the four channels becomes one row of the `feedback` table. It is written for developers. The graph uses no model: it fetches, normalises, deduplicates and stores, so a run takes seconds and gives the same result on the same input. It is the fixed input of everything else; the rest of the pipeline derives from it and can be rebuilt.

A **feedback** is one message from a customer: an e-mail, a Plane Intake ticket, a comment under a Plane work item, or an in-app message.

## Sources

| Channel | Source | What is read |
|---|---|---|
| `email` | Mailpit, the support inbox | The messages sent to the support address, without Plane's own notification mails (they carry a tag the query excludes) |
| `intake` | Plane Intake | The tickets of the project's Intake queue |
| `comment` | Plane comments | The comments under the project's work items |
| `inapp` | Object storage | One JSON file per message under `drops/inapp/`, as the in-app widget writes them |

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The ingest graph
  accDescr: Four fetch steps run in parallel, one per channel. Normalize messages waits for all four, then duplicates are dropped, feedback is saved, relayed staff messages are attributed to the account they name, and the raw payloads of the new rows are archived. No model is called.
  fetch[Fetch the four channels<br/>in parallel]
  normalize[Normalize messages]
  dedupe[Drop duplicates]
  save[Save feedback]
  attribute[Attribute relayed]
  archive[Archive payloads]
  fetch --> normalize --> dedupe --> save --> attribute --> archive
  class fetch,normalize,dedupe,save,attribute,archive step
```

<figcaption>The four fetches are `fetch_mailpit`, `fetch_plane_intake`, `fetch_plane_comments` and `fetch_storage_drops`; no step calls a model.</figcaption>
</figure>

A source that fails (Plane down, storage unreachable) records an `error` on its channel's counts and returns nothing. The other channels are still ingested, and the next run picks the missing items up. One unreadable item counts as `failed` and the rest of its channel goes on. For each channel, `fetched = new + skipped + failed`.

## Normalising

`api/app/ingest/normalize.py` holds pure functions, one rule per field whatever the channel:

- `source_ref` is the channel's own stable id: the e-mail's Message-ID, Plane's intake or comment id, the drop's `id`. With the channel, it is the row's natural key.
- `received_at` is when the customer wrote the message: the e-mail's `Date` header, the date on the relay line for Plane items, the drop's `submitted_at`.
- `raw_text` is the customer's words, after the subject or ticket title when there is one.
- `account_id` comes from the sender's e-mail domain: each customer account owns one domain, so a new colleague writing to support is still that customer.
- `content_hash` identifies the same author saying the same words (case and spacing aside), across channels.

Plane cannot carry the sender or a past date, so text relayed into Plane starts with one fixed paragraph holding the sender and the date, as a helpdesk forward does; ingest reads it back. A Plane comment without that line was typed by the Cadenza team and is not customer feedback, so it is skipped. So is every comment under one of René's own work items, a story or a bug sheet he sent (recognised by his `external_source`): what is said there is the team's work on his item, never a customer's new feedback. An Intake ticket without it is kept, with an unknown sender.

## Storing

`save_feedback` inserts the new rows in one short transaction. `attribute_relayed` then handles messages written by Cadenza's own staff (the support inbox's domain, which belongs to no account): each is marked as an internal author and linked to the one account its text names by its full name, matched as whole words in a closed list of accounts. A staff message that names no account, or several, stays unlinked and is never retried; it is still listed to the PO. The step reads every stored row still without an account, so the rows of earlier runs are handled too.

`archive_payloads` runs last and only for the rows just inserted: it copies each payload to the `raw/` prefix of the bucket, once, as evidence. Archiving is best effort, so a storage failure never loses a row.

`save_feedback` also tells the run's work log, one entry per feedback brought in: `new` when this run stored it, else the id of the feedback that already held it (the same words from another channel). It records channels and codes only ([René live](/core/live/)).

A run is wrapped in a `run` row, with the per-channel counts in its stats, and its trace ends with the same report. `make ingest` and `POST /ingest/run` call the same code. One ingest at a time (409 otherwise), and none while the console loads the seed.

## Test feedback from Flux

Flux's « Recevoir un retour client » (Receive a customer feedback) delivers one fictional feedback for testing, written by the generator or by the tester. After the PO has reviewed it, the API delivers it to its channel, then runs ingest, which reads it like any other message. Administrators and reviewers can both use it (`POST /flux/sample/send`; see [API](/core/api/)). It is refused while an ingest, an analysis or a load is running, and the item is dated at the real moment it was written. The tester then leaves it unread or starts the analysis.

## Idempotence

Running ingest twice gives the same table:

- The database enforces uniqueness on `(channel, source_ref)`, and the insert ignores conflicts, so two runs at once still store each message once.
- E-mails already stored are not downloaded again: their Message-ID is in the list.
- `drop_duplicates` drops every other known key, and a message whose `content_hash` is already stored, so the same words from the same author are kept once.
- Archiving only touches new rows.

## Related

- [Connectors](/core/connectors/): the clients that fetch each channel.
- [The analysis graph](/core/analysis/): what reads the stored feedback next.
- [Data](/core/data/): the `feedback` table and the storage prefixes.
