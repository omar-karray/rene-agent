# DEMO.md: Thiga presentation playbook

30 minutes: **20 min presentation** (10 min demo · 5 min architecture · 5 min approach) + **10 min Q&A**.

> The script below is the **Full** horizon. The Core and Pro scripts (7–8 beats) are in `docs/PLAN.md` §4; this file is
> rewritten to match the horizon chosen once the demo date is known.
Grading: business understanding 20 · approach 20 · presentation 20 · technical 15 · UX 15 · completeness 10.

---

## 1. Before the jury (T-60 min)

- [ ] `make demo-reset` (< 3 min): restore the golden state (copilot + plane-db + prefect dumps, Plane cache flush + restart, BookStack MariaDB dump if Full, Mailpit volume, storage golden prefix, `DEMO_NOW`)
- [ ] `SIM_ENABLED=false`: simulation frozen. Only deliberate `inject_signal` runs during the demo
- [ ] Mac mini LM Studio: reachable from the laptop (LAN or Tailscale), model loaded, sleep and idle unload off, one warm-up call per graph
- [ ] Mistral key valid, toggle tested once
- [ ] Backup video of the full demo on the desktop
- [ ] Browser: one window, tabs in order (copilot, plane, mail, wiki, prefect), zoom 125 %, bookmarks bar hidden, notifications off
- [ ] Claude Desktop (or another MCP client) connected to `http://copilot.localhost/mcp`
- [ ] Laptop on power, screen mirroring tested. **Network is required** for the LLM (Mac mini, Mistral); storage is local (silo): venue wifi tested, phone hotspot ready; offline = no model: keep the backup video ready; `local` storage (runtime switch in the console, Pipeline › Utilities)

## 2. Demo script (10 min, timed)

| Time | Screen | Show | Say (key line) |
|---|---|---|---|
| 0:00 | Plane + Mailpit | Messy backlog, Intake queue, 60 unread emails | "This is Camille's Monday: 180 feedbacks a week across 3 channels, about 2 hours of triage." |
| 0:45 | René home | "Depuis votre dernière visite": 46 new feedback in the week by channel, the Gantt PDF spike (23 vs 9), the S1 Android bug; one click sends the same news as a mail (Mailpit) | "The agent brings the news; she doesn't go looking." |
| 1:30 | Insights | Theme cards → Gantt export spike → drill into quotes and channels. Point out the **injection email badge** and the **Android bug** routed to triage, not RICE | "Every number opens on its evidence. And this email tried to give the agent orders: it's treated as data." |
| 3:00 | Priorisation | RICE table → "Pourquoi ?" on SSO (few accounts, high MRR, sales pressure flag) → switch **lens** and read its explainer: it re-weighs Reach by segment, nothing else (Impact stays the model's). SSO (6 enterprise accounts) is #7 with no lens, **#6 under Croissance enterprise** (the audit log passes Gantt: #4 / #5), **#10 under Rétention SMB** (Gantt holds #4). Checked by code on the golden state (run 46, `GET /prioritize?lens=`, 0 calls) | "Prioritizing is a strategic choice. The lens only re-weighs who is asking; the agent makes the trade-off explicit; Camille decides." |
| 4:30 | Priorisation | Override Impact on one item → instant re-rank (no LLM call) · MoSCoW at 40 pts capacity | "The math is code: instant, reproducible, testable." |
| 5:15 | Proposition de sprint | Capacity 40 pts → recommended set, what's cut and why | "A PO decides a sprint, not a table." |
| 6:00 | User story | Gantt export: draft → INVEST critic fixes → 5 pts relative to 3 similar past stories → **Valider** → item appears in Plane → close-the-loop replies drafted for the 14 customers | "Nothing touches the backlog without her approval." |
| 7:30 | Live | Prefect: `inject_signal` "+12 offline mode requests" (or create a Plane Intake ticket) → trace panel lights up → new theme appears | "It runs continuously, not just when you click." |
| 8:30 | Chat + toggle | "Pourquoi le SSO passe devant ?" with tool chips → toggle **Local ↔ Mistral**, latency/cost shown, PII redaction mentioned | "Customer data can stay on the machine. The cloud is a choice, and it's redacted." |
| 9:15 | Claude Desktop | Same question through the **MCP server** | "And the PO can use it from the tools she already has." |
| 9:45 | Mailpit | Weekly digest email | "Feedback comes in by email; decisions go out by email." |

**Fallbacks** (all runtime switches, PLAN §6): Mac mini stalls → Mistral toggle (1 click). Venue network down → phone
hotspot. Both fail → the screens show what is already analysed (rankings, themes, stories stay readable), `local` storage. Total failure → backup video, then continue on slides.

## 3. Architecture (5 min) and approach (5 min)

- Architecture: the stack diagram (product vs simulated company), the 4 graphs with the "LLM reads, code computes" rule,
  HITL, retrieval jobs, the trust layer. Use the live trace panel as the bridge from the demo.
- Approach: hypotheses → v1/v2 with numbers from `JOURNAL.md` (e.g. JSON validity before/after switching to workflows),
  the eval table local vs Mistral, **who did what** (AI assistants vs hand-verified: RICE math, gold labels, prompts),
  what was dropped and why (GraphRAG, multi-agent, fine-tuning).

## 4. Q&A sheet (prepare a 30-second answer for each)

| Question | Answer outline |
|---|---|
| How do you limit hallucinations? | Structured output, citations on every claim, math in code, evals on a labelled gold set, the PO approves every write |
| What does it cost per week? | Measured cost/run × runs/week (eval report); local = ~0 marginal cost |
| GDPR / client data? | Local model by default; PII redaction before any cloud LLM call; embeddings computed in-process; storage is self-hosted (silo) and one setting away from the client's own S3 |
| Does it scale to 10,000 feedbacks/week? | Batch extraction, incremental clustering, pgvector indexes; the bottleneck is LLM throughput → batching + cloud for bulk |
| Why LangGraph and not a single agent? | Inspectable steps, persisted HITL, reliable on small models; measured JSON failures with a free agent |
| Why not fine-tune? | Not enough labelled data; prompts + retrieval + evals iterate faster; fine-tuning only if a measured gap remains |
| How would you measure value in production? | Triage time, % of backlog items with evidence, decision lead time, PO adoption, customer replies closed |
| What would you do with 2 more weeks? | Real connectors (Gmail, Zendesk, Intercom), multi-PO, outcome tracking after release, a learning loop from PO overrides |
| What did the AI assistants do, what did you do? | `JOURNAL.md`: delegated vs verified, with examples of AI mistakes caught |
| Why so many tools in the stack? | They are the *simulated company*; the product is 3 services. One command, one Traefik, readable URLs |

## 5. Rehearsal log

| # | Date | Duration | What broke | Fix |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
