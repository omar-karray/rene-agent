"""The guided cleanup in René's chat (LT 5c, rev 2 layer 4b): « fais le ménage dans le backlog » inside «
Organiser les demandes », one card at a time, run by code with no model call.

- `port.py`: the session as the chat reaches it (`app/cleanup/session.py`, the person's own session);
- `moves.py`: what a message asks of it (a cleanup button, or inside the skill a typed word while a card of
  the cleanup is on screen);
- `drive.py`: the step run on the session, with what the chat refuses and says back;
- `lines.py`: what code says of it, in French, and the data the chat draws;
- `guide.py`: the step as the `guide` node runs it when the step's flow is the cleanup.
"""
