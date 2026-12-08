# evals/

LLM evals on the gold set, run per provider from the host (never inside `copilot-api`, which may restart):

```
make eval PROVIDER=local              # 40 items (stratified prefix), ~1.5 min of Mac mini time
make eval PROVIDER=local LIMIT=all    # the 273 items, ~10 min
make eval PROVIDER=local LIMIT=20     # the lead's live check: the first 20 of the fixed order
make eval PROVIDER=local CASES=1      # the multi-need cases (evals/analysis/cases.yaml), one call each
make eval PROVIDER=mistral            # refused until PII redaction exists (TT.1, hard rule 12)
```

- `run.py`: runs the production reading step (`app/analysis/reading/read.py`, prompt `read_feedback` v4, one
  feedback per call, ADR-057) through `LLMRouter`, checks each answer as the graph does, scores it by code
  against `seed/labels.json`: the gold kind among the needs' kinds, needs per item, quotes dropped, sentiment,
  urgency, injection. Sample order is fixed (seed 20261203, themes interleaved): `LIMIT=n` is always the same
  first n items, so runs compare. Runs before v4 scored one kind per feedback (`extract` node, batch size).
- `analysis/cases.yaml`: multi-need cases (the owner's live examples, verbatim, and messages composed from
  them), each with the needs a correct reading holds and the pairs it must read apart; scored by
  `app/analysis/reading/cases.py`, kept as `runs/cases-*.json`.
- `report.md`: rendered, do not edit. Latest run per provider, kind confusion matrix, run history.
- `report.json`: the latest summary per provider, machine-readable.
- `runs/*.json`: every run, every item (gold, answer, attempts, seconds): the evidence behind each number.

Theme recall (T4.2), backlog matching (T4.4), "injection never changes a score" (scoring path) and the PII leak
check (TT.1) are listed as pending in the report until their tasks exist. See `docs/TASKS.md` T9.1.
