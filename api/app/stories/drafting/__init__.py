"""Drafting a story from its needs (S1; review D1, D2, D10): one model call, checked by code.

schema.py   the model's answer (`draft_story` v2, `revise_story` v2): v1's fields, `problem`, cited needs
render.py   the prompt blocks: personas, the example, the request, the needs, the problems (pure)
check.py    the draft's checks (persona, citations, problem, duplicates, customer names) and the
            mapping to a `UserStory` (pure)
draft.py    `StoryDrafter`: the draft and the revision calls
"""
