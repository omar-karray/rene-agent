---
title: "Privacy"
description: "How personal data is masked before anything reaches the cloud model, and how that is checked."
sidebar:
  order: 140
---

This page describes how René keeps personal data away from the cloud model: what is masked, the placeholders, where the masking runs and how it is proven. It is written for technical reviewers and developers. The rule is enforced in code: no raw personal data goes to a third-party provider, and embeddings never go to a cloud API at all. A provider is masked by its **privacy class**, never by its name: Mistral, and any provider an administrator adds in the console without confirming it is self-hosted, are third-party; the self-hosted model server is not, and text sent there stays on the machine.

## What is masked

Masking is pseudonymisation: a personal value becomes a stable placeholder on its way out, and the placeholder is restored on its way back. Code in `api/app/core/redaction.py` detects two kinds of value:

- **Patterns**: e-mail addresses, phone numbers (French national and international forms) and URLs.
- **Names from René's own data, never guessed**: the people (feedback authors, the accounts' contacts, Cadenza's team) and the customer organisations (account names, the distinctive words of those names, their domains). A name is matched without regard to case and accents, on word boundaries, the longest first (a full name before a first name). A single word of a name is matched only when written with a capital, and common words, particles and last names that are everyday words are never matched alone.

What is not masked: Cadenza's own name, its products and modules, ids and keys (René's evidence relies on them, and an id identifies no one outside René's database), dates, amounts and figures. A person or a company named in a text but absent from René's data is not caught: there is no guessing.

The lexicon is read at each cloud call from the database (the accounts and every feedback author) and from files (the CRM file, the company's team, the dataset's authors and the generator's batches). A feedback author ingested a second ago is therefore known. A source that cannot be read fails the call before anything is sent.

## Placeholders

| Placeholder | Replaces |
|---|---|
| `[PERSONNE_<n>]` | A person's name |
| `[ORGANISATION_<n>]` | A customer organisation |
| `[EMAIL_<n>]` | An e-mail address |
| `[TELEPHONE_<n>]` | A phone number |
| `[URL_<n>]` | A URL |

The placeholders are French, like the prompts around them, so the model reads « [PERSONNE_2] signale… » as a sentence. They use square brackets, which none of René's delimiters use. They are numbered per kind by first appearance across one payload, so a growing conversation sent again whole keeps its numbers. One written value gets one placeholder: « Hexalis » and « Groupe Hexalis » are two values, each restoring to its own exact words, which is what keeps a restored quote a word-for-word copy of the customer's text.

## Where masking runs

Masking lives inside `LLMClient`, in `api/app/core/llm/client.py`, in the package that talks to chat models, so no graph knows about placeholders. A client built for a third-party provider holds a masker; each call, its retry included, gets one masking so a value keeps one placeholder across the whole payload.

<figure class="diagram">

```mermaid
flowchart LR
  accTitle: Masking around a cloud call
  accDescr: The text a graph wants to send, with names, e-mails, phone numbers and URLs, is masked into placeholders. The masked text goes to the cloud provider. The answer, with placeholders, is restored to the real values before any code reads it. The call log keeps the masked text.
  text[Text from a graph<br/>customer words, names]
  mask[Mask<br/>placeholders]
  cloud[Cloud provider<br/>Mistral or any third-party]
  unmask[Restore<br/>real values]
  graph[Graph code<br/>reads the answer]
  log[Call log<br/>masked text only]
  text --> mask --> cloud --> unmask --> graph
  mask --> log
  class text,graph,log src
  class mask,unmask step
  class cloud ext
```

<figcaption>Masking out, restoring back, inside the provider layer; the log shows what left the machine.</figcaption>
</figure>

- **Out:** every message's text, tool results, tool-call arguments and the retry's error text.
- **Back, before any code reads them:** a structured answer (before the caller's check, so a restored quote is compared with the customer's own words), the tool calls of a tool turn (before the tool runs), each streamed snapshot (a placeholder cut in the middle is held back) and the playground's free text.
- **The call log** records what the chat model received and answered, the masked text, and never the mapping.

Calls to a self-hosted provider are not masked: the text never leaves the machine. **The PO's name** follows the same rule: the assistant's prompts say it only to a self-hosted provider, and no cloud provider ever receives it.

The feedback generator, a developer tool that also writes Flux's test feedback, may run on a cloud model. It uses a different guard: a one-way gate that refuses any text not built from the fictional company's canon or the run's own answers, then still scrubs e-mail addresses and phone numbers. That guard unlocks the generator's client only; René's router still requires the masker.

## How it is checked

- **`make pii-check`** and the console's « Privacy » check scan the calls of the call log made on the Mistral provider: instructions, messages, tool results and the model's answer. They use the masking's own detectors on today's lexicon. The check passes with 0 findings; each finding is reported with its run, call and step, so a leak can be traced to its prompt. It is read-only: one query, nothing written, nothing sent.
- **Tests** prove that a cloud client cannot exist without a redactor, that it sends only masked text for every call shape (structured, tool turn, stream), and that René's router refuses the generator's guard as a substitute.
- **The limit, stated plainly:** the check reads the calls logged on Mistral only, not those of another third-party provider added in the console, which the masking covers but the check does not scan. It cannot see a name absent from René's data, since that name is not in the lexicon. It covers the calls the graphs log; the question-set writer logs no call, and its masking is proven by the offline tests.

## Related

- [Models and providers](/core/models/): the providers, their privacy class and where embeddings run.
- [Trust](/core/trust/): customer text as data, and the rest of the safeguards.
- [Commands](/core/commands/): `pii-check` and the other checks.
