"use client";

/**
 * The web side of the bench's port (ADR-120): what the system under test draws itself. The bench's pages know only
 * the core's shapes; a turn's trace, the facts code read in an answer and the target's own figures over a group of
 * answers are the target's, typed `Record<string, unknown>` by the API, and drawn by its renderer. The console's
 * bench layout provides René's (`app/console/bench/rene/`); a page rendered without one (a test) falls back to the
 * plain renderer below, which shows the raw JSON.
 */
import { createContext, useContext, type ComponentType, type ReactNode } from "react";
import type { Answer, AnswerScore, Followed } from "./api";

export type TargetRenderer = {
  /** The system under test's name, as the pages say it (« René »). */
  name: string;
  /** A turn's trace, beside the chat: its tool calls, its model calls, code's checks, why it ended. */
  Trace: ComponentType<{ followed: Followed }>;
  /** What code read in one answer (its figures, cites, refused calls), in a line: a turn's row, Results' panel. */
  AnswerFacts: ComponentType<{ answer: Answer; score: AnswerScore | null }>;
  /** The target's own figures over a group of scored answers (a session's score, a model's column in Results). */
  Summary: ComponentType<{ figures: Record<string, unknown> | null }>;
  /** Its answer checks' names in words (« Why it missed »); a check left out reads by its name. */
  checkLabels?: Readonly<Record<string, string>>;
};

function Json({ value }: { value: unknown }) {
  if (value === null || value === undefined) return null;
  return <pre className="overflow-x-auto rounded-md bg-muted p-2 text-xs">{JSON.stringify(value, null, 2)}</pre>;
}

/** The renderer of a target the bench knows nothing about: its JSON as is. */
export const PLAIN: TargetRenderer = {
  name: "the system under test",
  Trace: ({ followed }) => <Json value={followed.trace} />,
  AnswerFacts: ({ score }) => <Json value={score?.facts && Object.keys(score.facts).length ? score.facts : null} />,
  Summary: ({ figures }) => <Json value={figures} />,
};

const TargetContext = createContext<TargetRenderer>(PLAIN);

export function TargetProvider({ renderer, children }: { renderer: TargetRenderer; children: ReactNode }) {
  return <TargetContext.Provider value={renderer}>{children}</TargetContext.Provider>;
}

export function useTarget(): TargetRenderer {
  return useContext(TargetContext);
}
