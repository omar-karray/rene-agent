---
title: The developer console
description: What the developer console is, where each of its pages is, and which of its buttons write data.
sidebar:
  order: 10
---

The developer console is the operator's tool for René. It sits beside the product, not inside it: the Product Owner works in René's screens, while whoever runs the stack, re-runs the pipeline or reads a model call works in the console. It is served by the same web app as the product, at `/console` (for example `http://copilot.localhost/console`), it is English only, and it reads and writes through the API's `/console/*` routes and a few product routes.

## What the developer console is

The console answers three questions at any moment: what is the stack doing, what did a run do step by step, and which model answers which graph. A graph is one LangGraph program of René (ingest, analyze, prioritize, stories, assistant and others); a run is one recorded execution of a graph.

The top bar carries, from left to right:

- the mark "René / console" with a dashed tag "dev · local";
- the sections of the console (next section);
- a link "Open René" that opens the product in a new tab;
- the theme menu and the account's avatar: signed in, the person's initials; its menu shows the name, e-mail and role ("Administrator", "Reviewer" or "Member"), "Settings" (it opens Assignments) and "Sign out". On an ungated local stack the menu reads "Local session" and "Sign out" only opens René's sign-in page, since there is no session to end. An administrator also gets "Activity panel", which turns the activity window on or off for this browser (see [Activity](/console/activity/)). A reviewer also sees a "Read-only" chip just before the avatar.

Below 1024 px the sections collapse into one menu (button label "Console sections") with the same groups.

## The navigation

Each section is a link or a menu. The first group of "Pipeline" holds the four stages in the order the data flows.

| Section | Item | Address | What the page does |
|---|---|---|---|
| (link) | "Architecture" | `/console` | Live state of every service. See [Architecture](/console/architecture/). |
| "Pipeline" | "Ingest" | `/console/pipeline/ingest` | Loads the seed dataset and collects feedback from the four channels. See [Ingest](/console/ingest/). |
| "Pipeline" | "Knowledge index" | `/console/pipeline/knowledge` | Rebuilds the index of the Cadenza wiki and the docs site. See [Knowledge index](/console/knowledge-index/). |
| "Pipeline" | "Analysis" | `/console/pipeline/analysis` | Resets and runs the analysis, shows what it derived. See [Analysis](/console/analysis/). |
| "Pipeline" | "Prioritize" | `/console/pipeline/prioritize` | Runs the prioritization of the requests. See [Prioritize](/console/prioritize/). |
| "Pipeline" | "Runs" | `/console/runs` | Every run of every graph, and the Graphs tab. See [Runs](/console/runs/). |
| "Pipeline" | "Activity" | `/console/activity` | The activity stream: who did what, when. See [Activity](/console/activity/). |
| "Pipeline" | "Utilities" | `/console/pipeline/utilities` | The stack's checks, the twins of the `make *-check` targets. See [Utilities](/console/utilities/). |
| "Agent" | "Assistant" | `/console/assistant` | René's chat in the console. See [Assistant](/console/assistant/). |
| "Agent" | "Prompts" | `/console/prompts` | The prompt files the graphs send. See [Prompts](/console/prompts/). |
| "Playground" | "Dataset generator" | `/console/generate` | Drafts fictional feedback from the Cadenza canon. See [Dataset generator](/console/dataset-generator/). |
| "Playground" | "Bench" | `/console/bench` | Question sets asked to René's chat on one model per session, scored by code and graded by the PO. See [Bench](/console/bench/) and [Question sets](/console/question-sets/). |
| "Settings" | "Providers" | `/console/settings/providers` | Where each model runs, its key and a connection test; add, edit and delete a provider. See [Providers](/console/providers/). |
| "Settings" | "Models" | `/console/settings/models` | The catalog of models and their verification. See [Models](/console/models/). |
| "Settings" | "Assignments" | `/console/settings/assignments` | Which model each graph calls. See [Assignments](/console/assignments/). |
| (button, right) | "Open René" | `/` | Opens the product in a new tab. |

"Playground" carries an amber mark, because its pages are developer tools outside René's own graphs. In the "Pipeline" menu a separator splits the four stages from "Runs", "Activity" and "Utilities".

## Redirects inside the console

Some addresses forward to the page that holds their content:

| Address | Forwards to |
|---|---|
| `/console/pipeline` | `/console/pipeline/ingest` (the first stage) |
| `/console/graphs` | `/console/runs?tab=graphs` (the Graphs tab of "Runs") |
| `/console/settings` | `/console/settings/assignments` |
| `/console/questions` | `/console/bench` |
| `/console/runs?tab=data` | `/console/pipeline/analysis?tab=data` (the Data tab of "Analysis") |

## Actions that write and actions that read

Reading a page never changes data. A button that writes says what it writes on its own page, and a confirmation dialog asks first when the action loads data into the PO's tools or erases data.

| Action | Where | Writes |
|---|---|---|
| "Run" on Seed (confirmed by "Load seed") | "Ingest" | The Cadenza dataset into the accounts table, storage, Mailpit and Plane. |
| "Run" on Ingest | "Ingest" | New rows in the feedback table, and archived payloads in storage. No model call. |
| "Rebuild" | "Knowledge index" | Sections and their vectors in the knowledge index. No chat model. |
| "Run" on Reset analysis | "Analysis" | Deletes what René derived and keeps the feedback. See [Reset analysis](/console/reset-analysis/). |
| "Run" on Analysis | "Analysis" | Readings, requests and themes, using the model provider. |
| "Run" on Prioritize | "Prioritize" | Impact assessments, RICE scores, MoSCoW proposals and the rank, using the model provider. |
| Checks | "Utilities" | Nothing durable: read-only rounds, plus one put, get and delete of a probe object for storage. |
| Model choice | "Assignments" and the graph cards | The model a graph calls on its next run (event `model.assigned`). |
| Add, edit, enable, disable or delete a provider; set or replace its key | "Providers" | The provider's row in the catalog; its key, sealed and never shown again. |
| Add, edit, verify or remove a model; import a model file | "Models" | The catalog of models (a verification stores its result with its date). |
| New session, launch, grade, delete | "Bench" | A session, its answers (each runs René for real), the PO's grades and notes. |

Everything else (the Runs tab, the Graph tabs, the Data tab, "Architecture", "Activity", "Prompts", and the Bench's results) reads. Only one pipeline action runs at a time: while one runs, every "Run" button waits, and the API answers HTTP 409 to a second start.

## Accounts and roles

The local stack is gated by default: `AUTH_GATE=on` in `.env`, René's own sign-in (see [Sign-in](/core/sign-in/)) and two accounts that `make env` generates, an administrator and a reviewer. With `AUTH_GATE=off` there is no sign-in: everyone is the local session, `local`, with every right. The loopback operations entry point acts as an administrator. With the gate on, a request that carries no signed-in user is anonymous and has no right to write.

Each signed-in person belongs to a group, which gives their role.

| Role | Group | What they can do in the console |
|---|---|---|
| "Administrator" | `admins` | Everything: every action, and the "Activity panel". |
| "Reviewer" | `reviewers` | Reads every page and figure; cannot launch or change anything from the console. |
| "Member" | no group | A signed-in person of neither group: no console write. |

### Read-only accounts

A reviewer sees every page and every figure; the console hides nothing. What they cannot use is greyed out, and hovering it reads "Admins only: this account is read-only". The top bar shows a "Read-only" chip before the avatar.

| A reviewer can | A reviewer cannot |
|---|---|
| Read every page: Architecture, the pipeline stages and their Data and Graph tabs, Runs and their model calls, Activity, Prompts, Providers, Models, Assignments, the knowledge index's status, the dataset generator's batches, the Bench's sessions, results and comparisons, the step evals and their reports. | Press "Run" on any pipeline stage (seed, ingest, knowledge index, reset, analysis, prioritize), or confirm a reset. |
| Ask René questions in the chat, on the "Assistant" page and in the product, with the model of their choice for their own turns. | Change a graph's model on "Assignments" or on a stage's card, or switch the storage backend. |
| Run the checks that only read: "Connectors", "Knowledge index" and "Privacy". | Run the "Model", "Storage" and "Database" checks: they call a model or write a probe. |
| Test a provider on "Providers" ("Test" reads the server's model list and writes nothing); export the model file. | Add, edit, enable, disable or delete a provider; set or replace a key; add, edit, verify or remove a model; import a model file. |
| Use Flux's « Recevoir un retour client » in the product (see [Dataset generator](/console/dataset-generator/)). | Generate a dataset, review or load a batch; generate, import, edit, resolve or duplicate a question set. |
| Export a Bench session (Markdown or JSON). | Create, delete, launch, stop or grade a Bench session, or edit its notes; launch or stop a step eval. |

The rule is enforced by the API, not only by the greyed buttons: a console action sent by a reviewer is refused with HTTP 403 and the message `read-only account: console actions are for admins`. The product's own screens are not restricted by this rule.

## What only make does

The API runs inside a container and never drives Docker, so a few actions exist only as `make` targets, run from the repository on the host:

| Target | What it does |
|---|---|
| `make up` | Builds and starts the whole stack (`docker compose up -d --build`). |
| `make demo-bake` | Snapshots the running stack as the golden demo state: both databases, Mailpit, storage and the demo clock. |
| `make demo-reset` | Restores the golden demo state, then prints the time and a health summary. |
| `make docs-deploy` | Builds, lints and deploys the docs site from the host. |
| `make nuke` | Stops the stack and deletes every data volume, after the operator types "nuke". |

Accounts and keys have their own targets:

| Target | What it does |
|---|---|
| `make user-add ACCOUNT=<username> GROUP=admins\|reviewers [NAME=…] [EMAIL=…]` | Creates a sign-in account. |
| `make user-passwd ACCOUNT=<username>` | Sets a new password (asked twice); the account's sessions end. |
| `make user-unlock ACCOUNT=<username>` | Lifts a sign-in lock after repeated failures. |
| `make users` | Lists the sign-in accounts (no password, no hash). |
| `make secrets-rotate` | Makes a new `SECRETS_KEY`, re-seals every console provider key, writes `.env` and restarts the API. |
| `make auth-activity HOST=<ssh-alias> [DAYS=7] [WHO=<user>] [LIMIT=50]` | Reads the sign-in attempts on the server over SSH: they are not in the activity feed. |

`make console` opens the console in the browser. The other targets that mirror a console button are named on the page of that button: `make seed`, `make ingest`, `make knowledge-index`, `make reanalyze`, `make analysis`.

Source: `web/app/console/_components/nav.tsx`, `web/components/account-menu.tsx`, `web/lib/account.ts`, `api/app/activity/roles.py`, `web/app/console/layout.tsx`, `web/app/console/runs/actions.ts`, `web/app/console/runs/runs-page.tsx`, `web/app/console/graphs/page.tsx`, `web/app/console/settings/page.tsx`, `web/app/console/pipeline/page.tsx`, `Makefile`
