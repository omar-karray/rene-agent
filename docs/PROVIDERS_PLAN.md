# Providers and models in the console (internal plan)

Owner, 2026-12-10:
- The console becomes the **template** for the owner's future agentic projects. What moves to the template is
  the console's core: multi-provider, the bench, the assistant inspector and the architecture view. On the web
  app side, only René's chat moves. René's graphs, prompts and screens stay René's; each app builds its own.
- The console must let the admin **add providers and their API keys, pick models, and keep a model file** the
  way professional platforms do.

This plan covers the providers and models part. It replaces « lane H, after rev 2 » in
`docs/BETA_REV2_PLAN.md` §9, which had the same idea in a smaller shape.

## 1. Where we are

- Two providers, fixed in code: `ModelProvider = Literal["local", "mistral"]` (`core/llm.py`). The database
  CHECKs the name in `model_assignment`, `eval_run` and the run rows, through `AssignedProvider`.
- Everything comes from `.env`: URLs, keys, default model, allowed models (`MISTRAL_MODELS`), the lab's extra
  models.
- **Settings → Providers** is read-only by decision (ADR-078). It shows which keys are set (never their value)
  and tests a connection.
- **Settings → Models** assigns a provider and model to each graph (ADR-062).
- Masking is tied to the provider's name: `mistral` is cloud, so it is masked (rule 12).
- Already probed: Google AI Studio's `gemma-4-26b-a4b-it` passes tools, the two-round loop and JSON through the
  OpenAI-compatible client, but writes its `<thought>` as plain text. The parked `llm.py` edit is on
  `feat/google-ai-studio`.

## 2. What pros do, and what we take

LiteLLM's proxy, OpenRouter, Open WebUI and Langfuse all converge on the same few pieces:

| Piece | What we build |
|---|---|
| **Providers as data**, one adapter per protocol | A `provider` table. The adapters are `openai_compatible` (LM Studio, llama-swap later, vLLM, OpenRouter, Google AI Studio's OpenAI endpoint) and `mistral` (native). A new provider of a known protocol is a form, not code. |
| **Keys stored encrypted, write-only** | Keys are encrypted at rest (AES-GCM, `cryptography`) with a master key from `.env` (`SECRETS_KEY`, made by `make env`). The console can set or replace a key, never read it back: it shows « set, by whom, when ». |
| **A model catalog** (the « model file ») | One entry per model, `provider/model` id: label, context window, max output, capabilities (tools, JSON schema, vision, reasoning), default parameters, quirks (`<thought>` stripped), price per million tokens in and out, and scope (product or lab). |
| **Discovery** | « Add from provider » reads the provider's `/models` and offers the ids it serves. Nothing is typed by hand unless the provider cannot list. |
| **Verification** | « Vérifier ce modèle » runs the probe on a fixed, invented prompt with no customer text: a tool call, a two-round tool loop, a JSON schema. The results are stored on the model with the date. |
| **Guarded assignment** | Each graph declares what it needs (tools, JSON). The console refuses to assign it a model whose verification did not pass those needs, and says why. |
| **Costs by code** | Price × tokens, computed by code (rule 1) for runs, bench sessions and evals. |

**The model file.** `config/models.yaml` is the portable, versioned form of the catalog: providers (with no
secret, only the key's name) and models. The console imports and exports it, so a new project starts from a
file and a team reviews model changes in a PR.
- **Recommendation: the database is the truth at runtime, and the file is import/export.** Two live sources
  drift.

**Environment providers stay.** A provider defined in `.env` (prod, CI, today's `local` and `mistral`) shows in
the console as « from the environment », editable in `.env` only. Console-added providers live in the
database. On first start with no providers in the database, the environment's providers are imported, so
nothing changes for the beta.

## 3. Rules kept, and one amended

- **Rule 3, provider-agnostic.** Only the adapters' module imports `ChatOpenAI` / `ChatMistralAI`. `core/llm.py`
  becomes a package, `core/llm/`: `adapters/`, `catalog.py`, `router.py`, `probe.py`.
- **Rule 12, masking: decided by the provider's privacy class, never by its name.** A provider is
  `self_hosted` (we run it: the Mac mini, a rented GPU server) or `third_party` (someone else receives the
  text: Mistral, Google, OpenRouter).
  - Every `third_party` call goes through `core/redaction.py`.
  - A provider added in the console is `third_party` by default. Only an admin can mark it self-hosted, with a
    confirmation line saying what it means.
- **ADR-107, the read-only console.** Reviewers see providers and models, never a key's state beyond « set »,
  and change nothing. Every write route keeps the write guard.
- **The activity feed (ADR-064)** records `provider.added`, `provider.key_set`, `model.verified` and
  `model.assigned`, with who and when. A key's value never reaches it, nor the logs, nor an error message (a
  test checks all three).
- **ADR-078 is amended (ADR-121): a key may be set from the console**, encrypted, write-only, admin-only. Its
  reason was « a secret in a form sits in the browser, the gate's logs and the activity feed ». The answer to
  each: the form posts once over the gate's TLS, the field is cleared and never prefilled, the gate does not
  log bodies (checked), and the activity line holds no value.
- **Rotation:** `make secrets-rotate` re-encrypts every key with a new master key; it is documented in DEPLOY.

## 4. The template boundary (same pattern as the bench)

The parts that go to the template live in one place on each side, and never import René:

| Side | Template (the « kit ») | René's |
|---|---|---|
| API | `app/kit/llm/` (providers, catalog, adapters, router, probe, secrets), `app/kit/console/` (the provider, model and assignment routes) | the graphs, which declare their needs (`GraphNeeds`: tools, JSON) through one registration call |
| Web | `web/components/kit/console/` (providers, models, model detail, assignment table) | the list of René's graphs, read from the API |

- An import test fails when `app/kit/` imports a René package, the same test the bench uses.
- The bench core and the assistant inspector move under `kit/` in their own lanes; this plan does not move
  them. The bench reads its model list from the catalog once this lane lands: a session's model is a
  catalog id.

## 5. Data (one migration)

| Table | Columns |
|---|---|
| `provider` | id (slug, `google-ai-studio`), label, protocol, base_url, privacy (`self_hosted` / `third_party`), concurrency, source (`env` / `console`), enabled, created_by, timestamps |
| `provider_secret` | provider_id, ciphertext, nonce, key_version, set_by, set_at (one row per provider; the master key's version allows rotation) |
| `model` | id (`provider/model`), provider_id, served_id, label, context, max_output, capabilities (JSONB), params (JSONB), quirks (JSONB), price_in, price_out, currency, scope (`product` / `lab`), enabled, verified_at, verification (JSONB) |

- `AssignedProvider`'s CHECKs are dropped. `model_assignment`, `eval_run`, `bench_session` and the run rows
  hold the provider id as a string and the model as a catalog id. Old values `local` and `mistral` stay valid
  ids, because the environment import creates them.
- **Order on main:** the bench migration first, then this one, then rev 2's layer-1 chain, each rebased on the
  one before. If rev 2 layer 1 is ready first, it goes first and this lane rebases on it.

## 6. Console pages (English, ADR-025)

1. **Providers:** the list with label, protocol, privacy (a padlock on `third_party`: « masked »), key state,
   source, health. « Add a provider » is a form: protocol, base URL, label, privacy, key. Per provider: test
   the connection, replace the key, disable.
2. **Models:** the catalog table with id, provider, capabilities, price, scope, verification (passed / failed /
   never, with the date). « Add from provider » shows the served ids, checkable. Per model: verify, edit
   parameters and price, enable or disable. « Import / export model file ».
3. **Model detail:** the verification's steps and replies (the invented probe prompt only), and the graphs that
   use the model.
4. **Assignments** (today's Models page, rewritten): one row per graph, with its needs. The model picker only
   lists models whose verification passed those needs; the others are greyed with the reason.

## 7. Order of work (one builder, `feat/providers`, a journal row per step)

1. **Core:** `core/llm/` as a package with the adapters split out (no behaviour change: every existing test
   passes untouched), and the `kit/` boundary test.
2. **Data:**
   - the migration and the environment import;
   - secrets (encrypt, decrypt, rotate) with their tests;
   - the router reading providers and models from the catalog;
   - masking decided by the privacy class.
3. **Verify:** the probe, graph needs, and the guarded assignment.
4. **API and pages:** routes in `app/kit/console/`, the four pages, the model file import and export, and the
   activity kinds.
5. **First new provider:** Google AI Studio through the console (`openai_compatible`, `third_party`), with
   Gemma's `<thought>` quirk. A recorded fixture replays the probe in tests. **Live calls only on the owner's
   word**, with the key set by the owner in the console.
6. **Docs:** the site's provider page, EN then FR, by a docs agent after the code.

**Tests first:**
- a key never appears in a response, a log line, an activity line or an exception text;
- a `third_party` model is masked whatever its name;
- a console-added provider defaults to `third_party`;
- a model that failed tools cannot be assigned to a graph that needs tools;
- environment providers are imported once and stay read-only;
- the model file round-trips (export, import, the same catalog);
- rotation re-encrypts every key and the old master key no longer decrypts;
- the `kit/` boundary.

## 8. Decisions (owner, 2026-12-10: « yes exactly »)

1. **Keys set from the console**, encrypted and write-only: yes, with ADR-121 amending ADR-078.
2. **The database is the truth and the model file is import/export:** yes.
3. **Timing:** this lane is part of **rev 2**, built in parallel with René's core (layers 1 to 6). It starts
   **after the bench builder finishes, on the owner's go**: not launched before. Rev 2's evals stay on `local`
   and `mistral` until the owner says otherwise.
4. **First protocols:** `openai_compatible` and `mistral`.
