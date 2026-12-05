---
title: The knowledge index
description: "René's second input: the Cadenza wiki and this site, cut into sections, embedded inside the stack, kept in step with its sources by hash, and searched by meaning."
---

René works from **two inputs**. The feedback says what customers write; the knowledge index says what is written
down: about Cadenza's product (its modules, their known limits, the release notes) in the Cadenza wiki, and about
René himself (his method, his decisions) on this site. The feedback is collected by the ingest graph; the knowledge
index is built from the two sites, cut into sections, each stored once with its vector.

:::note[Built, not yet read by René]
The index is built, measured and kept fresh (this page). Nothing in René reads it yet. Two readers come next: the
assistant's search tools, so that René answers « can the Gantt be exported to PDF? » or « how is RICE computed? »
from a page he cites rather than from memory, and the analysis, which will check a request against what the
product already does.
:::

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The knowledge index, from the two sites to René
  accDescr: The Cadenza wiki and this site are cut into sections. Each section's fingerprint is compared with the table; only new or changed sections are embedded, inside copilot-api, then written to the knowledge_chunk table in one transaction. The assistant's search tools and the analysis will read it; neither does yet.
  wiki[Cadenza wiki<br/>French]
  site[This site<br/>English and French]
  cut[Cut into sections<br/>fingerprints compared]
  embed[Embed what changed<br/>inside copilot-api]
  table[knowledge_chunk<br/>one row per section]
  tools[Assistant's search tools<br/>next]
  analysis[Analysis<br/>next]
  wiki --> cut
  site --> cut
  cut --> embed --> table
  table -.-> tools
  table -.-> analysis
  class wiki,site,table src
  class cut,embed,tools,analysis step
```

<figcaption>Two public sites in, one table out; only what changed costs a vector.</figcaption>
</figure>

## What is indexed, and what never is

Exactly two folders, both already published on a public site:

| Source | Language | Pages | Sections |
|---|---|---|---|
| The Cadenza wiki | French | 36 | 288 |
| This site | English | 22 | 270 |
| This site | French | 22 | 271 |

Nothing else, ever: not the repository's internal documents (plans, tasks, the project journal), not the feedback
dataset, not the prompts. Nothing in the index is less public than the two sites. The code reads only inside those two
folders and refuses a file that leads outside them (a link pointing elsewhere). An offline test builds a repository
with the internal files placed right next to the pages and proves that none of them is read; another runs over the
real repository and checks that every page found sits under one of the two folders.

## Sections and anchors

A whole page is too long to compare with a question, and a sentence too short to make sense alone. René cuts at the
level a person would cite:

- **One section per `##` heading**, carrying the page's title, so a section still reads on its own.
- **A long section is cut again.** Above about 350 words, at its `###` headings, then into whole paragraphs or list
  items of about equal size. A table or a code block is never cut. The median section is about 100 words.
- **One section per decision** on the [decisions](/decisions/) page.
- **What is not text is left out.** Components, imports and page wrappers go; a diagram leaves one line with its
  title; a link keeps its words.
- **A release note keeps how many days before the demo date it came out**, never a fixed date: its date is computed
  when it is read, from the demo clock.
- **Each section links to its heading on the public site**, with the exact id the site gives that heading (the same
  rule the site uses; checked against both built sites, no heading of the 80 pages missing). René will cite a
  section by opening the page at the right place.

A section is known by its source, language, page and anchor. That key never changes while the heading stays, so a
section keeps its id across rebuilds and a citation stays valid.

## Where the embeddings run

**Today: in the stack, inside copilot-api, on its CPU.** The model is EmbeddingGemma (`google/embeddinggemma-300m`,
768 dimensions, multilingual), run by `fastembed` on ONNX Runtime. Its files (about 1.2 GB) are downloaded once by
`make embeddings-pull` into the `copilot-models` volume, then loaded from that volume only: the API never fetches a
model, so the demo cannot stall on a download. One text per call, on purpose: a batch is padded to its longest text,
and on texts of mixed length the padding costs more than batching saves (measured on the feedback).

It is the **same model** as the feedback's: one vector space, so a customer message and a wiki section can be
compared directly. The analysis will rely on it.

Why there, and not elsewhere:

- **No text leaves for a cloud service** to be vectorized. Embeddings are never computed by a cloud API.
- **Independent of the chat model.** Switching between the self-hosted model and the cloud API in Settings changes
  nothing here: no re-embedding, and the index keeps working when the model server is off.
- **Deterministic.** The same files give the same vectors; the tests use a fake, word-hashing model, with no download
  and no network.

What it costs, measured live on 2026-12-05 on a laptop CPU:

| Rebuild | Sections embedded | Time |
|---|---|---|
| First full build | 827 | 17 min 31 s |
| After a docs edit (2 sections added, 18 updated) | 4 (the 16 others had only moved) | 10.4 s |
| Nothing changed | 0 (the model is not even loaded) | 0.1 s |

The first build is paid once; after that a change costs seconds. The table is part of the
[demo state](/foundations/demo-state/), so a restored demo never rebuilds from scratch.

**The direction: the self-hosted model server.** The model server we run (the Mac mini today, any server we run
tomorrow) is where embeddings belong in the longer run: the usual way to serve models, and the owner's stated goal.
For now they stay in the stack. The move is not done; it would take three things:

1. serving the same model on that server;
2. one full re-embedding of the feedback and of the index, because vectors made by another runtime are not
   interchangeable with these;
3. an ingest that copes with the server being off (today it never depends on it).

A separate embedding worker inside the stack is an alternative, if the API's CPU ever becomes the bottleneck. A cloud
embedding API is not an option, at any scale.

**The model is fixed by the schema.** The column is `vector(768)`: changing the model is a database migration plus a
full re-embedding, never a setting.

## How changes are handled

Each section carries a **fingerprint** (a hash) of what its vector is made of: the page title, the heading and the
text. A rebuild reads the two sites, cuts them, and compares each section with its row:

| The section | What the rebuild does |
|---|---|
| is new | embeds it and inserts it |
| changed (title, heading or text) | embeds it again, keeps its id |
| only moved (its position, its link) | rewrites the row, keeps its vector |
| is gone | deletes its row |
| is unchanged | nothing |

All of it in **one transaction**: a rebuild that fails half-way leaves the index as it was.

**Nobody has to think about it.** The rebuild runs:

- **at API start-up**, in the background, only when a section is stale, missing or orphaned. With nothing changed it
  starts no run and loads no model. It never delays start-up or the health check, and a missing table (before
  `make migrate`) or missing sources are logged and skipped. It is recorded as a run like any other, so the console
  shows it. It is on in the stack and off in the tests (`KNOWLEDGE_REFRESH_ON_START`);
- **from the developer console**, whose runner shows the knowledge index next to the feedback as René's second
  input, with its status (« up to date · 829 sections from 80 pages », or « 2 stale, 1 missing · rebuild ») and its
  last rebuild; the *Rebuild* button follows the run live, step by step: `read_sections`, `embed_sections`,
  `save_sections`;
- **by hand**: `make knowledge-index`.

`make knowledge-check` (and the console's « Knowledge index » check) fails on any stale, missing or orphaned
section. There is no file watcher and no extra service: a docs edit is picked up at the next start of the API, or by
the button. A rebuild waits for any other run to end (the API refuses it with HTTP 409 meanwhile).

## Search by meaning

A question is looked up in **one site and one language** at a time; the caller chooses. The question becomes a
vector, with the model's prompt for queries, and the closest sections by cosine distance come back, even when they use
other words than the question. A hit carries its page title, its heading, an excerpt of at most 700 characters and
the link to its heading on the public site.

**Measured before deciding.** 19 questions written in the PO's words, each with the sections that answer it, were
searched three ways on the live index (`make knowledge-eval`, 2026-12-05):

| Mode | Recall at 5 | Mean reciprocal rank |
|---|---|---|
| **By meaning (cosine)** | **100 %** | **0.84** |
| By words (Postgres full text, any word, stemmed) | 68 % | 0.58 |
| Both, merged by rank (hybrid) | 89 % | 0.73 |

With the accents removed from the French questions, full text falls to 64 % and hybrid to 86 %.

**Decision: search by meaning alone.** The rule was set before measuring: the words half stays only if the
combination beats meaning alone. It does not: a word search on any of the question's words brings noise, which pushes
right sections out of the top five (on the enterprise service level and the API quota, for example). The full-text
column and the other two modes stay: they cost nothing, and the evaluation measures them again as the sources and the
questions grow. At about 830 rows Postgres compares the question with every row of the site and language asked,
exactly; an approximate index only matters at a much larger size. See [ADR-052](/decisions/) and the
[data layer](/foundations/data/#knowledge-index).
