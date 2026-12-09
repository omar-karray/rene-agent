"""What the model judges (V2), one call per request, each answer checked by code on the router's single retry
(hard rule 2), numbers never the model's (rule 1), customer text delimited (rule 11).

    schema.py   the three answers' shapes (Pydantic), as the decisions fix them
    assess.py   Impact level, its OKR and the T-shirt size, from the needs shown (`assess_impact` v3)
    propose.py  the MoSCoW ceiling from code's facts, no customer text (`propose_moscow` v2); code caps it
    explain.py  the code-written « why » lines, and René's 2-3 sentences citing needs (`explain_ranks` v3)
    record.py   what to judge (fingerprint), the answers as judgments, what the factors read of them (pure)
    store.py    the judgments, per request, with their fingerprint and facts
"""
