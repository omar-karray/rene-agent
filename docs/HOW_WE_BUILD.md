# How René is built

René is built with the owner's **`agentic-team`** playbook (the `claude-playbook` repository): the owner decides,
the lead plans, briefs and reviews, agents build in their own worktrees and never commit. Read the playbook for the
roles, the lifecycle, briefs, isolation, review and what needs the owner's word. This page holds only René's own
specifics. It is an internal page: never published on the docs site.

**Profiles used:** `ai-agent-app` · `web-ui` · `docs-site`.

## Philosophy
- **Layers from the foundations up, no quick fixes.** A bug seen in the beta becomes a failing test in the safety
  net, and its fix lands in its layer of the plan (`docs/BETA_REV2_PLAN.md`).
- **The LLM reads and writes; code computes.** Scores, counts, ranks and dates are pure functions; René proposes,
  the PO applies, through one shared set of actions and one change log.
- **Every choice is explainable**: an ADR for each decision, evidence ids on every theme, score and story.
- **The console is the template.** Its core (providers, model catalog, bench, inspector) is generic code under
  `kit/`, joined to René through small adapters, and will seed the owner's other agent projects. It is written at
  the highest bar for that reason.

## Art direction
- Minimal and functional, in the spirit of Apple's restraint: calm surfaces, thin borders, generous but tight
  spacing, nothing decorative. The UI is most of the product's impression.
- IBM Plex Sans for text, IBM Plex Mono for keys, ids and code.
- Neutral by default. **One violet accent for content an AI wrote**, always with its provenance chip (which model,
  which run). Numbers computed by code stay neutral. Status colours are reserved for states, always with a word.
- Light and dark are both first-class.
- Words over icons: no icon-only buttons on panels; short, calibrated verbs on buttons; actions in modals, one
  modal standard.
- Thin, discreet scrollbars; visible but quiet hover and focus.
- Evidence at hand: every id is clickable and opens its source in a side panel.
- Product UI in French (English through the header switch); the developer console in English.
- A validated screen is adapted, not redesigned.

## Design flow
- Design tool: **FigCraft**, driven by its CLI and MCP server; the UI builder agent designs and codes (the
  `web-ui` profile's workflow).
- **Shared library:** `AI Agents — Design System` (project-neutral; other projects link it).
- **René's file:** `René.figcraft` (René's layer and screens), linking the library.
- **Tokens' source:** the DTCG JSON in the repository; CSS generated from it, a test keeps them equal.
- Wording of buttons and decision verbs waits for the owner's UI review pass.

## Gates and commands
| Gate | Command | Who |
|---|---|---|
| Unit and graph tests (offline, fake chat models) | `make test` | builder, then lead |
| Lint (ruff, mypy, eslint, tsc, docs lint) | `make lint` | builder, then lead |
| Web | `cd web && pnpm typecheck && pnpm lint && pnpm test && pnpm build` | builder, then lead |
| Full pipeline on the running stack | `make e2e` | lead |
| Step evals | `make eval PROVIDER=local` and the other `make eval*` targets | lead, on the owner's go |
| Step evals, cloud | `make eval PROVIDER=mistral` | owner |
| The bench (question sets, one model per session) | the console's bench, `make eval-assistant` | lead (local) and owner |
| Demo state | `make demo-bake` / `make demo-reset` | owner's word |

Agents' shared rules: `common.md` and `ui-shots.md` (filled from the playbook's templates).

## Models
- **Self-hosted model server** on a Mac mini (LM Studio today, any OpenAI-compatible server tomorrow): one job at a
  time; ask the owner before any run.
- **Cloud model:** Mistral, behind the redaction path; its evals are run by the owner.
- Embeddings run in process; never through a cloud API.

## The owner's word, added to the playbook's list
Baking or restoring the demo state; publishing the docs site; a release to the beta; a push to the template
repository.

## Cleaning up
The playbook's rule (`core/isolation.md`): a builder's worktree goes at its commit, a lane's worktrees and shots
at its merge. René's places: agent worktrees under `.claude/worktrees/`, the lead's lanes and the screenshots in the
session's scratch folder, the try-it stack's branch `local/<name>-stack`. One René worktree weighs about 450 MB
(web and API dependencies), so check the disk before a wave of agents.

## Records
`docs/JOURNAL.md` (one row per task) · `docs/DECISIONS.md` (ADRs) · `docs/PLAN.md`, `docs/BETA_REV2_PLAN.md` ·
`docs/reviews/`.
