# evals/

The step evals: each model step of René (and the code around it) measured on fixed cases or on the live data,
scored by code. Since TC.32 (ADR-095) every one runs in `copilot-api` and every run, from make or from the
console, lands in one table (`eval_run`): the console's Utilities page lists them, shows their history, opens a
run case by case and compares two runs (rule 6: a prompt change's delta is read there).

```
make eval PROVIDER=local              # analysis.read: 40 items (stratified prefix), ~1.5 min of Mac mini time
make eval PROVIDER=local LIMIT=all    # the 273 items, ~10 min
make eval PROVIDER=local CASES=1      # analysis.cases: the multi-need cases, read then grounded
make eval-grounding                   # analysis.grounding: retrieval on gold pairs, embeddings only
make eval-analysis                    # analysis.themes: the saved themes against the gold, 0 calls
make sweep-themes                     # analysis.sweep: THEME_DISTANCE swept, 0 calls
make eval-match VARIANT=shortlist     # match.shortlist, 0 calls; VARIANT=v2 (production judge) or v1 (frozen)
make eval-prioritization PROVIDER=local KIND=assess|moscow|explain [REPEAT=3] [LIMIT=n]
make eval-stories PROVIDER=local KIND=draft|critic|estimate [REPEAT=3] [LIMIT=n]
make eval-import                      # once: the JSON runs kept before TC.32, loaded into the table
```

- **One command, two doors.** Make calls `python -m app.evalruns run <kind> …` inside copilot-api, which
  becomes the runner; the console's « Run » launches the same runner as a subprocess of the API. The catalogue
  of kinds (what each measures, costs, takes) is `api/app/evalruns/kinds.py`.
- **One record.** The runner records its own run (`app/evalruns/record.py`, straight to the database): kind,
  provider and model, prompt versions, parameters, who started it, status, summary, per-case results, usage.
  It prints its JSON on stdout: make keeps it as the export, `<folder>/<time>_<kind>[_<provider>].json`.
- **One local job at a time.** A run on the self-hosted server is refused while a graph run, a bench answer or
  another local eval uses it; Mistral runs are not limited. A run whose process went away reads
  `interrupted`.
- `run.py`: the reading step (`read_feedback`, one feedback per call) on the gold set, scored against
  `seed/labels.json`; the multi-need cases (`analysis/cases.yaml`); the grounding retrieval
  (`analysis/grounding.yaml`). Sample order is fixed (seed 20261203, themes interleaved): `LIMIT=n` is always
  the same first n items, so runs compare.
- `analysis/themes.py`: the themes and the sweep on the live data; `analysis/report.md` is their rendering.
- `match.py`: backlog matching on the live data (`match_v1/`: the frozen v1 judge's prompt).
- `prioritization/`, `stories/`: each model step through its production function on planted cases, each case
  with its why.
- `runs/`, `prioritization/runs/`, `stories/runs/`: the kept JSON, every item: the evidence behind each number.

René's own evals (`assistant/`, `baseline/`, the question sets) belong to the question bench
(`app/bench/`); `make e2e` (the whole chain) stays a command.
