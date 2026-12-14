---
title: "API"
description: "The API's OpenAPI page and the routes of each package."
sidebar:
  order: 170
---

This page says where to find the API's complete route list and how the routes are grouped in the code. It is written for developers. The API is a FastAPI application that serves the web app, the developer console and the assistant. The list of routes is generated from the code, so it is the reference for parameters and response shapes; this page only maps the groups.

## The OpenAPI page

FastAPI publishes the API's description at `/openapi.json` and an interactive page at `/docs`. In the stack the API sits behind the `/api` prefix of the web host, which the reverse proxy strips before the request reaches the application, so the page is at `/api/docs` and the description at `/api/openapi.json`. The page lists every route with its parameters, its response model and a try-it form; the models are Pydantic classes, so the same definitions validate requests, shape responses and generate this description.

Every request names its person: the `Remote-User` header the gate sets, or `local` when the gate is off. The activity feed records who did what from it. `GET /me` returns that person as the account menu shows them: `username`, `name`, `email`, `groups`, `gated` and `can_act` (whether they may act in the console). The gate's headers are read from the raw request and are not part of the OpenAPI description; one sent twice is refused with 400. The reverse proxy deletes any such header a client sends before the gate sets its own. See [Sign-in, sessions and roles](/core/sign-in/).

Two guards apply to the whole application. The **write guard** refuses a write (POST, PUT, PATCH, DELETE) that has no signed-in person (403 `session_required`) or that does not come from René's own pages (403 `origin`). The **console guard** (`require_admin_to_write`) lets every signed-in person read the console's routes but lets only an administrator write to them; run launches (`POST /analysis/run`, `POST /ingest/run`), `PUT /storage/active` and `POST /simulate/inject` are administrators' too.

## Routes by package

Each route group lives in its domain package under `api/app/`. The router is declared next to the code that serves it, and `main.py` only includes them.

| Prefix | Package | Reads or writes |
|---|---|---|
| `/health`, `/health/live`, `/health/llm`, `/health/storage`, `/system/overview`, `/system/links` | `platform` | Reads; `GET /health/live` only says the process answers; `PUT /storage/active` switches the storage backend (administrators) |
| `/auth/*`, `/me` | `auth`, `activity` | The gate: `POST /auth/sign-in`, `POST /auth/sign-out`, `GET /auth/session`, `GET /auth/forward`; the signed-in person |
| `/live/work`, `/live/stream` | `live` | René live: the work log's snapshot and its event stream (see [René live](/core/live/)) |
| `/feedback`, `/feedback/{id}`, `/feed`, `/feed/counts`, `/feed/seen`, `/insights/summary`, `/home/since`, `/triage`, `/themes`, `/themes/{id}`, `/requests`, `/requests/{id}`, `/requests/{id}/evidence` | `screens` | Reads, built by code for the web app's screens; `PUT /feed/seen` records what the PO has opened; `POST /digest/send` sends the weekly digest |
| `/flux/sample/*` | `seedgen` | Flux's test feedback: `GET /flux/sample/options`, `/draw`, `/preview`, `GET`, `POST` and `DELETE /flux/sample`, `POST /flux/sample/write` and `/send` |
| `/strategy`, `/prioritize`, `/prioritize/preview`, `/prioritize/run`, `/prioritize/explain/{id}` | `prioritization` | The plan and the what-if are code; the run and the explanation start a graph |
| `/backlog`, `/webhooks/plane`, `/debug/webhooks` | `backlog` | Reads the Plane backlog view; receives Plane's signed webhooks and shows the last ones |
| `/ingest/run` | `ingest` | `POST` starts the ingest graph, `GET` reads its state |
| `/analysis/run`, `/analysis/guided/*`, `/runs/{id}/trace` | `analysis` | `GET` and `POST /analysis/run`; the guided analysis (`GET /analysis/guided`, `POST` on `start`, `resume` and `decision`); the panel's routes card (`GET /analysis/routes/{feedback_id}`: code's route for each need of one feedback, no model call, nothing written); the trace of a run |
| `/stories`, `/stories/draft`, `/stories/{id}`, `/stories/{id}/resume`, `/stories/{id}/push`, `/stories/{id}/restore`, `/stories/batch`, `/stories/batch/{run_id}` | `stories` | Drafts (with `another: true` for one more draft), lists, resumes (the PO's decision: approve, set aside, take back, regenerate, edit), pushes, soft-deletes (`DELETE`) and restores stories; the batch of drafts |
| `/bugs/sheets/*` | `bugs` | Bug sheets: see [Bug sheets](/core/bugs/) |
| `/changes`, `/changes/preview`, `/changes/{id}/undo`, `/changes/fate`, `/proposals/{id}`, `/proposals/{id}/decision` | `changes` | The PO's operations, with preview and undo, and the decisions on René's proposals. A rename is an operation: `POST /changes` with `{operation: "rename", …}` |
| `/assistant/*` | `assistant`, `screens` | Threads (listed, renamed, deleted, per person), messages, the event stream of a turn, `DELETE …/turn`, the thread's subject (`GET` and `PUT …/focus`), the loaded skill (`POST` and `DELETE …/skill`), `GET /assistant/skills`, references (`GET /assistant/refs`) and the `@` picker |
| `/knowledge/chunks/{id}` | `retrieval` | Reads one indexed section for a citation chip |
| `/simulate`, `/simulate/inject` | `simulator` | Adds simulated feedback to the sources, for demos (injection: administrators) |
| `/activity/stream` | `activity` | The live stream of who did what, and what the open chat hears |
| `/console/llm/*`, `/console/providers`, `/console/models` | `console`, `kit` | Providers (list, add, change, remove, key, connection test), the model catalog (add, change, verify), `GET /console/llm/needs`, `/quirks`, `/model-file`; the model per graph |
| `/console/*` | `console` and the developer packages | The developer console: graphs, runs, prompts, system prompts, evals, bench sessions and results, question sets, generation, knowledge, checks, seed and reset |

The console routes are the largest group. They are for operators and developers, not for the product's screens, and they are documented in the console pages of this site.

Two conventions hold across the groups. A route that starts a graph answers with the run's id and the graph's state, and the run can be followed in the trace. A route that changes the PO's data goes through the changes service, so it can be previewed and undone (see [Changes and undo](/core/changes/)).

## Related

- [Graphs](/core/graphs/): the runs these routes start and how a run is recorded.
- [Changes](/core/changes/): the write path of the PO's edits.
- [The assistant](/core/assistant/): the threads and event stream behind `/assistant/*`.
- [Stack](/core/stack/): the proxy and the services around the API.
