/**
 * René's renderer's words for a turn's trace and an answer's facts (console English, ADR-025). Kept beside René's
 * renderer, not in the bench's dictionary: the bench core knows nothing of René (ADR-120). Code's refusal reasons
 * and the tools' errors stay in French, as the model read them.
 */
import type { RefusalCheck } from "./trace-model";

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const TRACE = {
  plural,
  head: { calls: "Tool calls", answer: "Answer" },
  rounds: (n: number) => ` · ${plural(n, "round")}`,
  intent: "Intent read first:",
  seconds: (s: number) => ` · ${s.toFixed(1)} s`,
  steered: (tool: string) => ({ before: "Round 1 offered ", tool, after: " alone: code read the message as a what-if." }),
  noCall: "No tool call: answered from what the turn already held.",
  unlisted: (n: number) => `${n} more refused by code, not named: a run before refused calls were kept (ADR-100).`,
  refusedAfter: "Calls refused by code come after those that ran: the run does not record where they fell.",
  prefetch: "prefetch · by code",
  ms: (ms: number) => `${ms} ms`,
  toldModel: "the model was told",
  toolSaid: "the tool said",
  reasons: "the reasons",
  attemptRefused: (n: number) => `Attempt ${n} refused`,
  byCheck: " by code's check: ",
  clarified: "Code asked the PO back.",
  dropped: "Links dropped by code (objects the turn never read): ",
  reworded: "Section links reworded by code: ",
  outcome: {
    ran: (rows: number | null) => (rows === null ? "ran" : `ran · ${plural(rows, "row")}`),
    empty: "empty",
    failed: "failed",
    refused: "refused by code",
  },
  check: {
    invented_figure: "invented figure",
    computing: "computing",
    link: "link",
    story_form: "story form",
    other: "other",
  } satisfies Record<RefusalCheck, string>,
  checkHint: {
    invented_figure: "a figure no tool returned",
    computing: "a figure the model computed where the PO asked for a computation (code owns arithmetic)",
    link: "a ref no tool showed, outside the grammar, a link naming another key, or a section worded unlike its heading",
    story_form: "a drafted story written out again in the answer",
    other: "the answer's schema, or a reason code does not name",
  } satisfies Record<RefusalCheck, string>,
  attempts: {
    unrecorded: "answer attempts not recorded (a run before 2026-12-08)",
    noAnswer: "no answer yet",
    firstTry: "passed code's check on the first attempt",
    retried: (checks: string) => `attempt 1 refused (${checks}), the retry passed`,
    fellBack: (checks: string) => `both attempts refused (${checks}): code's answer replaced the model's`,
    refused: (n: number, checks: string) => `${plural(n, "attempt")} refused (${checks})`,
  },
  summary: {
    readAs: (kind: string) => `read as ${kind}`,
    calls: (n: number) => (n ? plural(n, "call") : "no tool"),
    failed: (n: number) => `${n} failed`,
    refused: (n: number) => `${n} refused by code`,
    steered: "steered",
    dropped: (n: number) => `${plural(n, "link")} dropped`,
    reworded: (n: number) => `${plural(n, "link")} reworded`,
  },
  intentBy: (kind: string, by: string, route: string) => `${kind} by ${by} → ${route}`,
  facts: {
    figures: (found: number, of: number) => `figures ${found}/${of}`,
    cites: (found: number, of: number) => `cites ${found}/${of}`,
    refusedBy: (checks: string) => `refused by code's check: ${checks}`,
  },
  noTrace: "No trace: the turn never reached René.",
} as const;
