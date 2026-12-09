---
title: "Architecture"
description: "The Architecture page of the console: services, their state and the graphs on the map."
sidebar:
  order: 20
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## What the page shows

<!-- to write: overview -->

## Services and their state

<!-- to write: states -->

## Graphs on the map

<!-- to write: the graphs -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Three places tell whether the stack is ready for a run: the **Architecture** page for every service, the
**Knowledge index** card of the runner for René's second input, and the **Checks** under the runner for a real round
trip through each part.

#### The Architecture page

The Architecture page (`/console`) draws the stack as cards, one per component, grouped by layer and refreshed every
ten seconds: Edge (Traefik, the only HTTP entry point), Published sites (this site and the Cadenza wiki), Applications
(the web app and the API), Data (Postgres with pgvector, the S3 object storage, our storage client), Integrations
(Mailpit, Plane) and AI (the chat model providers and the embeddings). Each card has a status (ok, degraded, down,
planned), its latency and version where they apply, and a few details read by the probe (counts, never secrets or
customer text). Components not built yet are listed as « planned », so the page is also a map of what is left. Each
group folds, and the page remembers it.

Underneath, `GET /system/overview` (`api/app/platform/system.py`) runs one probe per component concurrently, each with its
own short timeout: one slow service turns its own card « down » and never blocks the page.

##### The model switch

At the top right, the switch sets the **active chat model** for the whole product at run time, without a restart:
the self-hosted model, the cloud model, or Replay (recorded answers, an offline fallback). The provider is a setting,
not part of René's design. The cloud model shows on its card as « behind PII redaction »: René's agent refuses it
until personal data is masked, and the runner refuses Analysis and Prioritize on it (see [Runs](/console/runs/)).

##### The Embeddings card

Embeddings turn a feedback, a need or a documentation section into a vector for search by meaning. They are made by
EmbeddingGemma (768 dimensions) on the self-hosted model server by default, or inside the API as a fallback; never by
a cloud API ([ADR-055](/core/)). The card says which runtime is configured and probes it: on the model
server, it asks the server whether the model answers (ok, degraded, or down if the server is out of reach); in
process, it checks that the model's files are in the volume and whether this process has loaded them. With the
server down, an analysis saves its readings without vectors and stops before grouping; the next run embeds them
first.

#### The knowledge index card

The Knowledge index is René's second input: the Cadenza wiki and this documentation site, cut into sections and
embedded, so René can quote what is written down ([ADR-052](/core/)). Its card in the runner shows a status
line read by the API from the pages' hashes, with no model loaded and no vector read
(`GET /console/knowledge/status`):

- « up to date · 829 sections from 80 pages » (the figures are an example), or
- what a rebuild would do: « 2 stale, 1 missing · rebuild », with how many sections it would embed.

« Rebuild » starts a run with three steps, `read_sections`, `embed_sections` (only the new and changed sections) and
`save_sections` (one transaction), followed live like the other runs. If the embedder fails, the run fails and the
index is left as it was. The index also refreshes itself when the API starts, only if a section changed; there is no
file watcher. Code: `api/app/console/knowledge.py`, the indexing in `api/app/retrieval/knowledge.py`.

#### Checks

Under the runner, five self-checks run the same Python as their `make` target, inside the API, and answer in seconds
with a pass/fail list:

| Check | `make` target | What it does |
|---|---|---|
| Model | `llm-check` | Every provider's health, then one real structured call on the active one, on fictional text |
| Connectors | `connectors-check` | A read-only round of the Plane and Mailpit clients: projects, work items, intake, support mail |
| Storage | `storage-check` | Both storage backends' health, then a put, get, list and delete round trip on the active one |
| Database | `db-check` | Schema at the latest migration, the embedding model, vectors inserted then rolled back, the vector index, a checkpoint paused and resumed |
| Knowledge index | `knowledge-check` | The wiki and site pages read now against the index (stale, missing, orphan sections), and one full-text probe |

Each line says what was checked, how long it took, and whether a failure is blocking. The last report of each check
since the API started is kept in memory; a check is not a run and has no row in the history. The Model check waits
while a run uses the model. Commands that drive Docker (`make up`, `demo-bake`, `demo-reset`, deploys) stay in
`make` only: the API runs in a container and never drives Docker. Code: `api/app/console/checks.py`.
