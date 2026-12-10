"use client";

/**
 * René's renderer (ADR-120): how the bench draws what is René's own. The trace and the facts of one answer are in
 * `trace.tsx`; the figures over a group of answers (chat metrics, gates, code gates, tools) in `summary.tsx`. The
 * shapes they read are René's adapter's (api/app/bench/targets/rene/{trace,summary,checks}.py).
 */
import type { TargetRenderer } from "@/components/bench/target";
import { ReneSummary } from "./summary";
import { RENE_CHECK_LABELS } from "./summary-words";
import { ReneAnswerFacts, ReneTrace } from "./trace";

export const RENE: TargetRenderer = {
  name: "René",
  Trace: ReneTrace,
  AnswerFacts: ReneAnswerFacts,
  Summary: ReneSummary,
  checkLabels: RENE_CHECK_LABELS,
};
