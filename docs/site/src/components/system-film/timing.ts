// Pacing of the system film, in one place (README.md, "Animation"). Derived from the step texts, never hand-tuned.
//
// Each chapter is a sequence of steps (a node fires, a brick rises, a call goes to the model…), each with a short
// subtitle. The scenes are authored on a quick clock (./scenes.ts) where each step has an ANCHOR: the moment its
// node is reached. The real clock is built from the texts, strictly in sequence:
//   step k starts at R(k); its node lights and its subtitle shows for read(k) = max(MIN_STEP, words ÷ READING_RATE)
//   seconds; only then does the motion move on to the next node (MOVE seconds), and step k+1 starts.
// Every authored time is then mapped onto that real clock, piece by piece:
//   [anchor k, anchor k+1 − hop] → [R(k), R(k) + read(k)]      what happens while step k is read
//   [anchor k+1 − hop, anchor k+1] → [R(k) + read(k), R(k+1)]  the move to the next node
// so nothing reaches a node while the previous text is still being read. Before the first step, the build-up is
// stretched by INTRO; after the last, its own reading time, then a short HOLD, and the chapter ends (the progress
// bar reaches its end exactly then).

export const READING_RATE = 3; // words per second
export const MIN_STEP = 2; // seconds a step stays on screen, at least
export const MOVE = 0.6; // seconds to move from one node to the next
export const HOP = 0.3; // authored seconds before an anchor that belong to the move (the token's hop)
export const INTRO = 1.4; // stretch of the build-up before the first step
export const HOLD = 1.5; // seconds after the last step's reading time
export const DUR_CAP = 1.8; // an effect never lasts more than 1.8 × its authored length
export const RESTART_FADE = 0.6; // seconds: a single chapter fades out before it plays again

/** Default length of each effect, in authored seconds. */
export const FX_DUR: Record<string, number> = { rise: 0.6, fade: 0.45, pop: 0.4, grow: 0.6, draw: 0.7, pulse: 1 };

/** Words, not punctuation: French puts a space before « : » and « ; », which are not read as words. */
const words = (text: string) => text.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;

/** Seconds a step's subtitle stays on screen. */
export const readTime = (label: string, text: string) => Math.max(MIN_STEP, (words(label) + words(text)) / READING_RATE);

export interface Clock {
	/** Authored seconds → real seconds. */
	map: (t: number) => number;
	/** Real start and reading time of each step. */
	steps: { at: number; read: number }[];
	/** Real length of the chapter. */
	length: number;
}

/**
 * The real clock of a chapter: `anchors` are the authored moments its steps fire (increasing), `reads` their
 * reading times, `end` the authored end of its last cue.
 */
export function clock(anchors: number[], reads: number[], end: number): Clock {
	const points: [number, number][] = [[0, 0]]; // (authored, real) breakpoints, piecewise linear between them
	let real = anchors[0] * INTRO;
	const steps: { at: number; read: number }[] = [];
	anchors.forEach((a, k) => {
		points.push([a, real]);
		steps.push({ at: real, read: reads[k] });
		const next = anchors[k + 1];
		if (next === undefined) {
			points.push([Math.max(end, a + 0.1), real + reads[k]]);
			real += reads[k];
			return;
		}
		const hop = Math.min(HOP, (next - a) / 2);
		points.push([next - hop, real + reads[k]]);
		real += reads[k] + MOVE;
	});
	const map = (t: number) => {
		if (t <= 0) return 0;
		for (let i = 1; i < points.length; i++) {
			const [a0, r0] = points[i - 1];
			const [a1, r1] = points[i];
			if (t <= a1) return a1 === a0 ? r1 : r0 + ((t - a0) / (a1 - a0)) * (r1 - r0);
		}
		return points[points.length - 1][1]; // after the last cue: nothing moves any more
	};
	return { map, steps, length: real + HOLD };
}
