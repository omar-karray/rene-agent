---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Storage
description: Self-hosted S3 storage, a local alternative, hot switching, and writes that never break the agent.
---

René archives raw feedback, reads in-app comments dropped as files, and will export approved stories. It needs
object storage.

## The choice: self-hosted S3, shared with Plane

The storage is **silo**, a MinIO fork maintained by Pigsty, and the storage Plane uses by default. A single container
(about 100 MB of memory) serves two buckets:

| Bucket | Use |
|---|---|
| `po-copilot` | `raw/` (raw feedback archive), `drops/` (in-app comments), `exports/` (approved stories in Markdown) |
| `uploads` | Plane's attachments and images |

**Why not cloud storage?** The first choice was Cloudflare R2. It was dropped the same day: Plane uploads its files
with *presigned POST*, which R2 does not support; cloud storage added a network dependency to the demo; and with silo,
"customer data stays in your infrastructure" is true. Moving to R2 or any other S3 remains possible: it is an address
and keys in the configuration.

## How it is built

- **One facade, two implementations**: `s3` (silo today) and `local` (a folder, for tests and as a last resort).
  Switching from one to the other happens **hot**, without a restart.
- **Best-effort writes** for archiving: a failure is logged and returns "not written", it never breaks one of the
  agent's graphs.
- **Checked keys**: no absolute path, no `..`, no empty segment. Nothing can escape the bucket or the folder.
- **Atomic writes** for the local backend: a file is never read half-written.
- **Typed errors**: the AWS library never leaks into the rest of the code.
- **Short timeouts**: 3 s to connect, 10 s to read, a single retry. Network calls do not block the API's async
  event loop.

## Measurements

| Case (from the API container) | Result |
|---|---|
| Write, read, list and delete on silo | 0.02 s |
| Same round trip on the local folder | ok |
| Service stopped (name not found) | clean failure in 0.30 s |
| Address that never answers | clean failure in 6.06 s |

The first configuration miscounted attempts (four instead of two): 12.3 s to detect an outage. Fixed, and a test now
checks that there is exactly one initial attempt and one retry.

25 offline tests cover the key rules, the local backend and the S3 backend on recorded exchanges.
