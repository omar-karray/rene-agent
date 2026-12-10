/**
 * How the Sets page lists the sets. Pure: which sets show (a lead source's older versions on demand), the marks a set
 * carries (where it came from), and what may be done to it (the lead's and a conversation's sets are read-only).
 */
import type { SetSummary } from "./api";

/** The sets the list shows: the latest version of each lead source, the older ones only when asked. */
export function listedSets(sets: SetSummary[], older: boolean): SetSummary[] {
  return sets.filter((s) => older || !s.superseded);
}

/** How many older versions the list hides (0: no toggle). */
export const hiddenVersions = (sets: SetSummary[]) => sets.filter((s) => s.superseded).length;

export type SetMark = "golden" | "source" | "imported" | "conversation" | "copy" | "superseded" | "writes";

/** Where a set came from, in the order the row shows it. A lead source resolved names its key and version. */
export function setMarks(s: SetSummary): SetMark[] {
  const marks: SetMark[] = [];
  if (s.source) marks.push("source");
  else if (s.read_only) marks.push("golden");
  if (s.imported) marks.push("imported");
  if (s.thread) marks.push("conversation");
  if (s.copy_of) marks.push("copy");
  if (s.superseded) marks.push("superseded");
  if ((s.writes ?? 0) > 0) marks.push("writes");
  return marks;
}

/** The PO may retitle a set and edit its questions: not the lead's (their sessions stay comparable), not a
 * conversation's (its questions are the thread's own messages). A conversation's set may still be retitled. */
export const titleEditable = (s: SetSummary) => !s.read_only;
export const questionsEditable = (s: SetSummary) => !s.read_only && !s.thread;
