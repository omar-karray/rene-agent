# evals/

LLM evals on the gold set, run per provider from the host (never inside `copilot-api`, which may restart):

```
make eval PROVIDER=local              # 40 items (stratified prefix), ~1.5 min of Mac mini time
make eval PROVIDER=local LIMIT=all    # the 273 items, ~10 min
make eval PROVIDER=local BATCH=5      # items per call (default: the node's BATCH_SIZE, 1)
make eval PROVIDER=mistral            # refused until PII redaction exists (TT.1, hard rule 12)
```

- `run.py`: runs the production `extract` node (`app/graphs/analyze_extract.py`) through `LLMRouter`, scores
  its answers by code against `seed/labels.json`. Sample order is fixed (seed 20261203, themes interleaved):
  `LIMIT=n` is always the same first n items, so runs compare.
- `report.md`: rendered, do not edit. Latest run per provider, kind confusion matrix, run history.
- `report.json`: the latest summary per provider, machine-readable.
- `runs/*.json`: every run, every item (gold, answer, attempts, seconds): the evidence behind each number.

Theme recall (T4.2), backlog matching (T4.4), "injection never changes a score" (scoring path) and the PII leak
check (TT.1) are listed as pending in the report until their tasks exist. See `docs/TASKS.md` T9.1.
