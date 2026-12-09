---
title: Knowledge index
description: What the knowledge index holds, how to see whether it is up to date and rebuild it from the console, and how to check it with make.
sidebar:
  order: 50
---

"Knowledge index" (`/console/pipeline/knowledge`) is the second input of René's pipeline: what is written down, as opposed to what customers write. The knowledge index is a table of sections cut from two public sites, each section stored with a vector and a full-text entry, so that René can search them. The analysis reads it to ground a need in the Cadenza documentation, and René's chat reads it to answer method and product questions. The page has one action, "Rebuild", and follows the layout of every stage page ([Pipeline stages](/console/pipeline/)) with one tab, "Runs".

The page title reads "Knowledge index" and its line reads "René's second input: what is written down, the Cadenza wiki and the docs site."

## What the knowledge index holds

Exactly two folders are indexed, both published on a public site:

| Source | Folder | Language |
|---|---|---|
| The Cadenza wiki | `seed/docs` | French |
| The docs site | `docs/site/src/content/docs` | English at the root, French under `fr/` |

Nothing else is indexed: no internal planning documents, no dataset files, no prompts. Each page is cut into sections at its headings. A section is identified by its source, language, page and anchor, and it is re-embedded only when its content hash changes. The embedder is the configured one (EmbeddingGemma on the self-hosted model server, or in the API process); a cloud API never computes an embedding.

The cell shows the number "03", the button "Rebuild", and the line "no LLM · EmbeddingGemma, in process" where other cells show a model. Its blurb reads "The Cadenza wiki and the docs site, cut into sections; only new or changed ones are embedded, in process. Also refreshed at API start-up."

## Reading the index status

Above its last run, the cell shows a status line with a coloured dot. The page reads `GET /console/knowledge/status` when it opens, every 30 seconds, and whenever a run ends. The call compares the hashes of the sources with the table and loads no model.

| Line | Dot | Meaning |
|---|---|---|
| "up to date · `<n>` sections from `<p>` pages" | green | Every section of the sources has its row, none is changed or left over. |
| "`<a>` stale, `<b>` missing, `<c>` orphan · rebuild · embeds `<n>`" | amber | A stale section changed or only moved; a missing one has no row yet; an orphan row has no section in the sources. "embeds `<n>`" is the number of vectors a rebuild computes. While a rebuild runs, "rebuild" reads "rebuilding". |
| "unavailable · `<reason>`" | red | The sources are not mounted, the table is not migrated, or the database is down. |
| "status: checking…" | pulsing grey | The first answer is awaited. |
| "status unknown: the API did not answer" | pulsing grey | The status call failed. |

Under the status, the last run line shows its dot, its key, its age and duration, and a summary such as "`<n>` sections, +`<added>`, ~`<updated>`, −`<removed>`, `<n>` embedded". The status call also returns the last rebuild whoever ran it, from the console, from `make` or at start-up.

## Rebuild

"Rebuild" re-reads the two folders and brings the index in line with them.

- Button: "Rebuild" (an icon and the word; "Running" with a spinner while it runs, "Starting" while the request is sent). It starts at once, with no confirmation.
- Writes: sections and their vectors in the knowledge index. Only new or changed sections are embedded; a section that only moved is rewritten and keeps its vector; a section that is gone from the sources is deleted; the rest is untouched. No chat model is called.
- Endpoint: `POST /console/knowledge/run` answers HTTP 202 with the run id, `GET /console/knowledge/run` says whether the last rebuild still runs.
- Refusal: HTTP 409 "a `<graph>` run is going on: rebuild once it is done" while any other pipeline action runs, because the rebuild shares the embedder with the analysis.

The live view shows three steps: `read_sections` (the pages read and cut), `embed_sections` (the new and changed sections embedded) and `save_sections` (one transaction writes the result). All vectors are computed before the single write: when the embedder fails, for example with the model server off, the step `embed_sections` fails, the run is closed with its error, and the index stays as it was.

The result line reads "`<chunks>` sections from `<pages>` pages in `<s>` s, `<n>` embedded." followed by "added +`<n>`", "updated ~`<n>`" (changed and moved sections), "removed −`<n>`" and "unchanged `<n>`".

The index also refreshes by itself when the API starts, if the setting `KNOWLEDGE_REFRESH_ON_START` is on (it is in the stack): a background task reads the status and, only when a section is stale, missing or orphan, starts the same rebuild, which then shows on this page like any run. A missing table or missing sources are logged and skipped.

## Checking the knowledge index

A check reads the index against the pages as they are, changes nothing, and fails on any stale, missing or orphan row. It has two forms:

| Form | How |
|---|---|
| Console | The "Knowledge index" check on "Utilities" ([Utilities](/console/utilities/)). |
| Make | `make knowledge-check` runs it inside the API container and exits with a non-zero status when the index is stale. |

Two other targets belong to the index. `make knowledge-index` runs the same rebuild as the button and records it as a run, so the console shows it as the last rebuild. `make knowledge-eval` measures recall at 5 on a set of gold queries, with cosine only, full text only and both together; it reads only and calls no model.

Source: `web/app/console/pipeline/knowledge/page.tsx`, `web/app/console/runs/runner.tsx`, `web/app/console/runs/actions.ts`, `api/app/console/knowledge.py`, `api/app/retrieval/knowledge.py`, `Makefile`, endpoints `POST /console/knowledge/run`, `GET /console/knowledge/run`, `GET /console/knowledge/status`
