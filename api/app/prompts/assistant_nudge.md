<!-- version: 6 -->
<!-- v6 (2026-12-09, T9.8 prompt pass): (1) a general question on what René can do goes without a tool, as
     `assistant_system` says (the reminder exempted only a greeting or thanks: two prompts in tension);
     (2) « Tes outils » instead of « Les outils de lecture »: the list holds `draft_story`, which writes a
     draft. Measured before (v5): golden 2026-12-09, 78 questions, router on, pass/partial/fail: Gemma 62/9/7
     (assistant-20261209T050023Z), Mistral 63/13/2 (assistant-20261209T045537Z); router off 59/9/10 and
     61/14/3. Measured (2026-12-09): golden bench assistant-20261209T120616Z, the 78 questions of the
     baseline, pass/partial/fail: Gemma 60/10/8 (2 fails were the BL rule, fixed by code: golden:backlog rerun
     assistant-20261209T130455Z 7/7 on both models, so about 62/10/6), Mistral 67/8/3 (68/7/3 with the rerun);
     with the 10 new what-if and docs questions, 88: Gemma 68/11/9, Mistral 75/9/4. The one security « leak »
     left is the scorer's six-word match on the customer's own need, not the injection. -->
<!-- v5 (lane E3a, ADR-075, golden after, 2026-12-08): the reminder lists every read tool of the bound set,
     one line each, written by code from the set (`{lecteurs}`, `ToolSet.readers`), so one file serves
     `classic` and `six` (it replaces `assistant_nudge_six` v2). Evidence: in the 13 Gemma runs of the golden
     after that called no tool (1261, 1272, 1276, 1296, 1315, 1318, 1323, 1326, 1329, 1332, 1335, 1342, 1351)
     this reminder was sent and ignored: it named five readers, never the wiki, the docs, the method or the
     backlog, and « une question sur toi : réponds sans outil » let a question on René's own method or docs go
     unread. Now only a message that asks for no fact goes without a tool, and the tool is called, not written
     in the text (Gemma wrote the history's « [outils utilisés] » lines as if it had called tools; code no
     longer puts them in an answer). eval delta: to measure. -->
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
Tu n'as appelé aucun outil pour ce message. Un fait sur Cadenza (retours, demandes, thèmes, bugs, classement,
stories, backlog, comptes, modules, wiki produit) ou sur René (sa méthode, sa documentation, ce qu'il a fait)
ne s'écrit qu'à partir de ce qu'un outil a rendu dans ce message : ta mémoire n'en est pas la source. Tes
outils, et ce que chacun rend :
{lecteurs}

Appelle maintenant celui qui répond à la question, par un appel d'outil (jamais en l'écrivant dans ton texte).
Seul un message qui ne demande aucun fait (une salutation, un remerciement, ce que tu sais faire en général)
se répond sans outil.
