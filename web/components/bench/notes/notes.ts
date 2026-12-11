/**
 * A question's notes in a session, as one value (pure, `notes.test.ts`): its text as the PO edited it, the answer they
 * expect, an observation. One save sends all three (`PUT …/questions/{id}`), so a field never overwrites another; a
 * text back to the set's own is sent as none (the question reads unedited again).
 */
import type { Notes } from "../api";

export type NotesValue = { text: string; expected: string; observation: string };

/** The notes as the session holds them; the text the one a launch sends (the PO's edit, else the set's). */
export function notesOf(question: { text: string; po_expected: string | null; observation: string | null }): NotesValue {
  return { text: question.text, expected: question.po_expected ?? "", observation: question.observation ?? "" };
}

/** The value the API returned, read back: a text it holds none of is the set's. */
export function notesFromServer(saved: Notes, setText: string): NotesValue {
  return { text: saved.text ?? setText, expected: saved.expected ?? "", observation: saved.observation ?? "" };
}

const trim = (s: string) => s.trim().replace(/\s+/g, " ");

/** What one save sends: blank fields none, and a text equal to the set's none (unedited). */
export function notesBody(value: NotesValue, setText: string): Required<Notes> {
  const text = trim(value.text);
  return {
    text: text === "" || text === trim(setText) ? null : value.text.trim(),
    expected: value.expected.trim() || null,
    observation: value.observation.trim() || null,
  };
}

export function sameNotes(a: NotesValue, b: NotesValue): boolean {
  return a.text.trim() === b.text.trim() && a.expected.trim() === b.expected.trim() && a.observation.trim() === b.observation.trim();
}

/** The text reads as edited: it differs from the set's. */
export function edited(value: NotesValue, setText: string): boolean {
  return trim(value.text) !== trim(setText);
}
