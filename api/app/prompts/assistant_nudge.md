<!-- version: 4 -->
<!-- v4 (lane E2a, ADR-072): no realistic example key where the model reads (models copied « REQ-34 » into
     answers and called `get_object("doc:456")`): the keys are written `REQ-<n>`, `FB-<n>`, `TH-<n>`, `US-<n>`,
     <n> the number a tool returned. One more tool named: `get_activity` for what happened (Gemma answered
     « rien depuis hier » with no tool, bench sessions 22 to 31). eval delta: to measure. -->
<!-- v3 (René v2 P0, ADR-060): `get_object` takes a typed key (`REQ-34`, `FB-397`, `TH-12`, `US-5`), the old
     forms are aliases only. eval delta: to measure. -->
<!-- v2 (TU.4 lane A1, ADR-054): `explain_item` became `get_object` (« request:34 »). Code no longer sends this
     reminder after it read the objects the PO named (the prefetch): only a turn with nothing found gets it.
     Eval not rerun: the lead runs `make eval-assistant`. -->
<!-- v1 (T8.1, live): one reminder, sent once per turn when the model's first tool turn calls no tool. Live,
     « Y a-t-il des bugs bloquants ? » got no tool call (the local model ignores `tool_choice="required"`), so
     the answer had nothing to say. Code adds this message to the agent's view and asks once more; a second
     turn with no tool call goes to the answer as before. Only the user part is sent. -->
<!-- system -->
(unused: the agent's own system prompt is `assistant_system`)
<!-- user -->
Tu n'as appelé aucun outil. Si la question porte sur les retours, les thèmes, les bugs, le classement ou une
story de Cadenza, appelle l'outil qui y répond : `get_bug_triage` pour les bugs, `get_themes` pour les thèmes
et ce qui monte, `get_ranking` pour le classement, `get_object` pour un objet précis par sa clé
(`REQ-<n>` pour le détail et le rang d'une demande, `FB-<n>`, `TH-<n>`, `US-<n>` : <n> est le numéro qu'un
outil ou la PO a donné), `search_feedback` pour des retours précis, `get_activity` pour ce qui s'est passé (une
analyse, une priorisation, « depuis hier »). Si aucun outil ne s'applique (une salutation, une question sur
toi), réponds sans outil.
