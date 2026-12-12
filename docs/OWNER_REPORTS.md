# The owner's reports while testing René (from 2026-12-12)

Every point the owner reports, in their order, with what the lead found and where it is fixed. Steps refer to
`docs/RENE_TEST_SUITE.md`. Status: noted → lane → merged (rev2/ui-pass) → checked by the owner.

| # | Date | Area | The owner's report | Found | Lane | Status |
|---|---|---|---|---|---|---|
| R1 | 12-12 | Chat · rename | René says « je n'ai encore rien changé… souhaitez-vous que je propose » after proposing; the card sits above his text and turns into « C'est fait » in place, so it reads before the click; « ok c'est fait » made him propose again (thread chat-c195…) | the answer prompt's « rien changé » rule over-applied; no check of a denied card; stale focus card; intent read the ack as a change | `rev2/rene-logic-1` | lane |
| R2 | 12-12 | Chat · rename | « propose un nom plus descriptif » got a question, the card only after « oui » (thread chat-30b9…) | same rule; the agent held back the tool | `rev2/rene-logic-1` | lane |
| R3 | 12-12 | Screens | René's accepted title marked « Vous »; bug sheet « Revoir avec René » sends `/story`; split line 13 vs 8; launcher over decision bars | `po_title` holds René's words; derived writer from the change log | `ui/open-points` | lane |
| R4 | 12-12 | Flux · « Recevoir un retour client » modal | Not centred. At the end it sends `/analyser` to René's chat: not wanted. Must show clearly what is passed to the cloud model; pick the model with a chip; write one's own feedback instead of generating; a switch: into the analysis pipeline, or left unread. The only modal admins and reviewers use: meant for testing René with feedback and analyses | centred beside the docked chat (`sample-dialog.tsx` `beside`); `lib/sample.ts` `handOff` → `analyseCommand` sends `/analyser FB-n` to the chat; the generator's settings and prompt are not shown; the model is the batch's, fixed | `ui/sample-modal` | lane |
| R5 | 12-12 | PO edits in the UI (next lane) | Not everywhere: only in the panel's title and a few chosen places where the change belongs, never in the cards or the rows | rule for the lane « the PO changes things in the UI »: edits live in the side panel (header title, chosen fields), lists and cards stay read-only with the « Vous » mark | next lane | noted |
