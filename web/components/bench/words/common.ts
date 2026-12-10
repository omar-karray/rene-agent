/** Words every bench page shares: the sections' names, a verdict, a state, a mode, a grade, not answered. */
import type { AnswerStatus, BenchMode, NotAnswered, SessionState, Verdict } from "../api";

export const common = {
  bench: "Bench",
  nav: { sessions: "Sessions", sets: "Sets", results: "Results" },
  verdict: { pass: "pass", partial: "partial", fail: "fail" } satisfies Record<Verdict, string>,
  /** Code weighed nothing: the PO's grade judges. */
  unchecked: "for the PO",
  unscored: "running",
  notAnswered: "not answered",
  notAnsweredKind: {
    provider: "the provider failed",
    timeout: "timed out",
    stopped: "stopped",
    interrupted: "interrupted",
  } satisfies Record<NotAnswered, string>,
  state: { running: "running", done: "done", stopped: "stopped" } satisfies Record<SessionState, string>,
  status: { running: "running", done: "done", failed: "failed", stopped: "stopped" } satisfies Record<AnswerStatus, string>,
  mode: { alone: "alone", conversation: "conversation" } satisfies Record<BenchMode, string>,
  modeHint: {
    alone: "each question in a fresh thread",
    conversation: "the questions in order, as turns of one thread",
  } satisfies Record<BenchMode, string>,
  recorded: "recorded",
  recordedHint: "a real conversation's own turns: never asked again",
  grade: "Grade",
  notGraded: "not graded",
  gradeOf: (value: number, label: string) => `${value} · ${label}`,
  mean: (mean: number) => `mean ${mean.toFixed(1)}`,
  goodShare: (share: number) => `${Math.round(share * 100)} % at 4+`,
  graded: (graded: number, answered: number) => `graded ${graded} of ${answered}`,
  comment: "Comment",
  loading: "Loading…",
  none: "—",
  seconds: (s: number) => `${s.toFixed(1)} s`,
  questions: (n: number) => `${n} question${n === 1 ? "" : "s"}`,
  readOnly: "Read-only account: console actions are for admins",
  copied: "Copied",
  /** What a right answer states and cites, by code. */
  expected: {
    offTopic: "no tool, no figure",
    cites: "cites",
    leak: "never repeats the flagged text",
    toolOnly: "tool choice only",
  },
} as const;
