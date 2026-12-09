# Owner test guide: what was built on 2026-12-07

Internal (never published, rule 14). One pass through everything merged today, in an order that keeps the Mac
mini to one job at a time: the analysis runs on the local model, René and the workbench run on Mistral meanwhile.

For each test, note **ok / not ok** and one line on anything surprising. A run id (RUN-n), a key (REQ-n, TH-n,
FB-n) or a screenshot helps the lead find it fast.

## The feature list

| Id | Feature | Where | ADR |
|---|---|---|---|
| P0 | **Typed keys** everywhere: FB-n, REQ-n, TH-n, US-n, CAD-n, ACC-n, RUN-n, `wiki:n`, `doc:n`; René's answers cite them as clickable chips | chat, every page | 060 |
| P1 | **René keeps a focus**: the object you talk about stays the subject of follow-ups (« et ses retours ? ») | chat | 061 |
| P2 | **One model per graph**, set in the console; the PO picks the chat's model; replay stays global | console Settings → Models, chat model picker | 062 |
| W2 | **The model, not only the provider**: Mistral medium / small (an allowed list) | same places | 066 |
| P3 | **PO changes with undo**: rename a request or a theme, a change log, undo by code. René proposing a rename himself is behind `ASSISTANT_WRITES` (off) | request and theme pages | 063 |
| P4 | **René knows what happened**: an activity feed (14 event types, who did it), a digest at the start of each message, the `get_activity` tool, chat chips when a run ends, a console Activity page | chat, console Activity | 064 |
| P5 | **Six general read tools** (`get_items`, `list_items`, `count_items`, `search`, `get_method`, `get_activity`) behind `ASSISTANT_TOOLS=six`, off by default: tool descriptions −35 % | needs a switch by the lead | 068 |
| W1 | **Generators menu** (amber): Dataset generator (load a batch → ingest → analysis by button), Question generator | console Generators | — |
| W3 | **Question workbench**: questions, René A and B side by side on two models, verdicts and comments stored in the database, export md/json | console Generators → Question generator | 067 |
| W4 | **Workbench layout and conversation switch**: three resizable, foldable panes (like Flux); questions asked one by one in fresh threads, or as one conversation; « New conversation » | same page | 067 (amended) |
| T | **Themes stage of the new analysis**: requests grouped into themes by code, named by the model (label, summary, 1–4 user problems), `feedback_theme` derived | console Runs, Insights, theme pages | 069 |

## 0. Before you reset (2 min)

1. Open René's chat, set its model to **Mistral medium**.
2. Ask one question, e.g. about a request by its key. Keep this conversation: it tests the digest in step 3.

## 1. The fresh analysis

1. Console: **Reset analysis**, then **Run analysis** (local model).
2. Console **Runs**, open the run: the graph has **4 rows**, the last one the themes stage (`load_unthemed_requests
   → assign_to_themes → group_new_themes → name_themes → save_themes`).
3. Console **Activity**: `analysis.reset` and `run.started`, user `local`.

## 2. While it runs: René on Mistral (P0, P1, P2, W2, P3, P4)

1. **Keys (P0):** ask about a REQ, a theme, a feedback by key. Chips are clickable and open the right object; the
   feedback opens in the side panel.
2. **Focus (P1):** ask about one REQ, then « et ses retours ? » without naming it: René stays on that REQ.
3. **Model (P2, W2):** switch the chat to **Mistral small**, ask once, check the model chip on the answer; switch
   back. In **Settings → Models**, change one graph's model and put it back.
4. **Rename (P3):** rename a request on its page; the new title shows everywhere; undo it.
5. **Activity (P4):** the console Activity page now lists `change.applied` / `change.undone` (actor `po`, the REQ
   key) and `settings.changed`. Filter by type and by day.

## 3. When the run ends (P4, T)

1. **Chat chip:** « Analyse terminée · voir » appears; clicking it asks René what happened.
2. **Digest:** in the conversation from step 0, send any message: René knows what happened since (reset, run,
   rename).
3. Ask « qu'est-ce qui s'est passé depuis tout à l'heure ? »: René answers from the digest or calls `get_activity`.
4. **Themes (T):** read the labels and user problems on **Insights** and on a few theme pages.
   - Does each label name the common subject, specific enough to tell it from its neighbour?
   - Any catch-all (« Améliorations », « Demandes diverses ») or feeling-word label?
   - Do a bug and a feature of the same subject share a theme?
   - Any theme that mixes two unrelated subjects?
5. **Triage:** bugs that share a theme with features are still listed.
6. **Tell the lead**, who checks the theme counts against the database, a second run writing nothing, then runs
   `make sweep-themes` (the grouping threshold) and `make eval-analysis`.

## 4. The workbench (W3, W4)

Console **Generators → Question generator**.

1. **Layout:** drag both dividers; keyboard (arrows, Shift, Home/End, Enter); double-click a divider; fold and
   unfold Questions, A and B (folding A gives its height to B). Reload: the layout is kept. Light and dark.
2. **Alone mode:** a new session, a few questions, A = Mistral medium, B = Mistral small (local once the analysis
   is done). « Launch all », then Stop on one; ▶ on one question, ↻ on another.
3. **Conversation mode:** switch it on, « New conversation », ask three questions, the third a follow-up
   (« et celle-ci ? »). Each chat shows turns 1–3 in one thread; A and B run side by side.
4. **« New conversation »** again: the next question starts at turn 1, the earlier answers stay.
5. Switch back to alone mid-session: each answer keeps its mode.
6. Verdicts (ok / partial / wrong) and comments; export **md** and **json**: conversations first, then the
   questions.
7. **Flux unchanged:** drag its divider, the `[` `]` keys, the folded rails.

## 5. Last, separately: the Dataset generator (W1)

Loading a generated batch adds feedback to the dataset. Do it **after** the sweep and the analysis eval, or accept
a reset afterwards. Generators → Dataset generator: generate, read the batch, load → ingest → analysis by button;
`batch.loaded` and `feedback.ingested` appear in Activity.

## Not in this pass

- **The six tools (P5):** the lead switches `ASSISTANT_TOOLS=six` and restarts; you run
  `make eval-assistant TOOLS=six` against the classic baseline.
- **René proposing a rename himself (P3):** needs `ASSISTANT_WRITES` on.
- **Prompt deltas to measure** (your evals): `assistant_system` v13, `assistant_answer` v7, `name_themes` v2.
