---
title: Architecture
description: What the console's Architecture page shows, how to read the state of each service, and where the graphs are drawn.
sidebar:
  order: 20
---

"Architecture" is the console's home page, at `/console`. It lists every service of the stack as a card with a live status, so the operator sees at a glance whether the stack is healthy and which model is the environment default. It only reads: no button on it writes data.

<!-- screen: console-architecture.png -->

## What the Architecture page shows

The page calls `GET /system/overview` once at load and again every 10 seconds. The API probes every component at once, each with a 4-second limit, so one slow service never blocks the page.

| Element | What it shows |
|---|---|
| Title "Architecture" | The page, with the line "Browser → Traefik → copilot-web / copilot-api → Postgres · silo · Mailpit · Plane · LLM. Live, every 10 s." |
| Status counts | One count per status: ok, degraded, down, planned (a coloured dot, the number, the word). |
| Refresh clock | A spinning icon while the page refetches, then the time of the last refresh. |
| Link "Environment default: `<provider>` · models in Settings" | Names the provider used by graphs that have no choice of their own; opens "Assignments" ([Assignments](/console/assignments/)). |
| Buttons "Fold all" and "Open all" | Fold or open every block below. |
| Blocks | Six foldable blocks of service cards (next section). |

While the first answer is awaited, eight grey placeholders stand in for the cards. When the API cannot answer, the page shows the red line "Could not load: `<error message>`".

Each block remembers whether it is folded in the browser (local storage, key `po-copilot.console.arch.v1`), per browser. A folded block shows its title and one line of counts, for example "4 components · 3 ok · 1 down"; an open block shows its title and a short description. A block with no component is not drawn.

## Services and their state

The six blocks and the cards they hold:

| Block | Description line | Cards |
|---|---|---|
| "Edge" | How requests get in | Traefik, the only HTTP entry point. |
| "Published sites" | What is published outside, on Cloudflare: the docs site and the Cadenza wiki | The docs site, the Cadenza wiki. |
| "Applications" | Our two services | copilot-web (the Next.js UI, product screens and this console), copilot-api (FastAPI and LangGraph), and Prefect (scheduled flows), listed with the status `planned`. |
| "Data" | Relational and vector store, object storage | Postgres + pgvector, silo (S3 storage shared with Plane), the Storage client (the `s3` and `local` backends). |
| "Integrations" | The PO's real tools: inbox and backlog | Mailpit, Plane, and BookStack (product wiki), listed with the status `planned`. |
| "AI" | Chat models (one per graph, chosen in Settings → Assignments), embeddings | Embeddings, the self-hosted model, the Mistral API. |

A card shows a status dot and the component name, an optional version badge, the role in one line, then its facts and a link to the service when it has an address.

The status values are:

| Status | Meaning |
|---|---|
| `ok` | The probe succeeded. |
| `degraded` | The service answers but something is off: Traefik reports router errors or warnings, pgvector is missing in Postgres, the Plane key is refused or setup is unfinished, a published site answers with an unexpected HTTP code, a model provider is misconfigured or its model is missing. |
| `down` | The probe failed or timed out. The card shows an `error` line in red with the exception. |
| `planned` | The component is listed on the map but is not deployed in the stack. Its card is dimmed and shows no probe result. |

The facts on a card depend on the service:

| Card | Facts it shows |
|---|---|
| Traefik | Version, number of HTTP routers, count of errors and warnings. |
| Postgres + pgvector | Latency, version, pgvector state. |
| silo (S3) | Version, the two buckets: uploads (Plane) and ours. |
| Mailpit | Version, messages, unread, messages tagged for Plane. |
| Plane | Version, workspace, whether the API key is valid, number of projects, the last webhook received since the API started. |
| Storage client | The active backend and the health of each backend. |
| Embeddings | Backend (model server or in process), model, vector dimension; for the in-process backend, the model files in the volume and whether the model is loaded. |
| Self-hosted model | A name made of where it runs followed by "self-hosted", the model, its health, and "active: yes" when it is the environment default. |
| Mistral API | The model, its health, and "active: yes" when it is the default. Calls to this cloud provider are masked. |
| Published sites | Link to the site and its access: "public", "Cloudflare Access (login)" or "HTTP `<code>`". |

The self-hosted model is a self-hosted OpenAI-compatible model server (LM Studio on a Mac mini in the demo).

## Where the graphs are drawn

The Architecture page draws no graph. A graph (one LangGraph program of René) is drawn on two other pages, both from the compiled graph itself, so the picture cannot differ from the code:

- the Graph tab of each pipeline stage page ([Pipeline stages](/console/pipeline/)), for the graph that stage runs;
- the Graphs tab of "Runs" ([Runs](/console/runs/)), for every graph, including stories, bug sheets (`bug_sheet`), the guided analysis (`guided_analysis`), assistant, changes, and the two console tools.

The "AI" block ties the map to the graphs: the line "Environment default" names the provider a graph uses when no model is chosen for it, and each graph's own choice is made on "Assignments".

Source: `web/app/console/page.tsx`, `web/app/console/_components/system-overview.tsx`, `web/app/console/_components/published-sites.tsx`, `web/app/console/_components/status.tsx`, `web/app/console/_components/fold.tsx`, `api/app/platform/system.py` (endpoint `GET /system/overview`)
