/**
 * The marked field's edits as text operations (marked-edit.tsx applies them, the browser never edits the runs
 * itself): what a key deletes from the caret, and a span replaced by new text. Pure.
 */

export type Span = { start: number; end: number };

/** A span of the text replaced by `insert`: the new text and where the caret lands. */
export function splice(text: string, span: Span, insert: string): { value: string; caret: number } {
  return { value: text.slice(0, span.start) + insert + text.slice(span.end), caret: span.start + insert.length };
}

/** Where a deletion by keyboard ends, from the caret (the browser's own rule, kept simple: code points, words, lines). */
export function deletionSpan(text: string, caret: number, kind: string): Span | null {
  const before = text.slice(0, caret);
  const after = text.slice(caret);
  switch (kind) {
    case "deleteContentBackward": {
      const last = Array.from(before).at(-1);
      return last ? { start: caret - last.length, end: caret } : null;
    }
    case "deleteContentForward": {
      const first = Array.from(after)[0];
      return first ? { start: caret, end: caret + first.length } : null;
    }
    case "deleteWordBackward":
      return { start: caret - (/\S*\s*$/.exec(before)?.[0].length ?? 0), end: caret };
    case "deleteWordForward":
      return { start: caret, end: caret + (/^\s*\S*/.exec(after)?.[0].length ?? 0) };
    case "deleteSoftLineBackward":
    case "deleteHardLineBackward":
      return { start: before.lastIndexOf("\n") + 1, end: caret };
    case "deleteSoftLineForward":
    case "deleteHardLineForward": {
      const newline = after.indexOf("\n");
      return { start: caret, end: newline < 0 ? text.length : caret + newline };
    }
    default:
      return null;
  }
}
