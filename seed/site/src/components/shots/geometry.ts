// Shared measures of the SVG screenshots (src/components/shots/), so a column can stack the cards Card.astro draws.

/** Height of a Kanban card whose title takes `lines` lines. */
export const cardHeight = (lines: number) => 74 + 18 * lines;

/** Gap between two cards of a column. */
export const CARD_GAP = 10;

/** y of each card of a column starting at `top`, given each card's number of title lines. */
export function stack(top: number, lineCounts: number[]): number[] {
	const ys: number[] = [];
	let y = top;
	for (const n of lineCounts) {
		ys.push(y);
		y += cardHeight(n) + CARD_GAP;
	}
	return ys;
}
