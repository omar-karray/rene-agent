/**
 * The subject chip's two rules (owner, 2026-12-12). Pure, so `subject-edit.test.ts` runs it under Node.
 *
 * - **Held:** in a skill that holds its subject (« Analyser les retours », « Rédiger les stories »: `holds_subject`
 *   in its SKILL.md), the subject is the skill's work: the chips cannot clear or replace it (the API refuses too, 409);
 *   leaving the skill frees it.
 * - **Removed during a turn:** the API writes no focus while a turn runs, yet the PO may take the subject off then. The
 *   chip hides at once and the removal waits (`pending`); when the turn ends and the focus is read again, it is written
 *   if the subject is still the one they removed. A subject the PO's own message named in that turn stays: they
 *   removed the one they saw, not the next.
 */

import type { FocusRef, SkillView, ThreadFocus } from "./assistant";

export function sameRef(a: FocusRef | null | undefined, b: FocusRef | null | undefined): boolean {
  return a != null && b != null && a.type === b.type && String(a.id) === String(b.id);
}

/** The skill holding the subject now, or null (no skill, or one that leaves it to the PO). */
export function holder(focus: ThreadFocus | null | undefined): SkillView | null {
  const skill = focus?.skill ?? null;
  return skill?.holds_subject ? skill : null;
}

/**
 * Whether a removal asked during a turn is written once the focus is read after it: only if the subject is still the
 * one the PO removed. A subject their message named in that turn stays.
 */
export function removalStands(removed: FocusRef, now: FocusRef | null): boolean {
  return sameRef(removed, now);
}
