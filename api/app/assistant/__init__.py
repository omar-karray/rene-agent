"""René, the PO's chat assistant (ADR-045): a LangGraph tool loop over read tools and one flagged write.

The model reads through tools and writes the answer; code computes every figure, checks every citation and
holds every write behind the PO's decision. One folder per job, one job per file, graphs that only wire
nodes:

    graph/      the `assistant` graph: state, the five nodes (prepare, clarify, agent, tools, answer), wiring
    tools/      what the model calls: ports, results, the readers, the writes, the two tool sets
    memory/     what a turn remembers: history, focus, activity digest, the context budget, results kept
    answers/    the answer's shape and code's checks on it (citations, figures, wording), the fallback
    checks/     the scorer and the oracles the eval and the bench share

At this level: `turn.py` runs one turn end to end, `views.py` builds what each model call receives,
`refs.py` is the reference grammar (`REQ-12`, `wiki:3`, `module:gantt`), `failure.py` words a failed turn,
`checkpoint.py` reads a thread between turns, `threads.py` keeps the conversation list, and `routes.py`,
`hub.py` and `dependencies.py` serve the chat API. The prompts stay in `app/prompts/` (`assistant_*.md`).

`tests/test_assistant_contract.py` freezes what the model sees (tool schemas of both sets, rendered prompts,
budgets, tool results, refusals, failure texts) against `tests/fixtures/assistant_contract.json` (ADR-088).
"""
