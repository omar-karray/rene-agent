"""Grounding (analysis v2, ADR-059): each need the reading found, checked against the product's documentation.

Reading extracts what the customer asks, in their words; grounding judges each need against the Cadenza wiki's
sections (the knowledge index, ADR-052) and keeps the sections it rests on as evidence (rule 5):
- `model.py`: what the stage reads and writes (a need to ground, a retrieved section, a grounding);
- `retrieve.py`: the sections nearest each need, by code (the knowledge service);
- `decide.py`: what code decides alone (below the floor; the kind after grounding; the feedback's columns);
- `schema.py`, `judge.py`: the model's verdicts (prompt `judge_needs`), one call per feedback, checked by
  code;
- `store.py`: the needs to ground, and the groundings saved (Postgres, one transaction);
- `views.py`: a feedback's grounded needs as René's `get_object` shows them;
- `cases.py`: the multi-need cases' verdicts scored (`make eval CASES=1`).
The graph that wires them is `analysis/graphs/ground_needs.py`.
"""
