/**
 * The subject chip's rule (owner, 2026-12-12). Pure, so `subject-edit.test.ts` runs it under Node. No skill holds the
 * subject (ADR-127 (2), René logic 2): it is the panel's open object, or the one the PO named, and the ✕ removes it.
 *
 * - **Removed during a turn:** the API writes no focus while a turn runs, yet the PO may take the subject off then. The
 *   chip hides at once and the removal waits (`pending`); when the turn ends and the focus is read again, it is written
 *   if the subject is still the one they removed. A subject the PO's own message named in that turn stays: they
 *   removed the one they saw, not the next.
 */

import type { FocusRef } from "./assistant";

export function sameRef(a: FocusRef | null | undefined, b: FocusRef | null | undefined): boolean {
  return a != null && b != null && a.type === b.type && String(a.id) === String(b.id);
}

/**
 * Whether a removal asked during a turn is written once the focus is read after it: only if the subject is still the
 * one the PO removed. A subject their message named in that turn stays.
 */
export function removalStands(removed: FocusRef, now: FocusRef | null): boolean {
  return sameRef(removed, now);
}
