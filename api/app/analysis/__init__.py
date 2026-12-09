"""Analysis v2 (ADR-057, `docs/ANALYSIS_V2_PLAN.md` §13): feedback → needs → requests → themes.

The **need** is the unit: one thing the product should do or stop doing, read in one feedback, with its own
verbatim quotes and its own vector (`feedback_need`). Requests are made from needs, themes group requests; a
feedback reaches a request or a theme only through its needs. Three stages, one folder each, one job per file,
pure logic apart from I/O, graphs that only wire nodes:

    reading/   feedback → needs              (model reads, code checks; `graphs/read_feedback.py`)
    requests/  needs → requests (+ backlog)  (code groups, model writes; `graphs/plan_requests.py`)
    themes/    requests → themes             (code groups, model names; `graphs/group_themes.py`)

`graphs/pipeline.py` is the one `analyze` run the console launches: its three nodes are the three stages'
graphs, each also runnable alone. `context.py` holds the dependencies every stage receives
(`AnalysisContext`), `views.py` the read endpoints' response shapes, `routes.py` the run's endpoints,
`need_reader.py` the needs as the readers downstream read them.

Ownership while the lanes build in parallel: `reading/` and its graph are lane R's, `requests/` lane Q's,
`themes/` lane T's; the files at this level, `domain/reset.py`, `db/models.py` and the migration are the
contract (lead). Stubs raise `NotImplementedError` and say which lane fills them.
"""
