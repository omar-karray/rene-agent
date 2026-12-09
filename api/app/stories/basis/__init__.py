"""What a story draft reads of its request (S1; review D1-D5, owner decisions 9-11): needs, not raw texts.

model.py      the shapes: the request as read, the needs shown, the draft's input
store.py      the request, its needs with their vectors, its theme's problems, the cited sections'
              headings, its backlog match and ranking, behind a Protocol the tests fake
select.py     the needs shown (by distance to the request centroid, flagged out, at most 8), and the
              draft's input; a bug request is refused here (D4), pure
problems.py   the theme's problems, numbered; the model's choice checked (D2), pure
grounding.py  the headings of the wiki sections behind `known_limit` and `defect` needs (D3), pure
diff.py       how many new needs the request has gained since the draft read it (S5), pure
"""
