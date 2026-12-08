"""The tools René's model calls, and what they read and write through.

    ports.py, env.py      the ports a tool uses (`AssistantData`, `StoryDrafts`, `Proposals`) and its turn
    live.py               those ports on the live stack
    tool.py, result.py    a tool as the graph binds it; what it returns or refuses
    args.py, rows.py,     shared argument shapes, row parts (typed keys), customer text kept as data
    text.py
    readers/              the read tools and the fetchers behind them
    writes/               `draft_story` and `propose_rename`, each bounded by the PO's own message
    sets/                 the two read tool sets, v1 and v2, and their names

Every tool returns code's rows with typed keys (`ref`, `type`, `label`); customer words stay quoted data.
"""
