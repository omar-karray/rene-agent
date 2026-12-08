---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Connectors
description: Two thin, typed clients for Plane and Mailpit, tested offline against recorded responses.
---

The agent reads feedback where the PO receives it (the support mailbox, Plane's Intake and comments) and writes
approved stories into the backlog. Each tool has **a single client**, the only place in the code that knows its
URLs.

| Client | Used for | Where |
|---|---|---|
| `PlaneClient` | Projects, work items, Intake, comments: ingestion, dataset, sending stories | `api/app/connectors/plane.py` |
| `MailpitClient` | The `support@` mailbox: reading customer e-mails, emptying it before a reset | `api/app/connectors/mailpit.py` |
| `Storage` | Raw archive, in-app drops, exports | see [Storage](/legacy/foundations/storage/) |

## Principles

- **Thin and typed**: each client returns validated objects (Pydantic) with only the fields in use, and its own
  errors. The HTTP library never leaks into the agent.
- **Idempotent**: every item created in Plane carries an external reference (`external_source` + `external_id`).
  Rerunning the dataset load or a send never creates a duplicate: the item is found instead of being created again.
- **Polite about limits**: when Plane answers "too many requests", the client waits for the end of the window
  (between 1 and 60 s) and then retries, at most twice.
- **Short timeouts**: 3 s to connect, 10 s to read.
- **Tested offline**: the tests replay responses **recorded on the running instance** (no real data, only `.test`
  addresses). `make test` does not touch the network.

## What the instance taught us

Plane has renamed parts of its API across versions ("issues" became "work items", "inbox" became "intake"). The
facts below were therefore checked on the running version (v1.5.1), not read in documentation:

| Finding | Consequence |
|---|---|
| A lookup by external reference returns the item itself, or 404 | That is the idempotency key |
| Creating a duplicate reference returns 409 with the existing identifier | The client passes it up as is |
| Intake ignores the external reference at creation | The client adds it right after, on the created item |
| The creation date cannot be set | The dataset's dates live in our database |
| No API for pages | The Cadenza wiki stays a folder of files read by the agent |
| Mailpit keeps the e-mail's send date (`Date`) separate from its received date | An e-mail "received three weeks ago" keeps that date |

## Check

```
make connectors-check   # from the API container: a read-only tour of Plane and Mailpit
```
