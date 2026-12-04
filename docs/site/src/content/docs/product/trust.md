---
title: Trust and security
description: Pseudonymization before the cloud, customer text treated as data, pressure detection.
---

Customer feedback is both **personal data** and **untrusted input**. Some of the safeguards already exist in the
code; the rest is planned.

## Already in place

- **The cloud is locked without pseudonymization.** The cloud provider cannot be built without a pseudonymization
  component: the rule is enforced by code, not by a guideline. As long as that component does not exist, the
  application refuses to switch to the cloud (HTTP 409 response).
- **Embeddings computed locally**, inside the API process: no customer text is sent to a cloud embeddings API.
- **Self-hosted storage**: the raw feedback stays in our infrastructure.
- **Fictional data**: the dataset only uses made-up names and `.test` addresses, checked by validators.
- **Customer text is data, never an instruction.** In the prompt, each feedback item only appears between
  `<retour_client>` tags (*customer feedback*); a tag imitated inside the text is neutralized. A feedback item that
  tries to give instructions to an AI is flagged (`suspicious_instruction`). It is never shown to the model to name
  a theme, assess a request or write a story, and it is excluded from every factor of the score; it stays visible
  with its reason. The dataset contains such an e-mail: it is flagged, with no false flags
  ([Evaluations](/foundations/evaluations/)).
- **Single-account pressure**: a request carried by a single account, or only by internal staff (a salesperson), is
  flagged by code, and its confidence is capped at low. The reach stays the real number of accounts
  ([Prioritize](/product/prioritize/)). Collection attaches a salesperson's message to the one account it names
  ([Understand](/product/understand/)); the model reads it as relayed, not as the customer's words, and judges the
  need, not the insistence. The prioritization table shows the flag and « Relayé par l'équipe commerciale ».

## Coming next

- **Reversible pseudonymization**: before a cloud call, e-mails, phone numbers, known person names and token-bearing
  URLs are replaced with stable placeholders, restored in the response. An evaluation checks that no raw personal
  data appears in the requests sent.
- **A badge on screen** on the flagged feedback item.
- **Honest uncertainty**: below an evidence threshold, the agent speaks of a "weak signal" and suggests customers to
  interview rather than a score.
