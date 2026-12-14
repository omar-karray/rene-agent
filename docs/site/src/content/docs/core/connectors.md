---
title: "Connectors"
description: "The typed clients for Mailpit, Plane and storage, and how the Cadenza wiki is reached."
sidebar:
  order: 160
---

René reads feedback where the PO receives it and writes approved stories where the team works. This page describes the clients that talk to those outside systems. It is written for developers. Each outside system has one thin, typed client, and that client is the only place in the code that knows its URLs.

| Client | Used for | Where |
|---|---|---|
| `PlaneClient` | Projects, work items, intake, comments: ingestion, seeding, pushing approved stories and bug sheets, the operator's reset | `api/app/connectors/plane.py` |
| `MailpitClient` | The support inbox: reading customer e-mails, emptying it on a demo reset | `api/app/connectors/mailpit.py` |
| SMTP sender | Sending the weekly digest through Mailpit's SMTP | `api/app/connectors/smtp.py` |
| `Storage` | Drops, raw archive, story exports: an `s3` or a `local` backend | `api/app/core/storage.py` |

All of them are built the same way:

- **Thin and typed.** A client returns validated objects holding only the fields René uses, and raises its own errors. The HTTP library never leaks into the graphs.
- **Short timeouts.** 3 seconds to connect and 10 to read, so an outage shows at once instead of hanging a run.
- **Tested offline.** The tests replay responses recorded on the running instances (fictional data only) through `respx`, so `make test` never touches the network.

## Mailpit

Mailpit is the support inbox: the mail server the stack runs in place of a real helpdesk mailbox. `MailpitClient` pages through its search endpoint and reads each message.

- The query language takes `to:`, `tag:` and `-tag:`, so "the support inbox without Plane's own mails" is one query.
- Mailpit keeps the e-mail's own `Date` header apart from the time it received the mail. An e-mail "received three weeks ago" keeps that date, and its Message-ID is the feedback's source id, stable across a demo reset.
- The client only reads, and empties the inbox on a demo reset. Sending is separate: the SMTP sender hands a built message to Mailpit's SMTP port, in a worker thread because `smtplib` blocks. Mailpit accepts any sender and recipient without authentication and delivers nothing outside itself.

## Plane

Plane is the PO's backlog. `PlaneClient` lives in one file, with one base URL and one pager for every call. Plane renamed parts of its API across versions ("issues" became "work items", "inbox" became "intake"), so each fact below was checked on the running instance rather than read in documentation.

| Finding | Consequence |
|---|---|
| The API lives under `/api/v1/workspaces/{slug}/`, with an `X-API-Key` header; lists are cursor-paginated | One base URL and one pager in the client |
| A lookup by external source and id returns that one item, or 404 | That pair is the idempotency key for stories |
| Creating a duplicate answers 409 with the existing id | The client raises a conflict error that carries the id |
| Intake ignores external ids on create | The client writes them on the intake's work item right after |
| `created_at` cannot be set, and a comment's author is always the API key's user | Relayed text carries its sender and date on its first line, a « De : » paragraph as a helpdesk forward would; the dataset's dates live in René's database |
| An API key is rate-limited | On a 429 the client waits for the limit to reset (at most 60 seconds) and retries, at most twice |

Every item René creates in Plane carries `external_source` and `external_id`, so re-running a seed or a push never creates a second item: a story's is `story-<id>`, a bug sheet's is `bug-<id>`. A bug sheet is created in the **backlog** with `create_work_item`, never in the intake, where customer feedback arrives. The same pair lets the operator's reset delete only what René created.

**The backlog mirror.** `api/app/backlog/snapshot.py` keeps a read-only snapshot of the project's work items (reference, title, state and its group, `completed_at`, who wrote it) and its intake, cached in process for about a minute (10 seconds after a failure, so a Plane that is down is not hammered). The pages read it, and so does a sent bug's life: a bug is `fixed` once its item is in Plane's completed group, and `reopened` when a counted report arrives after (see [Bug sheets](/core/bugs/)). When Plane cannot be read, nothing leaves the bug reserve. When the snapshot changes between two reads, the API records the counts as an activity event.

Plane's webhooks arrive at `POST /webhooks/plane`. When a secret is configured, the receiver verifies the HMAC-SHA256 signature over the raw body and refuses an unsigned or mis-signed delivery. It keeps the last 50 deliveries in memory for the console and does nothing else with them.

## Storage

`Storage` is one small asynchronous interface over two backends. It is where René keeps files, as opposed to rows.

| Backend | What it is |
|---|---|
| `s3` | Any S3 API. In the stack it is the self-hosted silo, shared with Plane (which keeps its own bucket); another S3 endpoint and its keys are a configuration change |
| `local` | A directory. Used by offline tests and as a demo fallback |

One bucket holds three prefixes: `drops/` (in-app feedback dropped as JSON files and read by the ingest graph), `raw/` (a copy of every ingested payload, kept as evidence and best effort, so it never blocks ingestion) and `exports/` (the Markdown copy of each approved story). Graph checkpoints and feedback rows are in Postgres, embeddings in pgvector.

The active backend switches at runtime with `PUT /storage/active`, which only an administrator may call, and `GET /health/storage` reports the reachability of both. `boto3` is synchronous, so every call runs in a worker thread and the event loop never waits on the network.

## The Cadenza wiki

The Cadenza wiki is the fictional company's internal documentation, written in French and published as a static site of its own. René does not call it over HTTP. The wiki's Markdown source is mounted into the API container and read into the knowledge index, which both the assistant's search tools and the analysis's grounding step query (see [Knowledge](/core/knowledge/)). The wiki's public address is a setting, used only to build the link on a citation chip that the PO opens in a new tab.

## Checking the connectors

```bash
make connectors-check   # from the API container: a read-only round of the Plane and Mailpit clients
make storage-check      # both storage backends: health and a put/get/list/delete round trip
```

## Related

- [Ingest](/core/ingest/): how the feedback read through these clients is normalised and stored.
- [The story graph](/core/stories/) and [Bug sheets](/core/bugs/): what is pushed to Plane.
- [Knowledge](/core/knowledge/): how the wiki is indexed and searched.
- [Stack](/core/stack/): the services behind these clients.
