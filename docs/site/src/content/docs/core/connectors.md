---
title: "Connectors"
description: "The typed clients for Mailpit, Plane and storage, and how the Cadenza wiki is reached."
sidebar:
  order: 160
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Mailpit

<!-- to write: client -->

## Plane

<!-- to write: work items, intake; URLs in one place -->

## Storage

<!-- to write: backends -->

## The Cadenza wiki

<!-- to write: access -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René reads feedback where the PO receives it and writes approved stories where the team works. Each outside system
has **one client**, the only place in the code that knows its URLs (hard rule 8).

| Client | Used for | Where |
|---|---|---|
| `PlaneClient` | Projects, work items, Intake, comments: ingestion, seeding, pushing approved stories, the operator's reset | `api/app/connectors/plane.py` |
| `MailpitClient` | The support inbox: reading customer e-mails; emptying it on a demo reset | `api/app/connectors/mailpit.py` |
| SMTP sender | Sending the weekly digest through Mailpit's SMTP | `api/app/connectors/smtp.py` |
| `Storage` | Drops, raw archive, story exports: `s3` or `local` backend | `api/app/core/storage.py` |

Plane's webhooks come in at `app/backlog/webhooks.py`, which verifies their HMAC signature.

#### How they are built

- **Thin and typed.** Each client returns validated objects with only the fields René uses, and raises its own errors.
  The HTTP library never leaks into the graphs.
- **Idempotent writes.** Every item René creates in Plane carries `external_source` and `external_id`. A lookup by
  that pair returns the item or 404; a duplicate create answers 409 with the existing id. Re-running a seed or a push
  never creates a second item.
- **Polite about limits.** On a 429, the Plane client waits for the rate-limit window to reset (at most 60 s) and
  retries, at most twice.
- **Short timeouts.** 3 s to connect, 10 s to read: an outage shows at once instead of hanging a run.
- **Tested offline.** The tests replay responses recorded on the running instances (`api/tests/fixtures/plane`,
  `api/tests/fixtures/mailpit`, fictional `.test` data only) through `respx`; `make test` never touches the network.

#### What the running Plane taught us

Plane renamed parts of its API across versions ("issues" became "work items", "inbox" became "intake"), so every fact
below was checked on the running v1.5.1, not read in documentation.

| Finding | Consequence |
|---|---|
| The API lives under `/api/v1/workspaces/{slug}/`, with an `X-API-Key` header; lists are cursor-paginated | One base URL and one pager in the client |
| A lookup by external source and id returns that one item, or 404 | That pair is the idempotency key for stories ([ADR-038](/core/#the-agent)) |
| Intake ignores external ids on create | The client writes them on the intake's work item right after |
| `created_at` cannot be set, and a comment's author is always the API key's user | Relayed text carries its sender and date on its first line, a « De : » paragraph as a helpdesk forward would, and the dataset's dates live in René's database |
| Mailpit keeps the e-mail's own `Date` header apart from its received time | An e-mail "received three weeks ago" keeps that date; its Message-ID is the feedback's source id |

#### Check

```bash
make connectors-check   # from the API container: a read-only round of the Plane and Mailpit clients
make storage-check      # both storage backends: health and a put/get/list/delete round trip
```
