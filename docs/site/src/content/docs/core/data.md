---
title: "Data"
description: "The database, its main tables and keys, the storage backends and migrations."
sidebar:
  order: 110
---

This page describes where René keeps its data: the Postgres database and its tables, the keys that name objects, the file storage and the migrations. It is written for developers. René keeps rows, vectors, the run history and the state of paused graphs in one database; files live apart, in S3-compatible storage.

## Database and extensions

René's data lives in one **Postgres 16** database with the **pgvector** extension (image `pgvector/pgvector` 0.8.7). One database holds the feedback and what René derives from it, the vectors, the run history and call log, and LangGraph's checkpoint tables, which hold graphs paused for the PO. At a few thousand rows a separate vector database would add a service without adding capability, and one transaction can write a request, its evidence and its vector together.

Vectors are `vector(768)`, the embedding model's dimension, with HNSW cosine indexes. Each stored vector records the model that made it, so a change of embedding model can find what to recompute.

Integrity lives in the schema, not only in code:

- A feedback is unique per `(channel, source_ref)`, so ingest never duplicates.
- Evidence and theme membership are foreign keys, so evidence cannot dangle.
- Closed vocabularies (channel, kind, status) are text columns with CHECK constraints rather than native enums, so adding a value is a plain constraint change in a migration.

Derived data is disposable. The feedback is the fixed input; themes, requests, evidence, scores, stories and René's Plane items can be cleared and rebuilt, while what the PO shaped is kept (see [Changes and undo](/core/changes/#survival-across-resets)).

## Main tables

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: From a feedback to a story
  accDescr: A customer account sends feedback. Reading turns a feedback into 0 to 6 needs, each with verbatim quotes. A need backs one request; the evidence table, derived from the needs, links each request to the feedback behind it with a quote. Requests are grouped into themes. A score belongs to a request, and so does a story, which becomes a Plane work item once the PO approves it.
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
| `account` | Cadenza's customer companies: segment, plan, MRR, seats and the e-mail domain ingest matches senders on |
| `feedback` | One customer message: channel, source id, account, text and date; then what the reading derived, its vector and the model that made it |
| `feedback_need` | One need read in one feedback: kind, statement, verbatim quotes, module, vector, grounding verdict, the request it backs and whether it is set aside |
| `request` | A feature or bug request: generated title and description, the PO's own title, theme, backlog match, centroid |
| `evidence` | Why a request exists: one row per supporting feedback, with the quote shown to the PO; derived from the needs |
| `theme`, `feedback_theme` | Themes (generated label, the PO's own label, centroid) and their feedback members, derived from the needs |
| `score` | One scoring of a request: the model's judgment and the factors code computed, or the PO's override as a row of its own |
| `story` | A user story, its INVEST verdict, estimate, status, Plane id, push error and the LangGraph thread it waits in |
| `run`, `llm_call`, `llm_system_prompt` | Every graph run with its stats, every model call it made, and each distinct instruction text once |
| `chat_thread` | The PO's conversations with René, as the history lists them |
| `knowledge_chunk` | Sections of the two public sites, for search; see [Knowledge index](/core/knowledge/) |
| `change_proposal`, `change_log` | Changes René proposes and every change made to the analysis, with its inverse |
| `model_assignment` | The provider and model the console chose for each graph |
| `activity_event` | What happened and who did it, the feed the assistant reads to catch up |
| `bench_session`, `bench_question`, `bench_answer`, `eval_run` | The developer's evaluation records: the question workbench and the step evals |

A request counts each feedback once, so Reach never counts a message twice, even when a feedback with two needs backs two requests. A theme is its row id: new feedback joins the theme the grouping rule would have put it in, and only the rest is grouped anew, so ids, names and links survive new data.

Run times (`started_at`, `finished_at`) come from Postgres's clock, a log of what really happened; the product's time logic reads the demo clock; see [The demo world](/core/demo-world/#the-demo-clock).

## Keys and handles

Every object the PO or the model names has a typed key: a type prefix, a hyphen and the object's number. A key carries its type so a bare number never names two objects. The keys are read in any case, with a hyphen, a space or nothing between the prefix and the number.

| Type | Key format | Id |
|---|---|---|
| feedback | `FB-<n>` | `feedback.id` |
| request | `REQ-<n>` | `request.id` |
| theme | `TH-<n>` | `theme.id` |
| story | `US-<n>` | `story.id` |
| backlog item | `CAD-<n>` | Plane's sequence id; the prefix is the Plane project's identifier |
| account | `ACC-<n>` | The account's number, at least two digits |
| run | `RUN-<n>` | `run.id` |

A wiki or docs section is `wiki:<n>` or `doc:<n>`, and a product module is `module:<key>`. They are not rows the PO numbers. The web application has the same table in `web/lib/keys.ts`. A backlog item created by the seed also carries an external id `BL-<n>` in Plane, which René maps to the item's `CAD-<n>` key.

## Storage

Files live in one bucket with three prefixes: `drops/` (in-app feedback, the fourth channel), `raw/` (a copy of every ingested payload, kept as evidence, best effort) and `exports/` (the Markdown copy of each approved story). Graph checkpoints and feedback rows are in Postgres, and Plane's own uploads are in another bucket of the same silo, which René never touches.

Two backends sit behind one small asynchronous interface, `Storage` in `api/app/core/storage.py`:

| Backend | What it is |
|---|---|
| `s3` | Any S3 API: the stack's silo service; another endpoint and keys select another S3 service |
| `local` | A directory, for offline tests and as a fallback |

The active backend switches at runtime (`PUT /storage/active`), like the model provider. `boto3` is synchronous, so every call runs in a worker thread. `make storage-check` round-trips both.

## Migrations

The schema is managed by Alembic. Migrations live in the package, `api/app/db/migrations/`, so the image ships them with the code; the database URL comes from `DATABASE_URL`. `make migrate` applies them and creates LangGraph's checkpoint tables, which LangGraph versions itself; it also fills `chat_thread` for any conversation that has a checkpoint and no row yet. It is idempotent and runs after every pull. `make db-check` verifies that the schema is at head and in sync with the models.

## Related

- [Graphs and runs](/core/graphs/): the `run` and `llm_call` tables in use.
- [The analysis graph](/core/analysis/): what writes needs, requests and themes.
- [Knowledge index](/core/knowledge/): the `knowledge_chunk` table.
- [Models and providers](/core/models/): the embeddings behind the vectors.
