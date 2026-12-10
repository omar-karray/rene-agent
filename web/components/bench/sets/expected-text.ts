/**
 * A question's expected facts as two text fields the PO edits, one fact per line: « label = value » for a figure,
 * « type ids | label » for a cite. Read back here and checked as far as text goes (a line with no `=`, ids that are not
 * numbers); the API checks the rest (a number, a citable type) and says plainly what it refuses. Pure.
 */
import type { Expected } from "../api";

export function figuresText(expected: Expected): string {
  return (expected.figures ?? []).map((f) => `${f.label} = ${f.value}`).join("\n");
}

export function citesText(expected: Expected): string {
  return (expected.cites ?? []).map((c) => `${c.type} ${c.ids.join(", ")} | ${c.label}`).join("\n");
}

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);

/** Thrown for a line the fields cannot read, with the line and how to write it. */
export class ExpectedError extends Error {}

/** The two fields read back into expected facts; the decoys (code's, an identity question's) are kept as they were. */
export function parseExpected(figures: string, cites: string, decoys: string[] = []): Expected {
  return {
    figures: lines(figures).map((line) => {
      const at = line.lastIndexOf("=");
      if (at < 1) throw new ExpectedError(`figure « ${line} »: write label = value`);
      return { label: line.slice(0, at).trim(), value: line.slice(at + 1).trim() };
    }),
    cites: lines(cites).map((line) => {
      const [head, ...rest] = line.split("|");
      const [type, ...ids] = head.trim().split(/[\s,]+/).filter(Boolean);
      if (!type || rest.length === 0) throw new ExpectedError(`cite « ${line} »: write type ids | label`);
      const numbers = ids.map(Number);
      if (numbers.some((n) => !Number.isInteger(n))) throw new ExpectedError(`cite « ${line} »: ids are numbers`);
      return { type, ids: numbers, label: rest.join("|").trim() };
    }),
    decoys,
  };
}
