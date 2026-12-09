"""Requests (lane Q): needs → requests, matched to the backlog (plan §5.2 as amended by §13).

model.py     the shapes crossing the stage: a need as grouping reads it, a group, the written request,
             the model's `RequestPlan` and its partition check (contract, stubs where marked)
group.py     pure: open needs → existing requests (`clustering.assign`) and new groups (`cluster`)
write.py     the `write_requests` model call: one request per group, a low-cohesion group partitioned
backlog.py   the adapter to `match.Need`: matching is reused, not rewritten
match.py     the `match_to_backlog` step: code shortlist, model judge, code decision (TC.39: was
             `graphs/request_match.py`)
brief.py     what the judge reads of a need (TC.39: from v1's `graphs/request_llm.py`)
evidence.py  pure: `evidence` rows derived from the needs (one per request and feedback)
store.py     what the stage reads and writes, behind a protocol
"""
