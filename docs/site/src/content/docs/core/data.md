---
title: "Data"
description: "The database, its main tables and keys, the storage backends and migrations."
sidebar:
  order: 110
---

<!-- to write: opening paragraph: what this page answers and who it is for (developer) -->

## Database and extensions

<!-- to write: engine -->

## Main tables

<!-- to write: table -->

## Keys and handles

<!-- to write: use placeholders such as FB-<n> -->

## Storage

<!-- to write: s3 and local -->

## Migrations

<!-- to write: how -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

René keeps everything in **one Postgres 16 database with pgvector**: the feedback and what René derives from it, the
vectors, the run history, and the state of graphs paused for the PO. At a few thousand rows a separate vector
database would be disproportionate ([ADR-007](/core/#the-data)). The schema is managed by Alembic
(14 migrations so far, in `api/app/db/migrations/`); LangGraph's checkpoint tables are versioned by LangGraph itself.
Files live apart, in S3-compatible storage.

#### The evidence chain

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a feedback to a story
  accDescr: A customer account sends feedback. The reading turns a feedback into 0 to 6 needs, each with verbatim quotes. A need backs one request; the evidence table, derived from the needs, links each request to the feedback behind it with a quote. Requests are grouped into themes. A score belongs to a request, and so does a story, which becomes a Plane work item once the PO approves it.
  account[account]
  feedback[feedback<br/>one message]
  need[feedback_need<br/>0 to 6 per feedback]
  request[request<br/>feature or bug]
  evidence[evidence<br/>request, feedback, quote]
  theme[theme]
  score[score<br/>RICE, MoSCoW]
  story[story<br/>LangGraph thread]
  plane[Plane work item]
  account --> feedback --> need --> request --> theme
  need -. derives .-> evidence
  evidence --> request
  score --> request
  story --> request
  story -- approved --> plane
  class account,feedback,need,request,evidence,theme,score,story src
  class plane ext
```

<figcaption>Every derived object points back, through foreign keys, to the feedback that justifies it.</figcaption>
</figure>

| Table | Holds |
|---|---|
| `account` | Cadenza's customer companies: segment, plan, MRR, seats, the e-mail domain ingest matches on |
| `feedback` | One customer message: channel, source id, account, text, received date; then what the reading derived, its vector and the model that made it |
| `feedback_need` | One need read in one feedback: kind, statement, verbatim quotes, module, vector, the request it backs, the run that read it |
| `request` | A customer request (« Demande »): title, description, kind, theme, backlog match |
| `evidence` | Why a request exists: one row per supporting feedback, with the quote shown to the PO |
| `theme`, `feedback_theme` | Themes and their members |
| `score` | One scoring of a request: the factors code computed, the model's judgment, the PO's overrides as rows of their own |
| `story` | A user story, its INVEST verdict, estimate, status, Plane id and the LangGraph thread it waits in |
| `run`, `llm_call` | Every graph run, with its stats, and every model call it made |
| `chat_thread` | The PO's conversations with René, as the history lists them |
| `knowledge_chunk` | Sections of the two public sites, for search (below) |

**Integrity lives in the schema.** A feedback is unique per `(channel, source_ref)`, so ingest never duplicates.
Evidence and theme membership are foreign keys, so evidence cannot dangle (hard rule 5). Closed vocabularies are
text columns with CHECK constraints, so a new value is a plain migration. Vectors are `vector(768)`, the embedding
model's dimension, with HNSW cosine indexes. In v2, `evidence` is derived from the needs: a feedback with two needs
can back two requests, but a request counts each feedback once, so Reach never counts a message twice.

**Themes keep their identity.** A theme is its row id. New feedback joins the existing theme the grouping rule would
have put it in, and only the rest is grouped anew, so ids, names and links survive new data
([ADR-022](/core/#the-data), [ADR-041](/core/#the-data)).

**Derived data is disposable.** The feedback is the fixed input; everything René derives from it can be cleared and
rebuilt as models and prompts are tried. The console's « Reset analysis » does that, René's own Plane items included,
as an operator's tool outside the product ([ADR-049](/core/#trust-and-the-demo)).

#### Runs, and whether they are alive

Every graph run opens a `run` row and closes it with its stats. Its start and end come from Postgres's clock: they are
a log of what really happened. The product's time logic (the last two weeks, a rising theme) reads a separate demo
clock, `DEMO_NOW`, frozen so the demo computes the same results on any day ([ADR-022](/core/#the-data)).

**A run is alive while its process holds a Postgres advisory lock** ([ADR-056](/core/#trust-and-the-demo)).
The run row and the lock are created in one transaction, on a connection of the run's own. Whatever ends the process
(a restart, a crash, a kill), Postgres drops the connection and the lock at once. Dead runs are then closed as
interrupted, keeping what they held; the API does it at start-up and before listing open runs. Commands that rewrite
derived data (a reset, a re-embed, a demo reset) refuse to run beside a live run.

*Why:* the earlier rule counted any unfinished run younger than an hour as running. A run killed by a restart blocked
every guarded command for up to an hour, and a real run longer than an hour looked crashed. A row cannot know whether
its process lives; Postgres can.

#### Files: object storage

One bucket, three prefixes: `drops/` (in-app feedback, the fourth channel), `raw/` (a copy of every ingested payload,
kept as evidence, best effort) and `exports/` (the Markdown copy of each approved story). Two backends behind one small
async interface: `s3` (the self-hosted silo today; Cloudflare R2 is only another endpoint and keys) and `local` (a
directory, for offline tests and as a fallback), switched at runtime. Plane's own uploads live in another bucket of
the same silo, which René never touches ([ADR-023](/core/#storage)).

#### The knowledge index

René can search Cadenza's wiki and this documentation site ([ADR-052](/core/#the-data)).

- **Only public pages.** Exactly two folders are indexed, both published: the wiki's pages and this site's pages, in
  English and French. Internal project documents, the dataset and the prompts never are; a test proves they cannot be
  reached.
- **Sections.** Pages are cut at their `##` headings (long sections at `###`, then by paragraph); the decision log one
  chunk per ADR. Each chunk links to its heading on the public site.
- **Kept fresh by hash.** A section whose text changed is re-embedded, one that only moved is rewritten without a new
  vector, a removed one is deleted, in one transaction. The index refreshes at API start-up when its sources moved.
- **Search by meaning.** One source and one language per search. Cosine alone is the default because it measured best
  on the gold queries: recall@5 of 100 % for cosine against 95 % for a hybrid with full text (2026-12-07; see
  [Tests and evaluations](/core/quality/)).

#### The demo state

`make demo-bake` snapshots the running stack as the golden demo state: both databases (René's and Plane's), Mailpit,
storage and `DEMO_NOW`. `make demo-reset` restores it, refusing if a run is in progress or the images or the clock
differ from the bake ([ADR-017](/core/#trust-and-the-demo)). Anything stateful added to René must be covered
by both (hard rule 13).
