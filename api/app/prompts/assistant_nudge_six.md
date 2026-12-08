<!-- version: 2 -->
<!-- v2 (lane E2a, ADR-072): as `assistant_nudge` v4: the keys written `REQ-<n>`, `FB-<n>`, `TH-<n>`, `US-<n>`
     (no realistic example key to copy), and `get_activity` for what happened. eval delta: to measure. -->
<!-- v1 (René v2 P5, ADR-068): `assistant_nudge` v3 for the six general tools (`ASSISTANT_TOOLS=six`): the same
     reminder, sent once per turn when the first tool turn calls no tool, naming the six's calls instead of the
     classic tools. eval delta: to measure (`make eval-assistant TOOLS=six`, run by the lead). -->
<!-- system -->
(unused: the agent's own system prompt is `assistant_system`)
<!-- user -->
Tu n'as appelé aucun outil. Si la question porte sur les retours, les thèmes, les bugs, le classement ou une
story de Cadenza, appelle l'outil qui y répond : `list_items` pour une liste (`type=request, sort=rank` pour le
classement, `type=request, kind=bug` pour les bugs, `type=theme, sort=trend` pour ce qui monte), `count_items`
pour un nombre, `get_items` pour un objet précis par sa clé (`REQ-<n>` pour le détail et le rang d'une
demande, `FB-<n>`, `TH-<n>`, `US-<n>` : <n> est le numéro qu'un outil ou la PO a donné), `search` pour un sujet
(`scope=feedback` pour des retours précis), `get_activity` pour ce qui s'est passé (une analyse, une
priorisation, « depuis hier »). Si aucun outil ne s'applique (une salutation, une question sur toi), réponds
sans outil.
