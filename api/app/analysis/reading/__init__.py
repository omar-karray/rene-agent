"""Reading (lane R): one feedback → its needs, checked by code.

schema.py  FeedbackReading, the model's structured answer
check.py   pure: quotes grounded in the text, needs deduplicated, the derived feedback columns
read.py    the model call (prompt `read_feedback`, one retry with the error)
embed.py   the vectors of needs and feedback, through the configured embedder
select.py  pure: which unread feedback a run reads (ids, a stratified sample), comments' parent titles
store.py   what the reading reads and writes in Postgres, behind a protocol
"""
