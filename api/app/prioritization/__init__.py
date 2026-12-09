"""Prioritize v2 (TV.1, `docs/TV1_PLAN.md`, ADR-089): requests → judgments → one plan over a horizon.

The **plan** is what the PO reads: two lanes over a planning horizon of N sprints. Features in plan order
(MoSCoW category, then RICE inside a category) inside the feature capacity; bugs by severity inside a bug
reserve, S1 always « maintenant ». Code draws a « prochain sprint » cut line in the feature lane. The model
judges each request once per fingerprint (what it read): an Impact level with its OKR, a T-shirt size, a
MoSCoW ceiling and, for the requests in the horizon, a short rationale citing needs. Every number is code's
(hard rule 1). One folder per job, one job per file, pure rules apart from I/O, graphs that only wire nodes:

    rules/      pure, no I/O: scoring (RICE, moved), triage (moved), factors, capacity, the plan   (V1)
    evidence/   requests and their needs as the model and the factors read them                  (V2)
    judging/    the three model calls (assess, propose, explain), their checks, the judgments    (V2)
    overrides/  the PO's overrides through the change log, René's proposals                     (V3)
    graphs/     `prioritize` (incremental), its runner and the start after an analysis          (V2)

`ranking.py` rebuilds the plan the PO reads from the stored judgments and overrides, with no model call, and
previews a what-if without saving it (V3). `context.py` holds the dependencies a run receives
(`PrioritizationContext`), `views.py` the read endpoints' response shapes (the contract of the UI pass),
`routes.py` its endpoints, `strategy.py` `GET /strategy`, the lenses as the canon defines them.

The v1 graph (`graphs/prioritize*.py`) and its routes were deleted at the W3 cutover: v2 is the only
prioritization, started from the console, from Priorisation, and after each analysis that changes requests.
"""
