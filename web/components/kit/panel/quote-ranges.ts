/**
 * Where an agent's cited quotes sit in a source text, for the panel's marks (`QuoteMark`): pure, no DOM. A quote is
 * found by its first exact occurrence (the agent's reading already checks its quotes are verbatim copies); a quote not
 * found is simply not marked. Two quotes that overlap: the longer wins, the other is not marked.
 */

/** A quote an item cites: which item (its number, from 0) and the words. */
export type Cite = { item: number; quote: string };
/** A marked stretch of the text, `[start, end)`, and the item that cites it. */
export type MarkRange = { start: number; end: number; item: number };
/** A piece of a stretch of text: plain, or marked for an item. */
export type Piece = { text: string; item: number | null };

/** The marks of the cited quotes in `text`, in the text's order, never overlapping. */
export function markRanges(text: string, cites: readonly Cite[]): MarkRange[] {
  const found = cites
    .map((c) => {
      const quote = c.quote.trim();
      const start = quote ? text.indexOf(quote) : -1;
      return start < 0 ? null : { start, end: start + quote.length, item: c.item };
    })
    .filter((r): r is MarkRange => r !== null)
    // the longer first, then the earlier item: it keeps its mark where two overlap
    .sort((a, b) => b.end - b.start - (a.end - a.start) || a.item - b.item);
  const kept: MarkRange[] = [];
  for (const r of found) if (!kept.some((k) => r.start < k.end && k.start < r.end)) kept.push(r);
  return kept.sort((a, b) => a.start - b.start);
}

/**
 * The stretch of `text` from `start`, `length` long (a paragraph), cut into plain and marked pieces; a mark that runs
 * over the stretch's edge is cut there (each paragraph shows its part of it).
 */
export function piecesOf(text: string, start: number, length: number, ranges: readonly MarkRange[]): Piece[] {
  const end = start + length;
  const pieces: Piece[] = [];
  let at = start;
  for (const r of ranges) {
    if (r.end <= start || r.start >= end) continue;
    const from = Math.max(r.start, start);
    const to = Math.min(r.end, end);
    if (from > at) pieces.push({ text: text.slice(at, from), item: null });
    pieces.push({ text: text.slice(from, to), item: r.item });
    at = to;
  }
  if (at < end) pieces.push({ text: text.slice(at, end), item: null });
  return pieces;
}
