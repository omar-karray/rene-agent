"""Bugs end to end (rev 2 layer 4b, plan LB, ADR-123): a bug request's sheet drafted by René, reviewed by the
PO like a story, sent to Plane on the PO's click only, and its life read back from Plane.

- `model.py`: the sheet as stored (`story.payload` of a row of kind `bug`, LB.8), the PO's edit;
- `facts.py`: what code writes on a sheet and in Plane (severity, the PO's override, the accounts, the
  priority), never the model;
- `basis.py`: what a draft reads (the request's needs, code's facts);
- `drafting/`: the model's answer, its checks (quotes verbatim, rule 2) and its prompt blocks;
- `graph.py`: draft → review ⏸ (`interrupt()`) → approve → send to Plane (rule 4);
- `delivery.py`: the Plane work item, built by code (label « Bug », priority from the severity);
- `store.py`: the sheet rows and runs; `facts_store.py`: code's facts read in SQL;
- `runner.py`: the public API the routes and René's tool call; `routes.py`: HTTP;
- `life.py`: sent → fixed → reopened, from the Plane mirror (LB.4), the accounts to tell (LB.6);
- `alarm.py`: a new S1 found by an analysis (LB.5).
"""
