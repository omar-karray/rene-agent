---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Data layer
description: Postgres and pgvector for feedback and themes, embeddings computed in place, and graph pauses that survive a restart.
---

Everything the agent knows is stored in **a single Postgres database**: customer feedback, its vectors, themes,
requests, scores, stories, and the state of graphs waiting for approval. No separate vector database, no
message queue: for a few hundred feedback items, that would be complexity with no gain.

## The model

| Table | Role |
|---|---|
| `account` | Customer accounts (e-mail domain, segment, plan, MRR, seats): a request's reach is counted in accounts |
| `feedback` | One customer message from one channel (e-mail, Plane intake, comment, in-app), its analysis and its vector |
| `theme` | A group of feedback items, with a **stable identifier** and its centroid |
| `feedback_theme` | Which feedback item belongs to which theme |
| `request` | A request extracted from the feedback, of kind feature or bug (at most one of each per theme), matched or not to the Plane backlog |
| `evidence` | The feedback items (and the quote) that justify each request |
| `score` | A score in one framework (RICE, MoSCoW, value/effort), from the agent or corrected by the PO |
| `story` | A user story and the LangGraph thread waiting for the PO's approval |
| `run` | Each graph run: provider, model, counters |
| `knowledge_chunk` | One section of the Cadenza wiki or of this site, with its vector and its full text ([knowledge index](#knowledge-index)) |

Three guarantees are enforced **by the schema**, not only by the code:

- **No duplicates**: a feedback item is unique per `(channel, source reference)`. Rerunning ingestion creates nothing
  new.
- **Evidence that cannot disappear**: themes, requests, scores and stories point to feedback items through foreign
  keys. Every number shown traces back to real messages.
- **Closed vocabularies** (feedback type, status, prioritization framework) checked by named constraints. Adding a
  value later is a simple migration.

**Stable themes.** A theme is its row: when new feedback arrives, it joins a theme when it is, on average, close
enough to the theme's members (the grouping's own threshold), and only the remainder is clustered again
([details](/legacy/product/understand/#new-feedback-joins-the-existing-themes-built)). A theme's label never changes; its
centroid is recomputed. Themes therefore keep their names and their order between demo preparation
and the demo itself.

## Embeddings, on our own model server

Each feedback item becomes a vector of 768 numbers, made with the **`google/embeddinggemma-300m`** model
(multilingual, chosen after measurement during spike S3) on **the self-hosted model server**, the one that serves
the local chat model ([how, and what happens when it is off](/legacy/foundations/llm/)).

- **No customer text leaves for a cloud service** to be vectorized, whatever the chat model.
- The vectors do not depend on the chat model: switching between the local model and the cloud requires no
  recomputation.
- A feedback item's vector is written **after** its reading, in a second step: with the server off, the reading is
  kept and the item waits, without a vector, for the next analysis, which embeds it first. Until then it is in no
  theme and no search.
- Each vector records the runtime that made it (`embedding_model`). The same model can also run inside the API as a
  fallback (its files, 1.2 GB, downloaded once by `make embeddings-pull` into a dedicated volume); the two are never
  mixed in the table, and `make embeddings-reembed` moves everything from one to the other in one transaction.
- Tests use a **deterministic fake model** and a fake HTTP server: no download, no network.

Similarity search runs in Postgres with **pgvector**, cosine distance, and an **HNSW** index. HNSW rather than
IVFFlat: it is correct even when created on an empty table (IVFFlat computes its lists from the rows present when it
is created) and needs no tuning as the data grows.

## Knowledge index

The knowledge index is René's second input, next to the feedback: the Cadenza wiki and this site, cut into sections.
Its own page, [The knowledge index](/legacy/product/knowledge/), says what is indexed and what never is, where its
embeddings run and how it stays fresh. Here, how it is stored.

**One table, `knowledge_chunk`, one row per section.** A section is known by its natural key: source (wiki or
docs), language, page and anchor. A rebuild upserts on that key, so a section keeps its id across rebuilds and a
citation stays valid. Each row holds the section's title, heading, text and public link, a fingerprint of what its
vector is made of (only a changed section is embedded again), and its **vector**, from the same model and runtime
as the feedback's, so a customer message and a wiki section live in one vector space.

**Searched by meaning.** A question becomes a vector and the closest sections of one site and one language come
back, by cosine distance, through the same pgvector operators and HNSW index as the feedback. Before choosing, a
word search and a combination of both were measured on 19 questions: meaning alone found the right section in the
top five every time (100 %, against 68 % for words and 89 % for the combination), so search is by meaning alone.
The words stay stored, in a full-text column Postgres computes itself from each row's text with that row's
language (French or English stemming): it costs nothing and the evaluation measures it again as the sources grow.
At about 830 rows, Postgres compares the question with every row of the site and language asked, exactly.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: How the knowledge index is stored and searched
  accDescr: The Cadenza wiki and this site are cut into sections; only new or changed sections are embedded, on the self-hosted model server, and stored in knowledge_chunk with their text. A question becomes a vector and the closest sections of one site and one language come back by cosine distance.
  wiki[Cadenza wiki]
  site[This site<br/>English and French]
  cut[Cut into sections]
  embed[Embed what changed<br/>on the model server]
  table[knowledge_chunk<br/>vector and text]
  question[A question<br/>one site, one language]
  nearest[Closest sections<br/>by cosine distance]
  wiki --> cut
  site --> cut
  cut --> embed --> table
  question --> nearest
  table --> nearest
  class wiki,site,table,question src
  class cut,embed,nearest step
```

<figcaption>Two public sources, one table, searched by meaning.</figcaption>
</figure>

The table is part of the [demo state](/legacy/foundations/demo-state/). The decision and its figures: [ADR-052](/core/decisions/).

## Graph pauses

When the story graph reaches the PO's approval, it stops (LangGraph's `interrupt()`). Its state is written to
Postgres by LangGraph's *checkpointer*, under the thread identifier. The resume can come from another request, or
after an API restart: nothing is lost, and nothing is written to Plane without that resume.

## Migrations, an explicit step

The schema evolves with Alembic. Migrations are run by **`make migrate`** (called by `make setup`), never at
container startup:

- a failing migration stops in the terminal with its error, instead of sending the API into a restart loop;
- the API never changes a schema behind the PO's back, for example on a restored demo state;
- there is only one author of schema changes.

`make migrate` also applies the checkpointer's tables, which LangGraph versions itself.

## Measurements

| Check (`make db-check`, from the API container) | Result |
|---|---|
| Schema up to date and identical to the models | yes (`alembic check`) |
| Loading the model from the volume | ~2 s, ~1 GB of memory |
| Embedding one feedback item of about 100 words | 0.4 to 0.6 s |
| Embedding 10 feedback items | 4.5 to 5.8 s |
| The dataset's 273 feedback items | 108 s, one text per call, paid once at seeding or demo preparation (the [spike](/legacy/foundations/spikes/) had measured 75 s directly on the machine, outside any container) |
| Search for « problème d'export du Gantt » (Gantt export problem) over 3 feedback items | both Gantt feedback items on top (distance 0.32 and 0.40, versus 0.86) |
| Graph paused, read back by a new connection, then resumed | yes |
| Startup without network, model in the volume | works; without the volume: clear error in 0.6 s |
