"use client";

/**
 * René's renderer (ADR-120): how the bench draws what is René's own. His thread in the workbench's chat is in
 * `thread.tsx`; an answer's trace and facts in `trace.tsx`; the figures over a group of answers (chat metrics, gates,
 * code gates, tools) in `summary.tsx`. The shapes they read are René's adapter's
 * (api/app/bench/targets/rene/{trace,summary,checks}.py).
 */
import { type TargetRenderer } from "@/components/bench/target";
import { ReneAnswerTrace } from "./answer-trace";
import { ReneSummary } from "./summary";
import { RENE_CHECK_LABELS } from "./summary-words";
import { ReneTestCard } from "./test-card";
import { ReneThread } from "./thread";
import { ReneAnswerFacts, ReneTrace } from "./trace";

export const RENE: TargetRenderer = {
  name: "René",
  Thread: ReneThread,
  AnswerTrace: ReneAnswerTrace,
  Trace: ReneTrace,
  AnswerFacts: ReneAnswerFacts,
  Summary: ReneSummary,
  TestCard: ReneTestCard,
  checkLabels: RENE_CHECK_LABELS,
};
