/**
 * The marked field's editable text in the DOM (marked-edit.tsx): drawing the runs, reading what is drawn, and the
 * caret as an offset in the text. The field's text nodes hold exactly the edited text: a removed run is an empty,
 * non-editable span whose words CSS draws (`.marked-deleted`, globals.css), so a Range's string is the text before
 * a point, whatever the runs around it.
 */
import { cn } from "@/lib/utils";
import { pieces, RUN_CLASS, type MarkedWords, type Piece } from "./marked-text";
import type { Run } from "./runs";

const SENTINEL = "data-sentinel";

/** One piece as the field draws it: a removed one empty (CSS draws its words), an edge space plain. */
function pieceNode(piece: Piece, words: MarkedWords): HTMLElement {
  const el = document.createElement(piece.by === "person" && !piece.edge ? "mark" : "span");
  el.dataset.by = piece.by;
  if (piece.edge) el.dataset.edge = "";
  if (piece.by === "deleted") {
    el.dataset.text = piece.text;
    el.contentEditable = "false";
    el.className = cn("marked-deleted select-none", !piece.edge && RUN_CLASS.deleted);
    if (!piece.edge) el.dataset.said = words.removed;
    return el;
  }
  if (piece.by === "person" && !piece.edge) {
    el.dataset.said = words.added;
    el.dataset.end = words.end;
    el.className = cn("marked-person", RUN_CLASS.person);
  } else if (piece.by === "agent") el.className = RUN_CLASS.agent;
  el.textContent = piece.text;
  return el;
}

/** Draw the runs (and a last empty line's break, for a text that ends with one). */
export function drawRuns(root: HTMLElement, runs: readonly Run[], words: MarkedWords): void {
  const nodes: Node[] = pieces(runs).map((piece) => pieceNode(piece, words));
  const last = runs.at(-1);
  if (last && last.by !== "deleted" && last.text.endsWith("\n")) {
    const br = document.createElement("br");
    br.setAttribute(SENTINEL, "");
    nodes.push(br);
  }
  root.replaceChildren(...nodes);
}

/** Whether the field already shows these runs with these words (the browser's own typing may have kept them so). */
export function showsRuns(root: HTMLElement, runs: readonly Run[], words: MarkedWords): boolean {
  const children = [...root.childNodes].filter((n) => !(n instanceof HTMLBRElement && n.hasAttribute(SENTINEL)));
  const wanted = pieces(runs);
  if (children.length !== wanted.length) return false;
  return wanted.every((piece, i) => {
    const node = children[i];
    if (!(node instanceof HTMLElement) || node.dataset.by !== piece.by || "edge" in node.dataset !== piece.edge) return false;
    if (piece.by === "deleted") return node.dataset.text === piece.text && (piece.edge || node.dataset.said === words.removed);
    if (piece.by === "person" && !piece.edge && (node.dataset.said !== words.added || node.dataset.end !== words.end)) return false;
    return node.textContent === piece.text;
  });
}

/** The text drawn now: the text nodes' words (a removed run holds none). */
export function drawnText(root: HTMLElement): string {
  return root.textContent ?? "";
}

/** A DOM point as an offset in the text. */
function offsetOf(root: HTMLElement, node: Node, offset: number): number {
  if (!root.contains(node)) return drawnText(root).length;
  const range = document.createRange();
  range.setStart(root, 0);
  range.setEnd(node, offset);
  return range.toString().length;
}

/** The selection as offsets in the text (start ≤ end); at the end when the selection is elsewhere. */
export function selectionOffsets(root: HTMLElement): { start: number; end: number } {
  const selection = root.ownerDocument.getSelection();
  if (!selection || selection.rangeCount === 0) {
    const end = drawnText(root).length;
    return { start: end, end };
  }
  const range = selection.getRangeAt(0);
  const a = offsetOf(root, range.startContainer, range.startOffset);
  const b = offsetOf(root, range.endContainer, range.endOffset);
  return { start: Math.min(a, b), end: Math.max(a, b) };
}

/** A browser's target range (a word deleted, a spelling replaced) as offsets in the text. */
export function rangeOffsets(root: HTMLElement, range: StaticRange): { start: number; end: number } {
  return { start: offsetOf(root, range.startContainer, range.startOffset), end: offsetOf(root, range.endContainer, range.endOffset) };
}

/**
 * The caret at an offset of the text. Where two runs meet, the later one takes it: after a struck run rather than
 * before it, at the start of the person's words rather than the end of the agent's.
 */
export function placeCaret(root: HTMLElement, offset: number): void {
  const walker = root.ownerDocument.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let at = 0;
  let found: { node: Node; offset: number } | null = null;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const length = node.textContent?.length ?? 0;
    if (offset >= at && offset <= at + length) found = { node, offset: offset - at };
    if (at > offset) break;
    at += length;
  }
  const range = root.ownerDocument.createRange();
  if (found) range.setStart(found.node, found.offset);
  else range.setStart(root, offset > 0 ? root.childNodes.length : 0);
  range.collapse(true);
  const selection = root.ownerDocument.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
}
