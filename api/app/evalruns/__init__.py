"""The step evals, one record (TC.32, ADR-095): every run of a step eval, from `make eval*` or from the
console's Utilities page, written to one table (`eval_run`) the console reads as history and compares.

- **The kinds** (`kinds.py`): analysis reading and multi-need cases, grounding retrieval, themes and the
  distance sweep, backlog matching (shortlist, the two judges), prioritization (assess, moscow, explain),
  stories (draft, critic, estimate). Each names its runner in `evals/`, what it measures and costs, and the
  numbers its history shows.
- **One runner, one place.** Every runner runs in copilot-api (the database, the embedder and the model
  servers at hand). Make calls `python -m app.evalruns run <kind> …`, which becomes the runner; the console
  launches the same command as a subprocess (`launcher.py`). The runner records its run itself
  (`record.py`), straight to the database, and prints its JSON, which make keeps as the export.
- **One local job at a time** (`occupancy.py`): the self-hosted server is shared with René's graphs, the
  chat and the question bench.
- **Alive is a lock** (`store.py`, as ADR-056 for the graph runs): a run whose owner went away reads
  `interrupted`, never `running` forever.
- **The history before the table** comes in once with `make eval-import` (`importer.py`).

René's own evals (the question bench, `app/bench/`) are recorded there, not here. The developer's records:
« Reset analysis » never touches them; `make demo-bake` keeps them.
"""
