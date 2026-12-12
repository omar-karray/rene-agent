"""« Fais le ménage dans le backlog »: the guided cleanup (rev 2 layer 4b, LT 5c, owner 2026-12-10: organise
is a toolbox **and** a method). Code finds what to tidy, René proposes one card at a time, the PO decides; the
same loop as the guided analysis (`app/runtime/guided/`), with no model call: every card is code's.

facts.py       the backlog as the cleanup reads it (requests, themes, needs left open or set aside), in SQL
candidates.py  pure: the candidates in their fixed order (`changes/cleanup.py`'s finders), each once
cards.py       pure: a candidate → the operation its card proposes (merge, « Pas une demande », a theme
               deleted or merged, a new request from a need)
graph.py       the graph: load the candidates → propose a card → wait for the PO → apply → the next
session.py     each person's session on the checkpointer: its view, start, decide, resume

Started from René's chat only (« fais le ménage », `/organiser`'s load action `cleanup`): code starts and
moves it, never the model (`app/assistant/cleanup/`). A card applied goes through the change service like
any of René's cards: logged, undoable, heard by the open chat.
"""
