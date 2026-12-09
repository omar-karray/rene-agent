---
title: "Question sets"
description: "What a question set is, how its handles and the reason behind each question work, and which sets are read-only."
sidebar:
  order: 150
---

<!-- to write: opening paragraph: what this page answers and who it is for (console user, developer) -->

## What a question set is

<!-- to write: definition -->

## Handles

<!-- to write: how questions point at data -->

## Each question's why

<!-- to write: rationale -->

## Read-only sets

<!-- to write: which -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

The Question sets screen (`/console/questions`) writes sets of questions to ask René in the chat, about the objects
the data holds right now, each with what a right answer must call, state and cite. The same set can be asked by
hand in the chat and run by the assistant evaluation. It is a console tool, not one of René's graphs: it reads
René's state without changing it and writes nothing but its own files.

#### Who does what

The rule of the whole project applies: the model reads and writes, code computes.

- **Code picks the subjects.** For each question, code chooses a layer of the evaluation, an angle (what a PO wants
  to know about one kind of object: a request's rank, a theme's trend, a count, a wiki section) and the object,
  named by a handle such as « the request at rank 2 » or « the largest theme ». Seeded: the same data, settings and
  seed give the same subjects.
- **Code computes the expected answer**: the handle resolved on the data read (the figures and the objects to
  cite), and the tools a good answer calls first. The model never sees, writes or guesses an expected fact.
- **The model words the question**, in French, the way a PO would type it, one structured call per question,
  checked by code with one retry; a question refused twice is dropped and the set says why.

The graph is `questiongen`: `read_state` → `pick_subjects` → `write_questions` → `save_set` (see
[Graphs](/console/runs/)). It writes with the **active model**, like the chat; with Replay active (recorded answers
only) it cannot start.

#### The form

« New set » takes:

- **Questions**: 1 to 40.
- **Layers**: weights over the evaluation's seven layers (Objects; Backlog; Figures; Wiki; Docs and method; News,
  work, customers; Safety), or the evaluation's own mix.
- **Seed**: same data and seed, same objects; or a random one.
- **Instruction** (optional, 500 characters at most): steers the wording in French (tone, situation, vocabulary). It
  never changes the objects, the layers or the expected facts, and it is refused if it holds an e-mail address, a
  link or a phone number.

« Write N questions » starts the set in the background; its steps are followed live. A set is refused while another is being
written, or while an ingest, an analysis, a prioritize run or a reset changes the data it would read.

#### The set view

A set opens as a table, one row per question:

- **#**: the question's id and its layer.
- **Question**: the text, ready to paste in the chat, with a copy button; under it, the angle code picked.
- **Expected tool**: the tools a right answer calls first (tools not built yet are shown as « planned »).
- **Expected facts**: the figures and the objects a right answer states and cites, computed by code.
- **Thread**: a field for the chat thread the question was asked in. Paste the thread id from the chat's header
  (`chat-` followed by 32 hexadecimal characters); it is saved into the set file on Enter or when the field loses
  focus, and refused if it is not a thread id.

Above the table: « Copy all » (every question, one per line), a set picker, and how the set was made: the model, the
calls, the tokens and the time, the seed, the analysis and prioritize runs whose data it read, the number of feedback
and ranked requests, the prompt version, the instruction if any, the layers the data could not fill, and the
questions the checks dropped.

#### The file

Each set is one YAML file, `evals/assistant/sets/<set>.yaml`. Every question holds the same keys as the
evaluation's own questions (`evals/assistant/questions.yaml`): its id, layer, question template with its object
markers, bindings, tools, planned tools, figures, citations and safety case. The set adds what a person needs to ask
it by hand and check the answer: the text as written on this data, the expected facts, the objects it is about, and
the thread id. The file also records how it was made. Writes are atomic.

So the same set runs in the evaluation:

```
make eval-assistant SET=<set>
```

The evaluation reads the set like its own file and resolves every handle again on the data it runs on, so a set
stays valid after the data changes. Code: `api/app/questiongen/`, `web/app/console/questions/`.
