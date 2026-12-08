---
title: Project screens
description: "Dataset review, Tasks, Journal, and Plan & docs: the project's own records, read in the console."
sidebar:
  order: 9
---

Four screens behind « More » read the project's own records, so whoever runs the stack has the plan, the progress and
the reasoning one click away from the runs. They read files from the repository and parse them by code; only the
dataset review writes, and only to its own file.

- **Dataset review** (`/console/review`): the frozen dataset's texts, one by one, beside their gold labels, for a
  person to judge each (ok, fix, reject) with a note. The verdicts are saved to `seed/review/decisions.json`, versioned
  in git, so the review travels with the dataset. A progress bar counts what is reviewed.
- **Tasks** (`/console/tasks`): the task list, parsed from `docs/TASKS.md`, with each task's horizon (Core, Pro, Full,
  stretch), what is done, in progress and open, and the next tasks.
- **Journal** (`/console/journal`): the work journal (`docs/JOURNAL.md`), newest first, with a search. Each entry
  says what was done, what a person must verify, and the dead ends.
- **Plan & docs** (`/console/docs`): the plan, the architecture, the decisions, the dataset, Plane, the demo and the
  latest evaluation report, rendered with a table of contents. They are served from a fixed list: any other file,
  the environment file with its secrets included, cannot be reached.

These are working documents for the team, not this site: the public explanation of each block is here, in
[Core](/core/) and [René App](/app/). Code: `api/app/console.py`, `web/app/console/{review,tasks,journal,docs}/`.
