// Pacing of the system film, in one place (README.md, "Animation"). Computed, never hand-tuned per chapter.
//
// A chapter is a sequence of steps (a node is reached, a brick rises, a call goes to the model…), each with a
// short subtitle. Its rhythm: the run travels to the next node (MOVE, eased, easing out into the node); then the
// step DWELLS while its subtitle is read, the same time for every step. The motion never freezes: during a dwell
// the step's own effects unfold gently (a beam to the model, a chip, a label, at most DUR_CAP × their authored
// length) and the lit node breathes; only then does the run move on. Nothing reaches the next node while a
// subtitle is still being read.
// The scenes are drawn on a quick authored clock (./scenes.ts) where each step has an ANCHOR, the moment its node
// is reached. Every authored time is mapped onto the real clock, piece by piece:
//   [anchor k − hop, anchor k] → the move into step k                (MOVE seconds)
//   [anchor k, anchor k+1 − hop] → the dwell of step k               (DWELL seconds)
// and something that leaves (`out`) during step k leaves when the run moves on, so a beam or a highlight stays
// for the whole dwell. After the last dwell, END, and the chapter ends: its progress bar is full exactly then.
//
// Three paces share these rules. READ, on the docs pages: every subtitle is held long enough to be read, the six
// chapters in about 3 min. OVERVIEW: the whole system at a glance, in about 75 s; same order and same eased travel,
// shorter dwells, the subtitles then act as labels. PRODUCT, the landing's product film (./product-scenes.ts): six
// short chapters, fourteen steps of a few words each, in about 39 s.

export const HOP = 0.3; // authored seconds before an anchor that belong to the move
export const BREATH = 1.75; // seconds: one slow breath of the lit node while it is lit (only when there is time)

export interface Pace {
	MOVE: number; // seconds to travel from one node to the next
	DWELL: number; // seconds every step is held, its subtitle shown
	INTRO: number; // stretch of the build-up before the first step
	END: number; // seconds after the last dwell
	DUR_CAP: number; // an effect never lasts more than DUR_CAP × its authored length
}
export const PACES = {
	read: { MOVE: 0.5, DWELL: 2.8, INTRO: 1.2, END: 1.0, DUR_CAP: 1.8 },
	overview: { MOVE: 0.3, DWELL: 1.0, INTRO: 0.6, END: 0.5, DUR_CAP: 1.2 },
	// The landing's product film (./product-scenes.ts): fourteen steps in about 39 s, each subtitle (8 words at most)
	// short enough to be read in its 2.15 s.
	product: { MOVE: 0.45, DWELL: 1.7, INTRO: 0.8, END: 0.9, DUR_CAP: 1.5 },
} satisfies Record<string, Pace>;
export type PaceName = keyof typeof PACES;

/** At most this many words in a subtitle (its name excluded), so it reads at the reading pace: shown from the
 * node's arrival until the next one's, about 3.3 s, a brisk 3 words a second. */
export const MAX_WORDS = 10;
export const RESTART_FADE = 0.6; // seconds: a single chapter fades out before it plays again

/** Default length of each effect, in authored seconds. */
export const FX_DUR: Record<string, number> = { rise: 0.6, fade: 0.45, pop: 0.4, grow: 0.6, draw: 0.7, fill: 1, drop: 0.4 };

/** Words, not punctuation: French puts a space before « : » and « ; », which are not read as words. */
export const words = (text: string) => text.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;

export interface Clock {
	/** Authored seconds → real seconds (piecewise linear, continuous). */
	map: (t: number) => number;
	/** Real moment something authored to leave at t leaves: when the run moves on from its step. */
	out: (t: number) => number;
	/** Real moments of each step: its node is reached and its dwell starts (`arrive`). */
	steps: { arrive: number }[];
	/** Real length of the chapter. */
	length: number;
}

/**
 * The real clock of a chapter: `anchors` are the authored moments its steps fire (increasing), `end` the authored
 * end of its last cue.
 */
export function clock(anchors: number[], end: number, pace: Pace = PACES.read): Clock {
	const { MOVE, DWELL, INTRO, END } = pace;
	const hop = (k: number) => Math.min(HOP, (anchors[k] - (k ? anchors[k - 1] : 0)) / 2);
	const points: [number, number][] = [[0, 0]]; // (authored, real) breakpoints
	const moves: number[] = []; // real start of each step's move
	const arrive: number[] = [];
	let real = 0;
	anchors.forEach((a, k) => {
		const b = a - hop(k);
		if (k === 0) real = b * INTRO;
		points.push([b, real]);
		moves.push(real);
		real += MOVE;
		points.push([a, real]);
		arrive.push(real);
		real += DWELL;
		const e = k + 1 < anchors.length ? anchors[k + 1] - hop(k + 1) : Math.max(end, a + 0.1);
		points.push([e, real]);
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
	const out = (t: number) => {
		const k = anchors.findIndex((a) => a >= t);
		return k < 0 ? real : moves[k];
	};
	return { map, out, steps: arrive.map((at) => ({ arrive: at })), length: real + END };
}
