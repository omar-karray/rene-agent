---
title: "The assistant graph"
description: "How the assistant graph runs a turn: tools, skills, proposals, the answer check and fallback, threads and the budget."
sidebar:
  order: 90
---

This page describes the `assistant` graph that runs René's chat: what one turn does, which tools the model can call, how skills and proposals work, how the answer is checked, and where a conversation is stored. It is written for developers and technical reviewers. The model reads through tools and writes the answer; code computes every figure, checks every citation and holds every write behind the PO's decision. For what the assistant answers and how the PO uses it, see [René, the assistant](/assistant/).

A **turn** is one PO message and René's answer. A **thread** is a conversation, checkpointed in Postgres under `chat-<uuid>`.

## The turn graph

The chat is a small hand-written loop rather than a prebuilt agent, so every model call goes through the same provider layer, and code checks sit inside the loop.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: The assistant graph
  accDescr: Prepare runs first and decides where the turn goes. A step of the guided analysis goes to guide, and a bare number naming several objects goes to clarify; both are answered by code with no model call. Otherwise the agent picks a tool, the tools node runs it and returns to the agent, for at most 4 rounds, an invalid call getting one retry. When the agent has no tool call, or the cap is reached, the answer node writes the structured answer, which code checks.
  prepare[prepare<br/>code]
  guide[guide<br/>code]
  clarify[clarify<br/>code]
  agent[agent<br/>model picks one tool]
  tools[tools<br/>code runs the tool]
  answer[answer<br/>model, checked by code]
  prepare --> guide
  prepare --> clarify
  prepare --> agent
  agent --> tools
  tools --> agent
  agent --> answer
  class prepare,guide,clarify,tools step
  class agent,answer ext
```

<figcaption>One tool per round, at most 4 rounds; `guide` and `clarify` answer by code alone.</figcaption>
</figure>

- **`prepare`** (code) does everything before the model's first call. It adds the PO's message and trusted notes (the page, the selection, where each story of the thread stands, the thread's proposals), settles a bare number such as « #382 » by code, starts the skill a command names, resolves what the PO's words point at and fetches those objects (at most 3), and tells the model what happened since the PO's last message.
- **`guide`** (code) runs a step of the guided analysis with no model call.
- **`clarify`** (code) asks which object a bare number names when it names several.
- **`agent`** (model) picks one tool with native tool calling. Its arguments are validated by code; an invalid call gets one retry, with the error as its answer. A turn has at most 4 tool rounds and a bounded number of model calls in tool turns.
- **`tools`** (code) runs the tool and wraps its result as delimited data inside `<donnees_outil>`. The same read twice in one turn returns a short note instead of a second copy.
- **`answer`** (model) writes a structured answer: the text first, so it streams first, then the references it cites as keys.

Node names are part of every stored checkpoint, so they do not change.

## Tool sets

The read tools in the default set are general: each takes a type, so one tool covers every object.

| Tool | Reads |
|---|---|
| `get_items` | 1 to 8 objects by key (request, feedback, theme, story, backlog item, account, wiki or docs section, module), each whole, with linked objects on request |
| `list_items` | A type listed, filtered and sorted by code, with its true total: the ranking, the bug triage, rising themes, recent feedback, needs, stories, backlog items, accounts, modules |
| `count_items` | A type counted with the same filters, optionally grouped |
| `search` | One search over feedback, requests, themes, the backlog, the Cadenza wiki and this documentation |
| `get_method` | The method as the code applies it: rules, formulas, thresholds, with a worked example |
| `get_activity` | What changed since a conversation's last visit |
| `simulate_ranking` | A what-if over the plan, by code, never saved |
| `draft_story` | Starts the stories graph, only when the PO's own message asks for a story, at most once per turn |

Three more tools write a proposal and nothing else: `propose_rename` and `propose_priority`, bound only when the `ASSISTANT_WRITES` setting is on, and `propose_merge`, `propose_move` and `propose_delete`, bound only inside the organising skill. The `ASSISTANT_TOOLS` setting chooses between this default set and a named set of thirteen tools; the write tools are the same in both.

There is **no Plane tool**. A story reaches Plane only through the stories graph's pause.

Tools that read customer text or published pages count as untrusted for two guards: the focus moves only on what a call chose before any customer text was read, and a write may name only an object the PO named, had on screen, or saw in the conversation before such text was read.

## Skills

A **skill** is a guided method the PO starts, never the model. Each skill is a folder under `api/app/assistant/skills/` with a `SKILL.md`: a front matter (name, French title, one-line description, version, a list of at most 7 tools) and a body written in French as the method.

| Skill | Command | What it does |
|---|---|---|
| `analyser` | `/analyser` | Code drives the guided analysis; René answers the PO's questions between two decisions with read tools |
| `organiser` | `/organiser` | René proposes one change at a time on requests, each decided on its card |
| `point` | `/point` | René reports what changed since the PO's last visit and what waits for her, every figure from a tool |

**Progressive disclosure.** The system prompt lists each skill's title and description. When the PO starts one, by a command in her message or a button (`POST /assistant/threads/{id}/skill`), code records its name in the thread's focus, loads its body into the system prompt and narrows the bound tools to its list. « Quitter » (`DELETE …/skill`) clears it. The model never starts, suggests or leaves a skill, so a customer text cannot start one either.

## Proposals and the changes graph

When a write tool is bound and the PO asked for the change, the tool writes a `change_proposal` row and nothing else. The `changes` graph for that proposal pauses at an `interrupt()`, and only the PO's decision applies it: the card's buttons (`POST /proposals/{id}/decision`) or a typed « oui » or « non » that code reads. The model never applies anything. Code tells the model where each recent proposal stands, as trusted notes. See [Changes and undo](/core/changes/).

## Answer check and fallback

The `answer` call is checked by code before the PO reads it. The check refuses an answer that:

- cites an object no tool showed (a wiki or docs section only counts once a tool of this turn rendered it);
- links a key to another object, or names a section by words that are not its heading;
- writes a figure that is not in the data the turn read;
- rewrites a story the PO already sees on its card.

Before each check, code removes links to objects the turn never read, keeping their words. A refusal is fed back in French for one retry (the PO's view resets). On the last attempt code mends a section link whose words do not name the section. If the answer is refused twice, code writes the answer itself with no model call: a short question built from the turn's objects (« Je ne suis pas sûr de ce que vous cherchez à propos de… »), with what the tools returned folded under it. When the PO asked René to compute and the refusal was a figure no data gave, code says René does not compute and lists the figures it read.

## Threads and checkpoints

The checkpoint of a thread is the record of the conversation. The `chat_thread` table is a projection of it, written by code at the start and end of each turn, so the history can list and search conversations without opening every checkpoint: the title (the first question, cut at a word boundary, or the PO's rename), the number of exchanges and the text, with a folded copy for a search that ignores case and accents. Deleting a conversation erases the checkpoint, the row and the text of the model calls of its runs.

A turn runs in a background task of the API, so a closed tab never stops it. Events are published through a hub with a sequence number per thread, and `GET /assistant/threads/{id}/events` streams them as server-sent events; a subscriber resumes after the last number it saw. Each turn is a run of graph `assistant`, recorded with its steps, its tool calls and the budget of each model call. A turn that fails after its run started stays in the thread as an error entry.

## Budget

Code enforces what each model call may hold and reports it per call in the run's stats. Tokens are estimated as characters divided by 4, rounded up: a written rule, never a tokenizer.

| Block | Limit in tokens | When over |
|---|---|---|
| Instructions and tool specs | 1,500 | Reported only: the text is fixed |
| Focus (the working set) | 400 | Lines past the limit become « et N autres » |
| History | 1,200 | The oldest exchanges are left out; the newest is always kept |
| This turn's tool results | 4,000 | The newest is kept whole, older ones abridged to their facts, then to their keys |
| Total | 8,000 | Reported |

The history holds the last 6 exchanges, each question followed by one line per tool result of its turn. With a `CONTEXT_WINDOW` setting, a call that reaches 80 % of the model's context length is logged as a warning.

## Related

- [René, the assistant](/assistant/): how the PO uses the chat.
- [Changes and undo](/core/changes/): the graph a proposal waits in.
- [Trust](/core/trust/): customer text in tool results, and why the model cannot write.
- [Knowledge index](/core/knowledge/): what the `search` tool reads for the wiki and the docs.
