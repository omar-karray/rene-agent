"""The guided loop every code-driven workflow shares (rev 2 layer 4b, LT 5c): one person's session on a
checkpointed LangGraph thread, walked one card at a time, each card waiting for the PO at an `interrupt()`.

Extracted from the guided analysis (`app/analysis/guided/`) when the guided cleanup (`app/cleanup/`) became
its second user: what does not know what the loop walks lives here, once.

status.py   pure: where a session stands, read from its checkpoint (waiting, paused, running, crashed, done)
steps.py    one step at a time per session, one model job at a time for all of them; a step outlives the
            request that started it (`asyncio.shield`); `Busy` while one runs
queue.py    pure: the progress through a queue and the tally of the PO's decisions, by outcome

What stays with each workflow: its graph (what it walks and how a card is made), its context, its view, and
what a step records (the analysis keeps a `run` row per step: its model calls; the cleanup calls no model).
"""
