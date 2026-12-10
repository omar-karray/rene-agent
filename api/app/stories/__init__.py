"""Stories v2 (TV.1, `docs/TV1_PLAN.md`, ADR-089): a request's needs → a story the PO approves → a Plane work
item. The agent never writes to the backlog without the PO (hard rule 4).

A story is drafted from the request's **needs** (René's statements and the customers' verbatim quotes), not
from whole feedback texts, and names which of the theme's problems it solves. The INVEST loop, the relative
estimate, the single-node `interrupt()` and Plane's idempotency by external id are v1's, kept. Code builds the
Plane payload the PO previews; a failed push can be retried; one request has one draft in flight at a time,
whether from the page, a batch or René. One folder per job, one job per file, graphs that only wire nodes:

    basis/       what a draft reads of its request: needs, the theme's problems, grounding   (S1; diff S5)
    drafting/    the draft and revision calls, their checks, the mapping to a story          (S1)
    review/      INVEST: the levels and the loop (moved), the critic call                     (S2)
    estimation/  the Fibonacci scale (moved), the reference stories, the estimate call        (S2)
    delivery/    the rendering (moved), the Plane payload and push, the Markdown export       (S2)
    batch/       which requests a batch drafts, and why it skips the others                   (S3)
    graphs/      `story` (one request, one interrupt), `draft_stories` (a batch), the runner  (S2, S3)

At this level: `model.py` (the story and its basis, the contract), `store.py` (the story rows and runs, S2),
`inflight.py` (one draft per request, S2), `context.py` (what a run receives), `routes.py` (the endpoints) and
`views.py` (the API shapes,
the contract of the UI pass). René's draft-story tool reads `graphs/runner.py` and `store.py`;
`tests/stories/test_packages_contract.py` pins what it relies on.

The v1 graph (`app/graphs/stories*.py`) was deleted at S2's cutover. Stubs raise
`NotImplementedError("<phase> · <what>")` naming the phase that fills them.
"""
