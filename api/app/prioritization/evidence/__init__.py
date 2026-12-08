"""What a prioritization run reads (V2): each request with its needs, as the factors count them and as the
model reads them.

    model.py    the shapes: a request to prioritise, its needs (statement, verified quotes, grounding)
    select.py   the needs the model is shown, chosen by code (review D3), pure
    store.py    the reads (requests, needs, grounding's cited sections, accounts, themes, stories) behind a
                Protocol the tests fake
"""
