/**
 * The PO's grade of one answer and its comment, as one value (pure, `grading.test.ts`): what the row shows and edits,
 * what one save sends (both fields, every time: `PUT …/answers/{id} {grade, comment}`, null clears), and the rules of
 * the picker: the current grade clicked again clears it; keys 1 to 5 grade the focused row. The scale itself (each
 * grade's word) is the API's (`GET /console/bench/grades`), never declared here; its face is the web's (grade-icon.tsx).
 */
import type { Grading } from "../api";

export type GradeValue = { grade: number | null; comment: string };

export const GRADE_MIN = 1;
export const GRADE_MAX = 5;

/** The answer's grade and comment as the server holds them (a missing comment reads as empty). */
export function gradingOf(answer: { grade?: number | null; comment?: string | null }): GradeValue {
  return { grade: answer.grade ?? null, comment: answer.comment ?? "" };
}

/** What one save sends: both fields; a blank comment clears it (the API trims it too). */
export function gradingBody(value: GradeValue): Required<Grading> {
  return { grade: value.grade, comment: value.comment.trim() || null };
}

/** Two values the server would hold alike (the comment trimmed). */
export function sameGrading(a: GradeValue, b: GradeValue): boolean {
  return a.grade === b.grade && a.comment.trim() === b.comment.trim();
}

/** A grade clicked: the current one again clears it, another replaces it; the comment kept. */
export function withGrade(value: GradeValue, grade: number): GradeValue {
  return { ...value, grade: value.grade === grade ? null : grade };
}

/** A key pressed on a focused row: its grade (« 1 » to « 5 »), else null. */
export function gradeOfKey(key: string): number | null {
  const n = Number(key);
  return /^\d$/.test(key) && n >= GRADE_MIN && n <= GRADE_MAX ? n : null;
}
