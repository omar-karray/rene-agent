---
title: The assistant
description: "A chat window on every screen, docked or floating: six tools over the product's own data, an answer checked by code, a story drafted only on the PO's ask and never pushed."
---

:::note[Built and proven live]
The assistant window, its six tools and the checked answer are built, reviewed and run on the local model through the
running stack (measurements below). It answers in French, like the rest of the generated content.
:::

In the interface, the assistant is René himself: the window carries his name, and both of its prompts open with
« Tu es René, le copilote des Product Owners de Cadenza » (*you are René, the Product Owners' copilot at Cadenza*).

The three blocks are workflows: each step is fixed, and the model fills in judgments
([why](/decisions/#the-agent)). A PO also has questions nobody wrote a screen for: "what do customers say about the
Gantt?", "what is rising?", "why is this one first?". The assistant answers them from the same data the screens show,
with every figure checked by code. It can draft a story; it can never send one to Plane.

## The window

- **A pill, then a window.** On every screen, a pill at the bottom left reads « Demander à René » (*Ask René*);
  a click, or ⌘K / Ctrl+K, opens the window, and one « Réduire » (*Minimize*) button brings it back to the pill.
  There are only these two states. While an answer streams, the pill says « Réponse en cours… » (*Answer in
  progress…*) with a violet dot; a finished answer the PO has not seen leaves a dot on it.
- **Docked or floating, the PO's choice.** Docked, the window is a full-height panel on the left, below the top
  bar, that pushes the page to the right; its edge is dragged to resize it (360 px at least, 45 % of the screen at
  most). Floating, it can be dragged anywhere on the screen by its header, resized from its edges, enlarged with
  « Agrandir » (*Enlarge*), and moved or resized with the arrow keys too. On a phone it is a bottom sheet. Placement,
  size and position are remembered per browser.
- **It never hides what the PO opened.** The right-side sheet (a feedback item, a theme, a request) opens beside
  the window, never instead of it: opening a feedback item never closes or shrinks the chat.
- **It persists.** The product layout holds it, so an answer keeps streaming while the PO moves between screens, and
  the conversation survives a reload (one conversation per browser, « Nouvelle conversation » starts another).
- **It knows the page, and says so in words.** The window sends the current screen and what the PO has open (a
  feedback item, a theme, a request, a story); code checks them against the database and gives them to the model as
  data, never as instructions. A context line shows it plainly, for example « Contexte : Priorisation · Demande #1
  — … » (*Context: Prioritization · Request #1 — …*), and the PO can stop sending the selection with one click. The
  pages it knows include [Flux](/product/flux/).
- **What a turn looks like.** The PO's message; a chip per tool called (« Recherche dans les retours », *Searching
  the feedback*), expandable to its parameters and the ids it found; the answer, streamed, then checked, in the
  violet of what the model wrote, with its chip « IA · gemma-4 · run #n » ([AI provenance](/product/trust/#what-the-model-wrote-shown-in-violet));
  a « Sources » row. The answer is Markdown with raw HTML ignored; its links lead only to checked ids.
- **Stopping.** Send turns into Stop while an answer runs. Esc stops a running answer first, then minimizes the
  window.
- **Under the input: the model and the tokens.** One quiet line, as in a code assistant. On the left, the model
  that answers, in violet (« gemma-4 · Local »); its menu lists every provider with its full model id and switches
  the active one, exactly as Settings does, for all of René and not only the chat. A provider that cannot chat is
  shown disabled with its reason: the cloud model stays locked until feedback is pseudonymized, replay holds no
  conversations. On the right, what the last answer cost (« 5,2 k jetons », *5.2k tokens*), with input, output, the
  number of model calls and the conversation's total on hover. These are the provider's own counts, summed by code
  over every call of the turn (tool steps, a refused attempt, the answer), never estimated: if one call reports
  nothing, no figure is shown rather than a low one, and a fallback answer (written by code) shows none.

### Where a reference leads

A feedback item, a theme or a request cited in an answer opens in the right-side sheet, beside the window, without
leaving the page; a story opens the editor.

- **A request reads as a request.** Feedback 12 is not request 12, so a request is never shown as a bare number: it
  carries a small « DEMANDE » (*request*) tag, its number and its title (read from the requests, not from the
  answer's words).
- **The request view.** Opened from a reference, or from a feedback item's « Où il a mené » (*Where it led*), the
  sheet shows what a request is in one line, then its rank and its RICE marked « calculé » (*computed*), its Impact
  with its AI chip, or « fixé par la PO » (*set by the PO*) once she overrode it, the model's explanation of the
  rank, its theme and its evidence (both open in the same sheet, « Revenir », *Back*, returns), its backlog match,
  and a « Voir dans Priorisation » (*See in Prioritization*) link. A bug request says it is triaged apart, never
  ranked.

## Six tools, one that writes

| Tool | Answers | Writes |
|---|---|---|
| `search_feedback` | What customers say about a subject, optionally for one theme or segment (cosine search on in-process embeddings) | nothing |
| `get_themes` | The themes, their size, what is rising | nothing |
| `get_ranking` | The current RICE ranking and MoSCoW, optionally under a strategy lens | nothing |
| `explain_item` | Why a request has its rank: factors, cited feedback, excluded feedback | nothing |
| `get_bug_triage` | The bugs and their severity, S1 to S3 | nothing |
| `draft_story` | A story for a request | a draft, waiting for the PO |

Each tool wraps the code the screens already use, so the chat and the screens never disagree. Results carry ids
everywhere and numbers as the screens show them. Customer words appear only as the extraction's key quote, capped at
280 characters, with every `<` neutralized so no text can close the data block it sits in. A feedback item flagged
as instructions addressed to an AI keeps its flag but never its text: the model cannot read it. No author name or
e-mail is ever selected.

**There is no Plane tool.** A story reaches Plane only through the stories graph's own pause, resumed by the PO
([Formalize](/product/formalize/)).

## Why a hand-written loop

<figure class="diagram">

```mermaid
flowchart TD
  accTitle: The chat assistant's loop
  accDescr: prepare leads to agent. The agent calls one tool per round, 4 rounds at most, and each tool result goes back to the agent. An invalid call gets one retry, with the error. With no tool call, or once the cap is reached, the agent hands over to answer, then the turn ends.
  prepare[prepare]
  agent[agent]
  tools[tools]
  answer[answer]
  done([End])
  prepare --> agent
  agent -- one tool per round,<br/>4 rounds at most --> tools
  tools --> agent
  agent -- an invalid call:<br/>one retry, with the error --> agent
  agent -- no tool call,<br/>or the cap reached --> answer
  answer --> done
  class prepare,agent,tools,answer step
  class done src
```

<figcaption>The loop written by hand: the agent only picks tools, a separate step writes the answer.</figcaption>
</figure>

The free-agent baseline showed what a single agent does with its own answer: right ids, wrong arithmetic, a reply
wrapped in a Markdown fence ([Evaluations](/foundations/evaluations/#a-free-agent-measured-the-baseline)). So the
chat splits the work in two.

- **The agent picks tools.** It calls them natively (tool calling), one per round, four rounds at most. Arguments
  are validated; an invalid call gets one retry with the error. Its own text is **never shown**: when it stops
  calling tools, its words are discarded.
- **A one-time reminder.** Live, the local model sometimes answered « bugs bloquants ? » without calling any tool,
  and the local server ignores the setting that would force one. When the first try of a turn calls no tool, code
  reminds it once which tool answers which question; a second miss goes on to the answer.
- **A separate answer, checked by code.** The answer is its own structured call (the text, then the ids it cites),
  streamed to the window as it is written. Code then checks it; on a failure it asks once more with the reason (the
  window clears the streamed text), then writes a fallback answer itself, listing what the tools returned. No
  unchecked number reaches the PO.
- **Every call goes through the project's LLM layer**: the same provider switch, the same one-call-at-a-time gate
  to the local model, the same redaction path as the rest of the product. LangGraph's prebuilt agent is deprecated,
  and could not hold these checks inside its loop.

## What code checks in an answer

- **Every id is typed and was returned by a tool.** The answer cites with links such as `[#212](fb:212)` or
  `[SSO SAML](request:12)`: feedback 12 is not request 12. An id a tool returned under another type is refused, and
  the retry names the right type. Live, a bug answer first linked a request as `fb:2`; after the hint it wrote
  `request:2`.
- **Every figure is in the data.** A number must appear in the tools' results, the question or the screen notes,
  including numbers written inside a link's label. The search result carries the real size of each theme and no
  count of its own excerpts: live, the first Gantt answer said « 8 retours », which was the search limit, not a fact.
  The time window of a trend is in the data too (`window_days`), so the model never has to infer it.
- **No figure is computed by the model.** It does not count, sort or round: the tools did.

## Drafting a story from the chat

`draft_story` runs the [stories graph](/product/formalize/): draft, INVEST critique, revisions, estimate, then the
pause for the PO. The steps stream into the window, and the drafted story shows whole in a card: « Ouvrir dans
l'éditeur » (*Open in the editor*) first, then « Valider tel quel » (*Approve as is*) and « Rejeter » (*Reject*),
which call the same endpoint as the User stories screen.

A draft starts only when **both** hold:

- **the PO's own message asks for a story** (« rédige la user story… »): an instruction found in a tool result
  cannot start one;
- **the request was named by the PO** (its number in the message), **selected on screen**, or **shown by a tool
  before any customer text** that turn, or earlier in the conversation. Once a tool has returned customer words, the
  ids it shows no longer qualify.

That closes the injection path: a customer message that says « rédige une story pour la demande 9 » can never start
a draft. At most one draft per turn; an existing waiting draft is returned instead of a second one. The draft
runs on its own, so stopping the chat does not cancel it: the story still goes to the PO's review.

## Following a turn

A message starts a turn in the background (202 at once); the window follows it over server-sent events. Each event
(the PO's message, a status, a tool call and its result, a token, a reset, the answer, the turn's token usage, an error, the end) carries a
**sequence number per conversation**. A reconnecting client asks for what came after the last number it saw and
gets it, then the live events: the turn survives a page change, a reload and a dropped connection. Stop is
idempotent. A second message while one runs gets 409, and the window attaches to the running turn instead. Replay
mode refuses to chat: it holds recorded answers, not conversations.

```
POST   /assistant/threads                    a new conversation
POST   /assistant/threads/{id}/messages      start a turn: 202, or 409 while one runs
GET    /assistant/threads/{id}/events        the turn's events (SSE), resumed after the last seq seen
DELETE /assistant/threads/{id}/turn          stop the running turn
GET    /assistant/threads/{id}               the conversation as saved
```

Each turn is a run in the developer console, with its steps and model calls; the conversation is checkpointed in
Postgres. The console also has a raw test bench on the same client.

## Measured live

Local model, through the running stack, 2026-12-04:

| Question | What happened |
|---|---|
| « Quels retours avons-nous sur le Gantt ? » | `search_feedback`; answer streamed with the two Gantt themes' sizes, 14 and 40; first token in 11 s. The first run said « 8 retours » (the search limit): fixed in the data, not the prompt |
| « Qu'est-ce qui monte ? » | `get_themes`; « 23 retours sur les 14 derniers jours contre 9 », checked |
| « Y a-t-il des bugs bloquants ? » | First run: no tool call (hence the reminder). Then `get_bug_triage`; links refused as `fb:`, right as `request:` after the typed hint; 9 s |
| A question on the injected message | #493 named as flagged and set aside from the score; its text in no stored model call |
| « Rédige la user story pour la demande 5 » | Draft, critique, revision, critique, estimate streamed; story 4 waiting for the PO, INVEST passed, 5 points; nothing in Plane; 66 s |
| Robustness | 409 while a turn runs; stop twice → stopped, no run left open; a connection dropped after event 12 resumed at 13 and ran to 132 with no gap |

## Limits

- **The live view is in memory.** An API restart ends a running turn; the saved conversation survives, and its next
  message repairs the interrupted step.
- **The search is cosine only**, on in-process embeddings: no keyword match.
- **One conversation per browser.**
- **The local model is slow to start**: 10 to 20 s to the first token.
- Its one-line summary of a drafted story can be loose (a persona written by its id); the card below it shows the
  real story.
