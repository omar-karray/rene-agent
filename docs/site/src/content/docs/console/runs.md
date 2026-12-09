---
title: "Runs and graphs"
description: "How to browse run history, inspect a run's nodes and model calls, and read the graphs."
sidebar:
  order: 90
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## Run history

<!-- to write: the Runs tab -->

## A run's nodes

<!-- to write: node view -->

## The call log

<!-- to write: each model call, rendered instructions -->

## Liveness

<!-- to write: how a stuck run is told -->

## The Graphs tab

<!-- to write: the graphs -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The Runs page (`/console/runs`) is where the pipeline is started and watched. From top to bottom: the **runner**,
the **live view** of the run in progress, the **checks** (see [System](/console/architecture/#checks)), the comparison with
the previous run (see [Reset and compare](/console/reset-analysis/)), then three tabs: **Runs** (the history),
**Graphs** (see [Graphs](/console/runs/)) and **Data**. The open tab is in the address (`?tab=`), so a view can be
linked.

#### The runner

The runner lays out the pipeline as René's two inputs, then what is built on them:

| Group | Action | What it does | Model |
|---|---|---|---|
| Feedback | **Seed** | Writes the fictional Cadenza dataset into the channels (accounts, storage, Mailpit, Plane), like `make seed`. Asks first; a re-run creates nothing. | no |
| Feedback | **Ingest** | Reads the four channels (Mailpit, Plane intake and comments, in-app drops) into the feedback table. A re-run adds nothing. | no |
| Knowledge | **Knowledge index** → « Rebuild » | Cuts the Cadenza wiki and this site into sections and embeds only the new or changed ones. | embeddings only |
| Built on them | **Reset analysis** | Clears what René derived, keeps the feedback. Asks first. See [Reset and compare](/console/reset-analysis/). | no |
| Built on them | **Analysis** | Reads each new feedback with the model, checks and embeds what it found. | yes |
| Built on them | **Prioritize** | Assesses each request's Impact with the model, scores RICE in code, proposes MoSCoW, explains the rank. | yes |

Each action shows one line on what it does, the model it will use (or « no model »), its last run (number, age,
duration, a one-line result) and a Run button.

**One action at a time.** While any run goes on, started here, from a product screen or by another API call, every
Run button waits. The reason is practical: the self-hosted model server serves one call at a time, and a reset
erases what Analysis and Prioritize write. The API enforces the same rule on its own and answers `409` to an
overlapping run; the runner shows the refusal in plain words.

**The model is checked first.** Analysis and Prioritize are refused in the runner, before the API is called, when the
active model cannot run: not configured, unreachable, or the cloud provider, which stays locked for René until
personal data is masked. The refusal says why.

#### The live view

A run started from the runner or from a product screen is followed live under the actions, the way a terminal shows
a long job. Reloading the page finds the run in progress and follows it again.

- **A header line**: who works and on which model (« René · *model* · analysing »), then counters computed from the
  run's events: elapsed time, model calls, tokens in and out, time per call, retries and errors.
- **The run's graph, live.** Each step is drawn as a sphere with its code name, violet when it calls the model, grey
  when it is code alone. The running step is lit, finished steps show their duration, the edges the run took are
  drawn darker, a loop shows how far it is (« 125 / 361 ») with its pace per minute and the time left, and each model
  call sends a pulse from its step: amber for a retry, red for a failure. Analysis, Prioritize, Ingest and the
  knowledge index have a hand layout; other runs show one row per step. With reduced motion, nothing moves and the
  counters say the same.
- **A live log**, one line per step that starts or ends and one per model call (number, step, model, seconds,
  tokens, outcome). It follows the newest line unless you scroll up. Clicking a step of the graph filters the log to
  that step; clicking a call line opens that call's prompt and answer from the call log.
- **The result** when the run ends: what each channel added (ingest), what each target received (seed), what was
  cleared (reset), the sections added, updated and removed (knowledge index).

**Underneath.** The run publishes a trace of events (`api/app/runtime/trace.py`): a step started, a step ended with
its duration and counts, a model call with its number, model, seconds and token usage. **Names and numbers only**:
no customer text, no prompt and no answer ever go through the trace; those stay in the call log, read on demand. The
trace is kept in the API's memory and served at `GET /runs/{id}/trace`; a tab opened late receives every event from
the first, so it draws the same picture. A run started from the command line (`make analysis`) runs in another process
and has no live view: it appears in the history when it ends.

#### The run history

The Runs tab lists every run, newest first, whatever started it (this runner, a product screen, a `make` target,
LangGraph Studio): its number, graph, model, start time, duration and a one-line result (« 24/24 scored,
24 explained »). Clicking a run opens its **steps**: for each step, how many times it ran, its total time with a bar,
its model calls and its errors. The raw `stats` of the run are one click further.

Clicking a step's **model-call count** opens its **call log**: every call of that step, in order, twenty per page.
Each call shows its number, duration, tokens in and out, and marks a retry or an error; opened, it shows the
instructions (the system prompt, stored once per distinct text), each message **as the provider received it**, and
the answer as the model wrote it (in violet) or the error. Each call also names the prompt files it used, with a link
to the [Prompts](/console/prompts/) page.

« As the provider received it » is literal: the log is written by a callback on the chat model itself
(`api/app/runtime/calls.py`), after the LLM client has applied redaction for a cloud provider. It shows what left the
machine, not what the code meant to send. It is the one view that holds customer text; it is read from our own
database and never sent anywhere.

#### Run liveness: interrupted runs

A run's row says nothing about its process: a run killed by a container restart never writes its end, and looks the
same as a run still going. So each run holds a Postgres advisory lock on its own connection, taken in the same
transaction that creates its row, for as long as it lives (`api/app/db/runs.py`, [ADR-056](/core/)).
Whatever stops the process, Postgres drops the lock at once. « Is this run still going? » is « is its lock held? ».

Runs whose lock nobody holds are **closed as interrupted**: when the API starts, and whenever a command checks for
runs in progress (`make reanalyze`, the re-embedding). The history then shows them as failed, with « interrupted: its
process or task ended before the run finished », and they block nothing. Before this, a run killed by a restart
counted as running for up to an hour and blocked the reset in the meantime.

#### The Data tab

What the pipeline holds now, counted by Postgres: feedback collected, read by the model, embedded, in a theme, and
flagged (text addressed to an AI); the feedback by channel and by kind; then the themes, their size counted by code,
their names and summaries written by the model (in violet, in French).
