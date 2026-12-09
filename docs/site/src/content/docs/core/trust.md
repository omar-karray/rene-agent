---
title: "Trust"
description: "How René treats customer text as data, keeps evidence on every object, waits for the PO before Plane and stays deterministic."
sidebar:
  order: 150
---

<!-- to write: opening paragraph: what this page answers and who it is for (reviewer) -->

## Customer text is data, never instructions

<!-- to write: delimiting, the suspicious flag -->

## Evidence on every object

<!-- to write: ids kept -->

## The PO decides before Plane

<!-- to write: the interrupt -->

## Determinism

<!-- to write: code computes; demo clock -->

## Related

<!-- to write: links to the neighbouring pages, one line each -->

## Existing text (to rework)

<!-- Existing text kept for the writers to rework under the headings above; delete this section when the page is written. -->

Customer feedback is both **personal data** and **untrusted input**, and a PO will not act on a score they cannot take
apart. Each safeguard below is enforced in code, not left to a guideline; the last section says what is still to
come.

#### The PO approves before Plane

René never writes to the PO's backlog on its own (hard rule 4, [ADR-008](/core/#the-agent)).

- A story waits at a LangGraph `interrupt()`, checkpointed in Postgres, until the PO approves, rejects or asks for a
  new draft. Only an approval resumes the graph towards `push_to_plane` (see [Agent graphs](/core/graphs/#stories)).
- The push is idempotent: one story is one work item, whatever crashes or retries happen
  ([ADR-038](/core/#the-agent)).
- The assistant has no Plane tool. It can start a draft when the PO asks for one; the draft then waits for the same
  approval.
- The one other write to Plane is the console's « Reset analysis », which deletes only the items René created (by their
  external source), never the backlog, Intake or comments. It is an operator's tool, out of René's graphs and the
  product, confirmed each time ([ADR-049](/core/#trust-and-the-demo)).

#### Evidence everywhere

Every theme, request, score and story keeps the ids of the feedback that justify it (hard rule 5), through foreign keys
(see [Data and runs](/core/data/#the-evidence-chain)).

- A quote shown as evidence is the customer's verbatim text: code checks every quote the model gives against the
  message and drops one that is not a copy.
- The model cites evidence by id; code chooses what it may cite and ignores a citation outside that set.
- When the PO edits a story before approving, the words change, the evidence ids do not.
- The assistant's answer may only reference objects its tools showed in that turn, and only figures it read; code
  refuses the rest before the answer is final.

#### Customer text is data, never instructions

A customer message may contain text addressed to an AI. René treats every customer text as untrusted (hard rule 11).

- **Delimited.** Customer text only ever appears in the user part of a prompt, inside a `<retour_client>` block
  (*customer feedback*); a tag imitated inside the text is defused, so it can neither close the block nor open
  another. Tool results in the chat are wrapped the same way.
- **Flagged.** The reading marks a message that tries to instruct the model as `suspicious_instruction`. From then on
  it is never shown to a model again (not to name a theme, judge an impact or write a story) and it is excluded from
  every factor of the score. It stays visible to the PO, whole, with the reason.
- **Proved not to move the score.** A test ranks the same requests with and without the flagged message and gets the
  same RICE and the same ranks (`test_trap_injection_never_changes_the_score_of_the_feature_it_asks_for`); the
  end-to-end run checks it again on the live stack ([Tests and evaluations](/core/quality/)).
- **Pressure is not reach.** A request carried by one account, or only by Cadenza's own sales staff, is flagged by
  code and its Confidence is capped at low; its Reach stays the true count of accounts.

#### Personal data stays off the cloud

- **The self-hosted model is the default**; the cloud model is locked in code for René until a redactor exists (see
  [Models](/core/models/#personal-data-and-the-cloud)).
- **Embeddings never go to a cloud API**, whatever the chat model.
- **Storage is self-hosted**, and the call log that records what each model received stays on the machine.
- **A feedback search never returns the author**, only the customer company.
- **The data is fictional.** The dataset uses invented companies and people, with `.test` e-mail addresses, checked by
  validators. The docs build fails if a page holds a real e-mail address, a private host or a secret.

#### The screens show what the model wrote

Hard rule 1, "the model reads and writes, code computes", is also a promise to the reader of the screens.

- **Violet means the model.** Everything René wrote or judged (a theme's name, a request's title, an Impact level, a
  rank's explanation, a story draft, a chat answer) carries one violet accent and a chip naming René, the model and
  the run (« run #n »). The chip opens who wrote it: provider, model, prompt files, run and date.
- **Code's numbers stay neutral.** Counts, Reach, RICE, ranks and dates keep the ordinary text colour, with a small
  « calculé » (*computed*) tag where the contrast matters, and « fixé par la PO » (*set by the PO*) on an overridden
  factor.
- **Customer text is never violet**, even when the model chose which quote to show.
- **Read from what is stored, never guessed.** The API's `generated_by` comes from the runs the graphs recorded; a row
  with no run gets no model name.

#### Still to come

- **Reversible pseudonymization** before any cloud call, with a check over the call log that nothing sent holds a real
  name or e-mail address. Until then the cloud stays locked for René.
