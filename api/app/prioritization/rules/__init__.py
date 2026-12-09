"""The rules of prioritization: pure functions, no I/O, no model (hard rule 1), tests first (rule 7).

    scoring.py    the factors, RICE, rank, quadrant and the MoSCoW capacity rule (moved from `domain/`)
    triage.py     a bug's severity from its reports, and the bug lane's order (moved from `domain/`)
    factors.py    what v2 changes in the factors: Confidence by accounts and grounding, Effort's sources,
                  the per-request score, and `PriorityRules` (`strategy.yaml`'s `scoring:` as v2 reads it)
    capacity.py   the horizon, the bug reserve, the weak-signal ceiling cap, the next-sprint cut line
    plan.py       the two lanes as one plan; fingerprint, facts and staleness; the preview's moves; movement
                  since the previous run; the theme roll-up

`factors.py`, `capacity.py` and `plan.py` are V1's. `scoring.py` keeps serving the v1 graph until the cutover;
v2 code calls it for what did not change (Reach, Impact, value, RICE, rank, quadrants, the fill itself) and
`factors.py` for what did. Every threshold is `strategy.yaml`'s, never a prompt's.
"""
