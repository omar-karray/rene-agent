"use client";

/**
 * The target's answer checks in words, for « Why it missed ». The checks are the target's own (René:
 * api/app/bench/targets/rene/checks.py), so their words are its renderer's: an optional `checkLabels` beside its
 * Trace, AnswerFacts and Summary. A renderer without one leaves the checks' names as they are.
 */
import { useTarget } from "../target";

const NONE: Readonly<Record<string, string>> = {};

export function useCheckLabels(): Readonly<Record<string, string>> {
  return useTarget().checkLabels ?? NONE;
}
