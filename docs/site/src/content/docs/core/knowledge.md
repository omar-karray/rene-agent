---
title: "Knowledge index"
description: "What René indexes (this site and the Cadenza wiki), how he chunks and searches it, and how the docs reader works."
sidebar:
  order: 120
---

This page describes the knowledge index: the published pages René can search, how they are cut into sections, how a search runs and how the index is kept in step with its sources. It is written for developers. Two consumers read it through one service, so they cannot disagree on what the documentation says: René's chat tools (`search`, `get_items` on a section) and the grounding stage of the analysis, which checks each need against the Cadenza wiki.

## What is indexed

Exactly two folders are indexed, both published on a public site:

| Source | Folder | Language |
|---|---|---|
| The Cadenza wiki | `seed/docs/` | French |
| This documentation site | `docs/site/src/content/docs/` | English at the root, French under `fr/` |

Nothing else is read: not the project's internal documents, not the dataset, not the prompts. The indexer reads only below those two roots and refuses a file that resolves outside them (a symlink); a test proves the internal files cannot be reached.

The index is the table `knowledge_chunk`. Its natural key is `(source, lang, page_slug, anchor)`, so a section keeps its id while it exists and a citation stays valid across re-indexes.

## Chunking

A page becomes self-contained sections, by pure code in `api/app/retrieval/chunking.py`, in this order:

1. The front matter is parsed and dropped; its `title` is the page title. A release note's offset from the demo clock goes into the chunk's metadata, never a date.
2. MDX is stripped: `import` and `export` lines, components, HTML wrappers, aside markers (which keep their title). A link keeps its words, not its URL. A Mermaid block becomes one line naming the diagram, since a diagram's source is not prose. Other code blocks stay whole, and a `#` inside one is never a heading.
3. Sections: the text before the first `##` (the page's opening), then one section per `##`. A section over 350 words is split at its `###` headings, and a part still too long into runs of whole paragraphs of about equal size. A paragraph, a table or a code block is never cut.

Each chunk links to the published page: its fragment is the id the site gives the heading, computed as the site's Markdown renderer does. A hash of what the chunk's vector is computed from decides whether it is embedded again.

## Search

One search covers one source and one language. A hit carries its id, the page title, the heading, an excerpt of at most 700 characters, its public URL, its rank and both halves' scores.

- **Cosine, the default.** The query is embedded as a query (the embedding model is asymmetric: sections are documents) and compared with the section vectors by cosine distance on the HNSW index. Cosine alone is the default because it measured best on the gold queries of `make knowledge-eval`.
- **Full text and hybrid.** Two other modes exist for the evaluation: Postgres full text over the title and text, and a hybrid that fuses both rankings by Reciprocal Rank Fusion with `k = 60`, so no score scale has to be tuned.

**French first.** René searches this site in French: the PO writes French, and every page has a French twin, so the French section shares the question's own words. English is searched only when the French index holds no section for the query, and the result then says so. The wiki is French only.

When the model server is off, the query cannot be embedded: René's tools tell the PO that search by meaning is unavailable, and the grounding stage stops the run.

## The docs reader and key rewriting

René's tools read the index through `api/app/assistant/tools/readers/knowledge.py`. A search returns at most 5 sections by default, the depth the search was measured at; a section read whole (`get_items` on `wiki:<n>` or `doc:<n>`) gives its text up to 2,500 characters, its page and the other sections of its page by key and heading. Each section's public page link is for the PO's chip, which opens it in a new tab; the model never reads it.

**Rewriting object keys.** A published page may quote keys, such as `REQ-<n>` or `CAD-<n>`, as examples. The reader treats them as follows:

- A key whose object exists in today's data joins the result's references, so the answer may cite it and its chip opens the live object.
- Any other key is rewritten so that it stops being a key, for example « REQ n°<n> (non retrouvé dans les données) », so the model cannot cite one the answer check would refuse.
- A seed backlog id such as `BL-<n>`, which the wiki writes, is mapped through the backlog snapshot to the item's `CAD-<n>` key when it exists, and rewritten as not found otherwise.
- A run's key is never looked up.

This applies wherever a reader renders knowledge text: searches, a section read, a need's grounding reason, a module's limits. Pages therefore name objects by title, and show a key format only as a placeholder.

**Security.** Even a published page is text the model reads. Every text goes through the same defusing and size cap as customer text, inside `<donnees_outil>`, an e-mail address is replaced even on a published page, and both knowledge tools count as reading untrusted text.

## Rebuilding

The indexer compares each chunk with its row by the natural key. A chunk whose hash changed, or a new one, is embedded by the configured embedder; one that only moved is rewritten without a new vector; a row whose section is gone is deleted; the rest is untouched. Every vector is computed before the one write transaction, so a run whose embedder fails leaves the index as it was.

| How | What |
|---|---|
| `make knowledge-index` | Rebuilds the index from the container, recorded as a `knowledge` run with steps `read_sections`, `embed_sections` and `save_sections` |
| The console's knowledge card | The same rebuild, followed live |
| Start-up refresh | When `KNOWLEDGE_REFRESH_ON_START` is on, as in the stack, the API reads the state at start and rebuilds only if a section is stale, missing or orphan; nothing changed means no run |
| `make knowledge-check` | Fails on any stale, missing or orphan row |
| `make embeddings-reembed` | Recomputes every vector, the sections' included, after a change of embedding runtime |

There is no file watcher: a docs edit is picked up at the next start, or by the console's button.

## Related

- [Models and providers](/core/models/): the embedding model and its two runtimes.
- [The analysis graph](/core/analysis/): grounding reads the wiki through this index.
- [This site](/core/docs-site/): how the pages René reads are written.
- [Commands](/core/commands/): the knowledge targets.
