/**
 * Where a chat's scroll container goes so a turn's top sits just below whatever covers the container's top (the
 * pane's sticky header on a phone; nothing on a wide screen, where the header sits above the container). Pure (no
 * DOM, no runtime import) so `node --test` runs it as it is (turn-scroll.test.ts); the bench's
 * `components/bench/turn-in-view.ts` measures the elements and scrolls.
 */

export type TurnGeometry = {
  /** The container's scroll position, its full and visible heights. */
  scrollTop: number;
  scrollHeight: number;
  clientHeight: number;
  /** The container's and the turn's tops on screen (getBoundingClientRect().top). */
  containerTop: number;
  turnTop: number;
  /** The bottom, on screen, of the header that may cover the container's top; null: none. */
  headerBottom: number | null;
  /** The air left above the turn (the container's own top padding, measured). */
  gap: number;
};

/** How much of the container's top the header covers, in px (never negative). */
export const coveredTop = (containerTop: number, headerBottom: number | null) =>
  headerBottom === null ? 0 : Math.max(0, headerBottom - containerTop);

/** The scroll position that brings the turn's top just under the covered part, within what the container can scroll. */
export function turnScrollTop(g: TurnGeometry): number {
  const wanted = g.scrollTop + (g.turnTop - g.containerTop) - coveredTop(g.containerTop, g.headerBottom) - g.gap;
  const most = Math.max(0, g.scrollHeight - g.clientHeight);
  return Math.round(Math.min(most, Math.max(0, wanted)));
}

/** A scroll already within a pixel of its target needs no move (a re-check after a resize, say). */
export const settled = (scrollTop: number, target: number) => Math.abs(scrollTop - target) < 1;
