# Recorded fixtures

Real responses of the running services, recorded on 2026-12-03 for T3.1 (rule 8), trimmed to a few items.
Content is fictional (the spike project `SPIKE`, a test mail from a `.test` address); no API key or real address.

| Folder | Service | Recorded from |
|---|---|---|
| `plane/` | Plane v1.5.1 | `/api/v1/workspaces/cadenza/…` with the workspace API key: projects, a work-item page (`per_page=2`), a lookup by `external_id` (one item), a missing lookup (404), a duplicate create (409), a comment page, an intake page, states, labels |
| `mailpit/` | Mailpit v1.34.1 | `/api/v1/search?query=to:support@cadenza.test -tag:plane`, `/api/v1/message/{ID}` (a mail sent over SMTP with a past `Date` header) |
| `gemma_leaked_tool_calls.json` | LM Studio, `google/gemma-4-26b-a4b-qat` | 31 tool turns of the assistant bench (2026-12-08 to 12-11, the lead's runs) whose answer held the call as text, no `tool_calls`: the run, the PO's question, the raw text; `expected` (the call it means), written from the parser's first reading and checked by eye against each text; `recover_tool_calls` must keep giving it (ADR-121, amended). Invented demo data only |
| `model_servers/` | LM Studio, Mistral API | Not recorded live (2026-12-11, « L3 window from provider »: builders never call a model server): LM Studio's `/v1/models` and native `/api/v0/models` (a loaded model with `loaded_context_length`, one not loaded, an embedding model) and Mistral's `/v1/models` (`max_context_length`, an alias), in their documented shape with invented ids. Re-record from the Mac mini's LM Studio and the Mistral API, keeping the fields `discovery.py` reads |

Re-record after a Plane or Mailpit upgrade, and keep the tests green: they pin the fields the clients rely on.
