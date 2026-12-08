---
banner:
  content: 'Legacy page, kept while the documentation is rebuilt in three sections: <a href="/core/">Core</a>, <a href="/console/">Console</a> and <a href="/app/">René App</a>.'
pagefind: false
title: Demo state
description: One command saves the state of the whole stack, one command brings it back in about 35 seconds.
---

A demo of René goes through runs that change data: an analysis creates themes, a prioritization saves scores,
an approved story lands in Plane. After a rehearsal, nothing is where the script expects it. Two commands solve this:

```bash
make demo-bake    # save the current state of the stack as the "golden" demo state
make demo-reset   # bring it back, then print the time it took and a health summary
```

The plan sets the bar: a reset in **under 3 minutes**, because it runs one hour before the demo, and the demo script
must run three times in a row from it without a manual fix.

## What is saved

| Part | How | Why this way |
|---|---|---|
| René's database (feedback, themes, runs, scores, stories, the log of model calls, LangGraph's checkpoints) | `pg_dump`, restored by dropping and recreating the database, then `pg_restore` | A restore never merges: a table or a row created after the bake does not survive |
| Plane's database (its own Postgres 15: projects, work items, intake, comments, the API key and the webhook René uses) | Same | Plane runs its migrations at startup; restoring the same version's dump keeps them in step |
| Mailpit's messages | Copy of its volume (one SQLite file) | Mailpit has no import; a file copy is exact and takes 0.2 s |
| Storage: the `po-copilot` bucket, Plane's `uploads` bucket, and the `local` backend's folder | Copy of the silo volume and of the local folder | Copying silo's volume saves both buckets at once, so Plane's attachments always match its database |
| The demo clock (`DEMO_NOW`) | Recorded in the bake | See below |

Plane's cache (valkey) is not saved: a reset empties it and restarts the services that use it. Plane's task queue
(rabbitmq) is emptied too, so a webhook queued after the bake cannot fire into the restored state.

## How a reset works

1. **Checks, before touching anything.** A bake exists and every file matches its checksum; the services run the same
   images as at bake time (a Postgres or Plane upgrade would make the dumps incompatible); `DEMO_NOW` is the same; no
   graph run is in progress. Any failure stops the reset with the fix to apply, and nothing has been stopped.
2. **Stop the services that write the data**: the René API, Plane's API and workers, Mailpit and silo. Both
   Postgres servers stay up.
3. **Replace** both databases, then the volumes; empty Plane's cache and queue.
4. **Restart** and wait until every service reports healthy.
5. **Compare** the counts of the bake with the live ones (feedback, themes, feature requests, runs, stories,
   LangGraph's checkpoints with their writes and blobs, sections of the knowledge index, Plane work items, messages, stored files), call the API, the web app, Plane and Mailpit, and read Plane and Mailpit through the
   connectors with René's own API key. The knowledge index is the one count shown but not compared: it follows
   the docs files rather than the demo, and the restarted API brings it in step with them, with one
   [knowledge run](/legacy/product/knowledge/) that stays out of the run count.

A bake carries a format number, and a reset refuses a bake of another format. Format 2 also counts LangGraph's
checkpoint writes and blobs, because the golden state now holds a paused graph (below): a story waiting for the PO
lives there, and a reset that lost it would pass on the older counts.

A bake is written to a new folder and only replaces the previous one once it is complete, so a failed bake never
destroys the last good one. The bake before it is kept as well. A bake refuses to start while a graph run is in
progress, and refuses to finish if a count moved while it was saving. It also refuses vectors a demo could not
rely on: feedback read while the model server was off and still waiting for its vector, or vectors made by two
different runtimes ([why](/legacy/foundations/llm/)); the message gives the command that fixes it.

## Demo reset and « Reset analysis »

Two resets, for two jobs:

| | `make demo-reset` | Reset analysis |
|---|---|---|
| For | Putting the demo back where its script starts | Trying a model or a prompt again on the same feedback |
| Restores or clears | The whole golden state: both databases, Mailpit, storage | Only what René derived: themes, requests, evidence, scores, stories, his own work items in Plane; the readings too with the `reading` scope |
| Run history | Rolled back to the bake | Kept, so the next runs can be compared with the earlier ones |
| Feedback and accounts | Put back as baked | Kept as they are |
| Started from | `make` only: it stops and restarts containers, and the API never drives Docker | The developer console's Runs page, or `make reanalyze` |

Reset analysis does not touch the bake and changes nothing in its format. A `make demo-reset` after it brings back the
golden state as usual. See [Starting over](/legacy/product/pipeline/#starting-over) for what each scope clears and keeps.

## A story waiting for the PO

The golden state holds one story paused at the PO's review (LangGraph's `interrupt()`): « Paramétrer la récurrence
automatique des tâches » (*Set up automatic recurring tasks*), 8 points, INVEST passed after one revision. The demo
can open it, read its critique and estimate, and approve it into Plane without waiting a minute for a draft. Why this
story: the first one tried, EU hosting, was rightly judged not estimable by the critic (a contract commitment, not
software), so it made a poor example.

The pause is checkpointed in René's database, so a bake saves it and a reset brings it back. Proven on the
running stack, 2026-12-04: `make demo-bake`, then `make demo-reset`: the story is still waiting; approved, it is
pushed to Plane; a second `make demo-reset`: it is waiting again.

## The demo clock

Time-relative logic ("the last two weeks", spikes) reads `DEMO_NOW` instead of the real clock. The bake records the
value the API was running with. A reset refuses to restore under another clock, and gives the line to put back in the
configuration. Without that, the restored data would be read with a different "now", and the planted spike would move.
If `DEMO_NOW` is empty at bake time, the bake warns that the windows will drift with the real clock. The frozen clock
is what keeps the spike stable: measured on the dataset, the Gantt PDF export is the only
[rising theme](/legacy/product/understand/#rising-themes-built) for any demo date from December 2 to 6.

The times of the runs themselves are not demo time: when a run started and how long it took are a log of what
really happened, so the database stamps them with the real clock. The console shows true durations, the
Priorisation (*Prioritization*) page shows when the ranking was really scored. Whether a run is still in progress is
not read from its times at all: each run holds a database lock while its process lives, so a reset never waits on a
run a restart killed, nor runs beside a long one ([ADR-056](/core/decisions/)).

## Measured

On the development stack (MacBook Pro M1 Pro, Docker), 2026-12-04, with a bake of 4.7 MB:

| Step | Time |
|---|---|
| `make demo-bake` | 9 s |
| `make demo-reset`, four runs (the first three back to back) | 37 s, 31 s, 31 s, 37 s |
| of which: restoring both databases and the volumes | about 3 s |
| of which: restarting Plane's API and waiting for it to be healthy | about 25 s |

Each reset was preceded by visible changes (a message in Mailpit, a comment on a Plane work item, a file in each
storage backend) and every count came back to the bake's values.

## Out of scope, and why

- **Prefect**: not in the stack yet. Its database will be one more line in the list of saved databases when it lands.
- **The embedding model**: it runs on the self-hosted model server, outside the stack; the fallback's files are a cache of about 1.2 GB, downloaded once. Neither is demo state. The vectors are: they are in the database.
- **Recorded model answers** (the demo's fallback provider): written by evaluation runs, never by the demo. A reset
  must not erase recordings made after a bake.
- **Settings switched at runtime** (active model provider, active storage backend): they live in the API's memory,
  so the restart of a reset puts back the values from the configuration. That is the wanted behaviour.

The bake folder is never committed: the dumps contain password hashes and Plane's API key.
