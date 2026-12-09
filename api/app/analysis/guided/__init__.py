"""« Analyser avec René »: the guided analysis (P7, ADR-065 amended), the PO beside René, one by one.

The automated analysis reads, grounds, places and saves every unread feedback at once. The guided one walks
the same unread feedback as a queue, and for each runs the same stages scoped to it: the reading and the
grounding as the automated run does them (their compiled graphs, on that feedback's id), then
`requests/place.py`. What the placement would write becomes proposals, one at a time, each waiting for the PO
at an `interrupt()`: nothing PO-shaped is written without her decision. Applied, a proposal goes through
P6a's change service (`app/changes/`), actor `rene`, via `screen`: logged, undoable, kept by a reset.

It stops at « place »: no theme is made here (a theme needs two requests or four feedback, ADR-069: the next
automated run themes what the PO placed) and no feedback is read again with a hint.

queue.py     pure: the queue of unread feedback, the session's tally, what a feedback leaves besides proposals
drafts.py    pure: a placement → the proposals to make, in order
graph.py     the graph: read → ground → place → propose → wait for the PO, feedback after feedback
session.py   the session on the checkpointer: its view, start, decide, resume; one run row per step
routes.py    the Flux panel's endpoints

Started by a button on the Flux page, or by `/analyser` in René's chat (« Analyser les retours », TC.37,
`app/assistant/guided/`): code starts and moves it either way, never the model, and both show the one session.
"""
