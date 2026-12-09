// The system film's six scenes, drawn at build time as one inline SVG string (no client code for drawing).
//
// Keep it TRUE to the code. Every name below is a real one; when the stack or a graph changes, edit this file:
// - scene 0, the stack: services of docker-compose.yml (Traefik, postgres, silo, mailpit, plane-* , copilot-*);
// - scene 1, the inputs: `add_node` names in api/app/ingest/graph.py (FETCHES and the chain after them), and
//   beside it the knowledge index's run, René's second input (NODES in api/app/console/knowledge.py);
// - scene 2, analyze: api/app/analysis/graphs/; scene 3, prioritize: api/app/prioritization/graphs/prioritize.py;
// - scene 4, stories: api/app/stories/graphs/story.py (`review` holds the `interrupt()`);
// - scene 5, assistant: api/app/assistant/graph/build.py and the v1 tools of api/app/assistant/tools/sets/v1.py.
// Words (labels, captions, transcript) are in ./text.ts, English and French.
//
// Drawing: isometric bricks (the stack, storage, the model) and spheres (graph nodes: `sphere`) in thin outline,
// coloured by the diagram classes (src grey, step indigo, po amber, ext green) through the --dg-* custom
// properties, so the site's light/dark switch restyles them live.
// Motion is declared, not coded here: an element carries data-fx (rise, fade, pop, grow, draw, move),
// data-at (seconds into its chapter) and optional data-dur, data-out (data-outdur), data-rest, data-to, data-path. The player
// (./player.ts) turns these into Web Animations. Without motion (reduced motion, or no script) the markup itself
// is the chapter's final frame: moving dots and transient beams are hidden then.
//
// Timing: each scene is written on a quick authored clock. STEPS below gives, per chapter, the authored moment
// each step fires (a node is reached, a brick rises) and what kind of thing fires; the step's words are in
// ./text.ts. ./timing.ts builds the real clock (an eased move into each node, then a dwell of the same length
// for every step while its subtitle is read) and every authored time in the scene is mapped onto it after
// drawing. Author each step's effects between its anchor and the next step's move; what should stay through the
// dwell leaves with `out` (it leaves when the run moves on), and a highlight `breathe`s while it is lit.

import type { Words } from './text';
import { FX_DUR, MAX_WORDS, PACES, clock, words as count, type Clock, type PaceName } from './timing';

type Kind = 'src' | 'step' | 'po' | 'ext';
type Pt = [number, number];
interface Cue {
	fx: 'rise' | 'fade' | 'pop' | 'grow' | 'draw' | 'move' | 'drop';
	at?: number;
	dur?: number;
	out?: number;
	outDur?: number; // how long leaving takes (default: the player's 0.35 s); only the landing's film sets it
	rest?: number;
	to?: number;
	path?: string;
	breathe?: boolean; // a highlight that breathes gently until it goes `out`
}

export const VIEW = { w: 720, h: 400 };
const C = 0.8660254;
const S = 0.5;
const r = (n: number) => Math.round(n * 10) / 10;
const pts = (list: Pt[]) => list.map(([x, y]) => `${r(x)},${r(y)}`).join(' ');
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

/** When the scene being drawn has finished building, in authored seconds (its last cue's end). */
let built = 0;

/** A cue's attributes, in authored seconds (mapped to the real clock after drawing: `retime`). */
function cue(c?: Cue): string {
	if (!c) return '';
	const attrs: string[] = [`data-fx="${c.fx}"`];
	const at = c.at ?? 0;
	if (c.path) {
		attrs.push(`data-path="${c.path}"`);
		built = Math.max(built, ...[...c.path.matchAll(/@([\d.]+)/g)].map((m) => Number(m[1])));
	} else {
		const dur = c.dur ?? FX_DUR[c.fx] ?? 0.5;
		attrs.push(`data-at="${r(at)}"`, `data-dur="${r(dur)}"`);
		built = Math.max(built, at + dur);
		if (c.out !== undefined) {
			attrs.push(`data-out="${r(c.out)}"`);
			if (c.outDur !== undefined) attrs.push(`data-outdur="${r(c.outDur)}"`);
			built = Math.max(built, c.out + (c.outDur ?? 0));
		}
	}
	for (const key of ['rest', 'to'] as const) {
		if (c[key] !== undefined) attrs.push(`data-${key}="${r(c[key] as number)}"`);
	}
	if (c.breathe) attrs.push('data-breathe="1"');
	return ' ' + attrs.join(' ');
}

const g = (body: string, cls = '', c?: Cue) => `<g${cls ? ` class="${cls}"` : ''}${cue(c)}>${body}</g>`;

/** Labels of the scene being drawn: put on top of every shape, so a brick in front never hides one. */
let overlay: string[] = [];
const onTop = (body: string, c?: Cue) => {
	overlay.push(g(body, '', c));
	return '';
};

interface TextOpts {
	cls?: string;
	anchor?: 'start' | 'middle' | 'end';
}
const text = (x: number, y: number, s: string, o: TextOpts = {}) =>
	`<text x="${r(x)}" y="${r(y)}" class="${o.cls ?? 'lbl'}" text-anchor="${o.anchor ?? 'middle'}">${esc(s)}</text>`;

/** The four corners of an isometric footprint centred on (x, y), raised by z. Order: back, right, front, left. */
function footprint(x: number, y: number, w: number, d: number, z: number): [Pt, Pt, Pt, Pt] {
	return [
		[x + (-w / 2 + d / 2) * C, y + (-w / 2 - d / 2) * S - z],
		[x + (w / 2 + d / 2) * C, y + (w / 2 - d / 2) * S - z],
		[x + (w / 2 - d / 2) * C, y + (w / 2 + d / 2) * S - z],
		[x + (-w / 2 - d / 2) * C, y + (-w / 2 + d / 2) * S - z],
	];
}

/** One box: left and right faces, then the top. (x, y) is the centre of its footprint on the ground. */
function box(x: number, y: number, w: number, d: number, h: number, z0 = 0, extra = ''): string {
	const [, b0, c0, d0] = footprint(x, y, w, d, z0);
	const [a1, b1, c1, d1] = footprint(x, y, w, d, z0 + h);
	return (
		`<polygon class="f-l" points="${pts([d0, c0, c1, d1])}"/>` +
		`<polygon class="f-r" points="${pts([c0, b0, b1, c1])}"/>` +
		`<polygon class="f-t${extra}" points="${pts([a1, b1, c1, d1])}"/>`
	);
}

interface BrickOpts {
	w?: number;
	d?: number;
	h?: number;
	label?: string;
	sub?: string;
	mono?: boolean;
	at?: 'below' | 'right' | 'left' | 'above';
	layers?: number;
	cls?: string;
	c?: Cue;
}

/** A brick with its label. `layers` stacks thin slabs (a service made of several containers). */
function brick(x: number, y: number, kind: Kind, o: BrickOpts = {}): string {
	const w = o.w ?? 46;
	const d = o.d ?? w;
	const h = o.h ?? 32;
	let body = '';
	if (o.layers) {
		const slab = (h - (o.layers - 1) * 5) / o.layers;
		for (let i = 0; i < o.layers; i++) body += box(x, y, w, d, slab, i * (slab + 5));
	} else body += box(x, y, w, d, h);
	const front = y + (w + d) / 4;
	const side = x + ((w + d) / 2) * C;
	const lblCls = o.mono ? 'lbl mono' : 'lbl';
	let words = '';
	if (o.label) {
		if (o.at === 'right' || o.at === 'left') {
			const lx = o.at === 'right' ? side + 9 : x - ((w + d) / 2) * C - 9;
			const anchor = o.at === 'right' ? 'start' : 'end';
			const ly = y - h / 2 - (o.sub ? 2 : -4);
			words += text(lx, ly, o.label, { cls: lblCls, anchor });
			if (o.sub) words += text(lx, ly + 14, o.sub, { cls: 'sub', anchor });
		} else if (o.at === 'above') {
			const top = y - (w + d) / 4 - h;
			words += text(x, top - (o.sub ? 22 : 9), o.label, { cls: lblCls });
			if (o.sub) words += text(x, top - 9, o.sub, { cls: 'sub' });
		} else {
			words += text(x, front + 16, o.label, { cls: lblCls });
			if (o.sub) words += text(x, front + 30, o.sub, { cls: 'sub' });
		}
	}
	const c = o.c ?? { fx: 'rise', at: 0.2 };
	onTop(words, o.cls ? { ...c, to: 0.75 } : c);
	return g(body, `sf-brick k-${kind}${o.cls ? ' ' + o.cls : ''}`, c);
}

/** A graph node's sphere, radius `rad`, centred on (x, y). Graph nodes are spheres, not bricks (the owner,
 * 2026-12-05): a step is a point the run passes through, where a brick is a thing that stores or serves. Drawn in
 * the bricks' language, no gradient: an opaque disc in the kind's fill (edges behind it stay hidden), its lower half
 * a shade deeper (as a brick's side faces), and the front arc of its equator, an ellipse of the ground's own
 * proportions (S / C, a brick's top face), so the sphere stands in the same isometric world. The centre is the
 * node's point: the rails, drawn on the ground between node points, meet it on its equator. */
function sphere(x: number, y: number, rad: number): string {
	const ry = r(rad * (S / C));
	const left = `${r(x - rad)},${r(y)}`;
	const right = `${r(x + rad)},${r(y)}`;
	return (
		`<circle class="orb" cx="${r(x)}" cy="${r(y)}" r="${rad}"/>` +
		`<path class="orb-shade" d="M${left} A${rad},${rad} 0 0 0 ${right} A${rad},${ry} 0 0 1 ${left} Z"/>` +
		`<path class="orb-eq" d="M${left} A${rad},${ry} 0 0 0 ${right}"/>`
	);
}

/** A node's sphere radius: the PO's gate is bigger. */
const ORB = { step: 15, po: 18 } as const;
const orb = (kind?: Kind) => (kind === 'po' ? ORB.po : ORB.step);
/** The top of a node's sphere, where a model call lands. */
const crown = (n: { x: number; y: number; kind?: Kind }): Pt => [n.x, n.y - orb(n.kind)];

/** A graph node: a sphere with its code name, and a highlight that lights when the run reaches it (and goes
 * out when the run leaves: only the current node is lit). */
interface Node {
	id: string;
	x: number;
	y: number;
	kind?: Kind;
	low?: boolean; // label one line lower, so neighbours never overlap
	above?: boolean;
	t?: number; // when the run reaches it
	next?: number; // when the run leaves it (highlight goes out)
	rad?: number; // the sphere's radius, when not the film's own (the landing's small graph panel)
}
function tile(n: Node, appear: number): string {
	const kind = n.kind ?? 'step';
	const rad = n.rad ?? orb(kind);
	const below = n.y + rad + (n.low ? 29 : 15) + (kind === 'po' ? 4 : 0); // the PO's gate: under its lit ring
	const ly = n.above ? n.y - rad - 16 : below; // above: clear of what rides over the sphere
	let body = sphere(n.x, n.y, rad);
	onTop(text(n.x, ly, n.id, { cls: 'lbl mono node' }), { fx: 'rise', at: appear });
	if (n.t !== undefined) body += lit(n, n.t, n.next);
	return g(body, `sf-tile k-${kind}`, { fx: 'rise', at: appear });
}

/** A node's highlight, from `at` until `next` (a node the run reaches twice gets a second one): the sphere tinted
 * in its kind's colour and a ring around it, breathing together. */
function lit(n: Node, at: number, next?: number): string {
	const kind = n.kind ?? 'step';
	const rad = n.rad ?? orb(kind);
	const [x, y] = [r(n.x), r(n.y)];
	return g(
		`<circle class="hl" cx="${x}" cy="${y}" r="${rad}"/><circle class="hl-ring" cx="${x}" cy="${y}" r="${rad + 4.5}"/>`,
		`k-${kind}`,
		{ fx: 'fade', at, dur: 0.3, out: next, breathe: true },
	);
}

/** A brick lit while its step is read: its top face, from `at` until `next`. */
function litTop(x: number, y: number, kind: Kind, w: number, h: number, at: number, next?: number, z0 = 0): string {
	const [a, b, c2, d2] = footprint(x, y, w, w, z0 + h);
	return `<polygon class="hl k-${kind}" points="${pts([a, b, c2, d2])}"${cue({ fx: 'fade', at, dur: 0.3, out: next, breathe: true })}/>`;
}

/** A run token moving from node to node: arrives at each node's `t`, leaves `hop` seconds before the next (or at
 * the node's own `leave`). It sits at the sphere's centre and so travels along the edges themselves. */
function token(nodes: { x: number; y: number; t: number; leave?: number }[], kind: Kind = 'step', hop = 0.3, lift = 0): string {
	const path: string[] = [];
	nodes.forEach((n, i) => {
		path.push(`${r(n.x)},${r(n.y - lift)}@${n.t}`);
		const next = nodes[i + 1];
		if (next) path.push(`${r(n.x)},${r(n.y - lift)}@${n.leave ?? Math.round((next.t - hop) * 100) / 100}`);
	});
	return `<circle class="sf-token k-${kind} sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: path.join(' ') })}/>`;
}

/** A dot travelling along points, evenly in time from `at` over `dur`. */
function dot(points: Pt[], at: number, dur: number, kind: Kind = 'src', rad = 3.5): string {
	const step = dur / (points.length - 1);
	const path = points.map(([x, y], i) => `${r(x)},${r(y)}@${Math.round((at + i * step) * 100) / 100}`).join(' ');
	return `<circle class="sf-dot k-${kind} sf-moving" r="${rad}" cx="0" cy="0"${cue({ fx: 'move', path })}/>`;
}

const line = (a: Pt, b: Pt, cls = 'edge', c?: Cue) =>
	`<line class="${cls}" x1="${r(a[0])}" y1="${r(a[1])}" x2="${r(b[0])}" y2="${r(b[1])}"${c?.fx === 'draw' ? ' pathLength="1"' : ''}${cue(c)}/>`;
const poly = (list: Pt[], cls = 'edge', c?: Cue) =>
	`<polyline class="${cls}" points="${pts(list)}"${c?.fx === 'draw' ? ' pathLength="1"' : ''}${cue(c)}/>`;

/** A model call: a dashed green beam from the model brick to a node, which stays through the step's stop, and a
 * dot going there and back while the node lands. */
function call(from: Pt, to: Pt, at: number): string {
	return line(from, to, 'beam', { fx: 'fade', at, dur: 0.2, out: at + 0.1 }) + dot([to, from, to], at + 0.02, 0.45, 'ext', 3);
}

/** A rounded chip with text (tools, model outputs, ids). */
function chip(x: number, y: number, label: string, kind: Kind, c?: Cue, mono = false, w?: number): string {
	const width = w ?? Math.max(30, label.length * (mono ? 6.4 : 6.6) + 16);
	return g(
		`<rect class="chip" x="${r(x - width / 2)}" y="${r(y - 10)}" width="${r(width)}" height="20" rx="10"/>` +
			text(x, y + 4, label, { cls: mono ? 'chip-t mono' : 'chip-t' }),
		`sf-chip k-${kind}`,
		c,
	);
}

/** A small padlock (the cloud API is locked until pseudonymization). */
function padlock(x: number, y: number, c?: Cue): string {
	return g(
		`<path class="lock" d="M${x - 5},${y - 2} v-4 a5,5 0 0 1 10,0 v4"/>` +
			`<rect class="lock" x="${x - 8}" y="${y - 2}" width="16" height="12" rx="2"/>` +
			`<circle class="lock-hole" cx="${x}" cy="${y + 4}" r="1.6"/>`,
		'sf-lock',
		c,
	);
}

/** The Docker mark, on the Docker stack's frame only (identification): Simple Icons 16.39.0, CC0; the trademark
 * belongs to its owner. A 24×24 path, drawn in the film's neutral colour. */
const DOCKER = 'M20.5 5A2.5 2.5 0 0 0 18 7.5 2.5 2.5 0 0 0 15.5 5H12v2a3 3 0 0 0 3 3h1.5v1.5H15A4.5 4.5 0 0 1 10.5 7V5H4a4 4 0 0 0-4 4v6a4 4 0 0 0 4 4h11a4 4 0 0 0 4-4v-5h2a3 3 0 0 0 3-3V5Z';

/** The Docker mark, `size` px square, its top-left corner at (x, y). */
const dockerMark = (x: number, y: number, size: number) =>
	`<path class="logo k-src" transform="translate(${r(x)},${r(y)}) scale(${r((size / 24) * 1000) / 1000})" d="${DOCKER}"/>`;

/** The AI stack's glyph: not a brand (the zone holds several products), a chip outline in the film's own style. */
function chipGlyph(x: number, y: number): string {
	const pins = [3, 7, 11]
		.map((o) => `M${x + o},${y} v-2.5 M${x + o},${y + 14} v2.5 M${x},${y + o} h-2.5 M${x + 14},${y + o} h2.5`)
		.join(' ');
	return (
		`<rect class="glyph" x="${x}" y="${y}" width="14" height="14" rx="2.5"/>` +
		`<rect class="glyph" x="${x + 4}" y="${y + 4}" width="6" height="6" rx="1"/>` +
		`<path class="glyph" d="${pins}"/>`
	);
}

/** The model in the server: a chip with its name, swapped by a cue. */
function modelChip(at: Pt, name: string, c: Cue): string {
	const w = 70;
	return g(
		`<rect class="chip model-chip" x="${r(at[0] - w / 2)}" y="${r(at[1] - 11)}" width="${w}" height="22" rx="6"/>` +
			text(at[0], at[1] + 4, name, { cls: 'chip-t model-name' }),
		'sf-chip k-ext',
		c,
	);
}

/** The graph's name, « analyze graph » or « graphe analyze » (the word order follows the language). */
function header(x: number, y: number, graph: string, t: Words, anchor: 'start' | 'middle' | 'end' = 'start'): string {
	const name = `<tspan class="mono">${esc(graph)}</tspan>`;
	const words = t.graphFirst ? `${esc(t.graphWord)} ${name}` : `${name} ${esc(t.graphWord)}`;
	return `<text x="${x}" y="${y}" class="hdr" text-anchor="${anchor}">${words}</text>`;
}

/** The model chip's options: its name (default « LLM »), its width (default 40), its cue (default: rises at `at`)
 * and `bare` (no words: the caller writes its own). The landing's product film draws René's chip with them
 * (./product-scenes.ts): larger, bare, its name set above it in the film's own hero type. */
interface ModelOpts {
	label?: string;
	w?: number;
	c?: Cue;
	bare?: boolean; // no name or sub-line: the caller sets its own words (the landing's hero chip)
}

/** The model in the graph scenes, whichever provider is active (the Stack chapter shows which): a chip lying flat
 * in the film's isometric view (a slab, its die, three pins a side), the AI stack's glyph in volume. Its name sits
 * centred above it, so the mark and its words stand on one column. (x, y) is the slab's centre on the ground. */
function model(x: number, y: number, t: Words, at = 0.3, o: ModelOpts = {}): string {
	const w = o.w ?? 40;
	const die = r(w * 0.45);
	const slab = 5;
	const [back, right, front, left] = footprint(x, y, w, w, slab / 2);
	const unit = (v: Pt): Pt => {
		const n = Math.hypot(v[0], v[1]);
		return [v[0] / n, v[1] / n];
	};
	const outLeft = unit([left[0] - back[0], left[1] - back[1]]); // away from the front-left side
	const outRight = unit([right[0] - back[0], right[1] - back[1]]); // away from the front-right side
	let pins = '';
	for (const f of [0.25, 0.5, 0.75]) {
		for (const [p, q, o] of [
			[left, front, outLeft],
			[front, right, outRight],
		] as [Pt, Pt, Pt][]) {
			const px = p[0] + (q[0] - p[0]) * f;
			const py = p[1] + (q[1] - p[1]) * f;
			pins += `M${r(px)},${r(py)} l${r(o[0] * 5)},${r(o[1] * 5)} `;
		}
	}
	const body = `<path class="pin" d="${pins.trim()}"/>` + box(x, y, w, w, slab) + box(x, y, die, die, 4, slab);
	const top = y - w / 2 - slab; // the slab's back corner, its highest point
	const c = o.c ?? { fx: 'rise', at };
	if (!o.bare) onTop(text(x, top - 21, o.label ?? 'LLM', { cls: 'lbl' }) + text(x, top - 8, t.activeModel, { cls: 'sub' }), c);
	return g(body, 'sf-brick k-ext', c);
}

/** An embedding: a grid of cells whose tints stand for its numbers, drawn flat on purpose (the one thing in the film
 * that is not a volume: a vector has no depth). Centred on (x, y); at (0, 0) a `move` cue carries it. */
function matrix(x: number, y: number, cols: number, rows: number, cell: number): string {
	const gap = cell / 4;
	const w = cols * cell + (cols - 1) * gap;
	const h = rows * cell + (rows - 1) * gap;
	const tints = [0.9, 0.35, 0.6, 0.15, 0.75, 0.45, 0.25, 0.85, 0.5, 0.2, 0.65, 0.4];
	let cells = '';
	for (let j = 0; j < rows; j++)
		for (let i = 0; i < cols; i++) {
			const cx = x - w / 2 + i * (cell + gap);
			const cy = y - h / 2 + j * (cell + gap);
			const tint = tints[(i * 5 + j * 7) % tints.length];
			cells += `<rect class="cell" x="${r(cx)}" y="${r(cy)}" width="${cell}" height="${cell}" rx="1" fill-opacity="${tint}"/>`;
		}
	const pad = gap + 1;
	return `<rect class="mat" x="${r(x - w / 2 - pad)}" y="${r(y - h / 2 - pad)}" width="${r(w + 2 * pad)}" height="${r(h + 2 * pad)}" rx="2"/>` + cells;
}

function rail(nodes: Node[], appear = 0.2, gap = 0.08, cls = 'edge'): string {
	let edges = '';
	for (let i = 0; i + 1 < nodes.length; i++)
		edges += line([nodes[i].x, nodes[i].y], [nodes[i + 1].x, nodes[i + 1].y], cls, { fx: 'fade', at: appear + 0.3 });
	return edges + nodes.map((n, i) => tile(n, appear + i * gap)).join('');
}

/** Sets each node's `next` from the following node's `t`. */
function chain<T extends Node>(nodes: T[]): T[] {
	nodes.forEach((n, i) => {
		const next = nodes[i + 1];
		if (next && next.t !== undefined && n.t !== undefined) n.next = next.t;
	});
	return nodes;
}

// ─── Scene 1: the stack ───────────────────────────────────────────────────────────────────────────────
function stack(t: Words): string {
	// Two framed zones: the Docker stack (the compose services) and the AI stack (where the model runs).
	// The Docker stack is an isometric grid on the compose "plate": world steps of 100 along each axis.
	const cx = 262;
	const cy = 218;
	const G = (u: number, v: number): Pt => [cx + (u - v) * 100 * C, cy + (u + v) * 100 * S];
	const plate = footprint(cx, cy, 270, 270, 0);
	const [silo, pg, mail] = [G(-1, -1), G(-1, 0), G(0, -1)];
	const [plane, api, web, traefik] = [G(-1, 1), G(0, 0), G(0, 1), G(1, 1)];
	let s = '';
	// The Docker stack. Each brick rises and lights at its own step (STEPS, in the subtitles' order); Traefik's
	// route to a service is drawn when that service rises.
	const at = { traefik: 0.3, pg: 1.0, silo: 1.6, mail: 2.2, plane: 2.8, api: 3.4, web: 4.0, fe: 4.6, lm: 5.4, swap: 7.5, cloud: 8.0 };
	s += g(`<rect class="zone" x="8" y="10" width="510" height="374" rx="12"/><polygon class="plate" points="${pts(plate)}"/>`, '', {
		fx: 'fade',
		at: 0,
		dur: 0.6,
	});
	s += onTop(dockerMark(22, 19, 17) + text(46, 33, t.dockerStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: 0, dur: 0.6 });
	// Traefik: the only HTTP entry; routes to the services that have a UI or an API (drawn on the ground).
	s += line([traefik[0], 398], [traefik[0], traefik[1] + 20], 'edge', { fx: 'draw', at: 0.6, dur: 0.5 });
	s += onTop(text(traefik[0] - 8, 396, 'HTTP', { cls: 'sub', anchor: 'end' }), { fx: 'fade', at: 0.6 });
	for (const [to, when] of [[mail, at.mail], [plane, at.plane], [api, at.api], [web, at.web]] as [Pt, number][])
		s += line(traefik, to, 'edge route', { fx: 'draw', at: when + 0.2, dur: 0.6 });
	s += brick(pg[0], pg[1], 'src', { w: 36, h: 32, label: 'Postgres', sub: '+ pgvector', c: { fx: 'rise', at: at.pg } });
	s += litTop(pg[0], pg[1], 'src', 36, 32, at.pg + 0.1, at.silo);
	s += brick(silo[0], silo[1], 'src', { w: 36, h: 24, label: 'silo', sub: t.s3, c: { fx: 'rise', at: at.silo } });
	s += litTop(silo[0], silo[1], 'src', 36, 24, at.silo + 0.1, at.mail);
	s += brick(mail[0], mail[1], 'ext', { w: 36, h: 20, label: 'Mailpit', sub: t.mail, c: { fx: 'rise', at: at.mail } });
	s += litTop(mail[0], mail[1], 'ext', 36, 20, at.mail + 0.1, at.plane);
	s += brick(plane[0], plane[1], 'ext', { w: 42, h: 36, layers: 3, label: 'Plane', sub: t.planeServices, c: { fx: 'rise', at: at.plane } });
	s += litTop(plane[0], plane[1], 'ext', 42, 36, at.plane + 0.1, at.api);
	s += brick(api[0], api[1], 'step', { w: 40, h: 36, label: 'copilot-api', sub: t.apiSub, mono: true, c: { fx: 'rise', at: at.api } });
	s += litTop(api[0], api[1], 'step', 40, 36, at.api + 0.1, at.web);
	// fastembed: the embeddings are computed inside copilot-api, never by a cloud API.
	s += g(box(api[0], api[1], 15, 15, 10, 36), 'sf-brick k-step', { fx: 'pop', at: at.fe });
	s += litTop(api[0], api[1], 'step', 15, 10, at.fe + 0.1, at.lm, 36);
	s += brick(web[0], web[1], 'step', { w: 36, h: 24, label: 'copilot-web', sub: 'Next.js', mono: true, c: { fx: 'rise', at: at.web } });
	s += litTop(web[0], web[1], 'step', 36, 24, at.web + 0.1, at.fe);
	s += brick(traefik[0], traefik[1], 'src', { w: 44, h: 12, label: 'Traefik', sub: t.singleEntry, at: 'right', c: { fx: 'rise', at: at.traefik } });
	s += litTop(traefik[0], traefik[1], 'src', 44, 12, at.traefik + 0.1, at.pg);

	// The AI stack: a server we run (LM Studio on the Mac mini today) holding a swappable open-weight model,
	// and, apart, the cloud API, locked until pseudonymization.
	const ax = 621;
	const server: Pt = [ax, 122];
	const cloud: Pt = [ax - 26, 296];
	s += g(`<rect class="zone" x="530" y="10" width="182" height="374" rx="12"/>`, '', { fx: 'fade', at: at.lm - 0.25 });
	s += onTop(g(chipGlyph(546, 21), 'k-ext') + text(570, 33, t.aiStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: at.lm - 0.25 });
	s += brick(server[0], server[1], 'ext', { w: 50, h: 40, c: { fx: 'rise', at: at.lm } });
	s += litTop(server[0], server[1], 'ext', 50, 40, at.lm + 0.1, at.swap);
	s += onTop(
		text(ax, 166, 'LM Studio · Mac mini', { cls: 'lbl' }) +
			text(ax, 181, t.today, { cls: 'sub' }),
		{ fx: 'fade', at: at.lm + 0.1 },
	);
	s += onTop(t.anyServer.map((l, i) => text(ax, 198 + i * 13, l, { cls: 'sub note' })).join(''), { fx: 'fade', at: 6.2 });
	// The model is a cartridge in the server: Gemma today, an open-weight Mistral just as well. Gemma until the
	// swap; Mistral while the swap is read; back to Gemma (today's model) as the run moves on.
	const slot: Pt = [ax, server[1] - 14];
	s += modelChip(slot, 'Gemma', { fx: 'pop', at: 5.7, out: 7.3 });
	s += modelChip(slot, 'Mistral', { fx: 'pop', at: at.swap, out: 7.8 });
	s += modelChip(slot, 'Gemma', { fx: 'pop', at: at.cloud });
	// The network, from copilot-api to the server; a dashed stub to the locked cloud API.
	const link: Pt[] = [
		[api[0] + 34, api[1] + 4],
		[524, api[1] + 4],
		[524, server[1] + 6],
		[server[0] - 44, server[1] + 6],
	];
	s += poly(link, 'net', { fx: 'fade', at: 5.6 });
	s += onTop(text(440, api[1] - 2, t.network, { cls: 'sub' }), { fx: 'fade', at: 5.6 });
	s += dot(link, 5.8, 0.6, 'ext', 3) + dot([...link].reverse(), 6.5, 0.6, 'ext', 3);
	s += g(`<line class="divider" x1="544" y1="243" x2="698" y2="243"/>`, '', { fx: 'fade', at: 7.9 });
	s += poly([[524, api[1] + 4], [524, cloud[1] - 6], [cloud[0] - 22, cloud[1] - 6]], 'net faint', { fx: 'fade', at: at.cloud });
	s += brick(cloud[0], cloud[1], 'ext', { w: 26, h: 16, cls: 'dim', c: { fx: 'rise', at: at.cloud } });
	s += litTop(cloud[0], cloud[1], 'ext', 26, 16, at.cloud + 0.1);
	s += padlock(cloud[0] + 46, cloud[1] - 14, { fx: 'pop', at: 8.5 });
	s += onTop(
		text(ax, 334, t.cloudApi, { cls: 'lbl small' }) +
			t.cloudLocked.map((l, i) => text(ax, 349 + i * 13, l, { cls: 'sub' })).join(''),
		{ fx: 'fade', at: 8.3 },
	);
	return s;
}

// ─── Scene 2: the inputs (ingest graph, then the knowledge index) ─────────────────────────────────────
const KNOWLEDGE_AT = 6.0; // the authored moment the inputs chapter reaches the knowledge index (`read_sections`)
/** The ingest row's columns after normalize_messages (drop_duplicates, save_feedback, attribute_relayed,
 * archive_payloads): the knowledge row above stands on the same four. */
const COLUMNS = [420, 495, 575, 660] as const;

function inputs(t: Words): string {
	const ys = [74, 150, 226, 302];
	const channels = [
		[t.emails, 'Mailpit'],
		[t.intake, 'Plane Intake'],
		[t.comments, 'Plane'],
		[t.inapp, t.inappSub],
	];
	const fetches = ['fetch_mailpit', 'fetch_plane_intake', 'fetch_plane_comments', 'fetch_storage_drops'];
	const fx = 205;
	const nodes = chain<Node>([
		{ id: 'normalize_messages', x: 345, y: 190, t: 2.8 },
		{ id: 'drop_duplicates', x: COLUMNS[0], y: 190, above: true, t: 3.4 },
		{ id: 'save_feedback', x: COLUMNS[1], y: 190, t: 4.0 },
		{ id: 'attribute_relayed', x: COLUMNS[2], y: 190, above: true, t: 4.6 },
		{ id: 'archive_payloads', x: COLUMNS[3], y: 190, t: 5.2, next: KNOWLEDGE_AT }, // the run moves on to the second input
	]);
	const pg: Pt = [495, 318];
	const silo: Pt = [660, 318];
	// The ingest graph's title sits under the start of its chain: the top row belongs to the knowledge index.
	let s = header(345, 272, 'ingest', t, 'middle') + text(345, 290, t.noModel, { cls: 'sub', anchor: 'middle' });
	channels.forEach(([label, sub], i) => {
		s += brick(58, ys[i], 'src', { w: 30, h: 18, label, sub, c: { fx: 'rise', at: 0.2 + i * 0.15 } });
		s += line([84, ys[i] - 4], [fx - 14, ys[i]], 'edge', { fx: 'draw', at: 0.8, dur: 0.4 });
		s += poly([[fx + 12, ys[i]], [300, 190], [nodes[0].x - 12, 190]], 'edge', { fx: 'draw', at: 1.0, dur: 0.5 });
		s += tile({ id: fetches[i], x: fx, y: ys[i], t: 1.9, next: 2.8 }, 0.5 + i * 0.1);
	});
	s += rail(nodes, 1.0, 0.1);
	s += line([pg[0], 190 + ORB.step], [pg[0], pg[1] - 50], 'edge arrow', { fx: 'draw', at: 1.2, dur: 0.4 });
	s += line([silo[0], 190 + ORB.step], [silo[0], silo[1] - 46], 'edge arrow', { fx: 'draw', at: 1.2, dur: 0.4 });
	s += brick(pg[0], pg[1], 'src', { h: 34, label: 'Postgres', sub: t.feedbackTable, c: { fx: 'rise', at: 1.3 } });
	s += brick(silo[0], silo[1], 'src', { w: 40, h: 24, label: 'silo', sub: t.rawArchive, c: { fx: 'rise', at: 1.4 } });
	// One message per channel, moved stage by stage: fetched in parallel, then one chain, side by side on each
	// node. The third repeats words already stored: drop_duplicates drops it. The others go into Postgres at
	// save_feedback; at archive_payloads a raw copy goes to storage.
	const row = (n: Node, i: number): Pt => [n.x + (i - 1.5) * 9, n.y - ORB.step - 6]; // riding over the sphere
	const [normalizeMessages, dropDuplicates, saveFeedback] = nodes;
	ys.forEach((y, i) => {
		const pts: string[] = [
			`70,${y - 8}@1.6`,
			`${fx},${y - 8}@1.9`,
			`${fx},${y - 8}@2.5`,
			`300,182@2.65`,
			`${r(row(normalizeMessages, i)[0])},${r(row(normalizeMessages, i)[1])}@2.8`,
			`${r(row(normalizeMessages, i)[0])},${r(row(normalizeMessages, i)[1])}@3.1`,
			`${r(row(dropDuplicates, i)[0])},${r(row(dropDuplicates, i)[1])}@3.4`,
		];
		if (i !== 2) pts.push(`${r(row(dropDuplicates, i)[0])},${r(row(dropDuplicates, i)[1])}@3.7`, `${r(row(saveFeedback, i)[0])},${r(row(saveFeedback, i)[1])}@4.0`, `${pg[0]},${pg[1] - 36}@4.25`);
		else pts.push(`${r(row(dropDuplicates, i)[0])},${r(row(dropDuplicates, i)[1])}@3.5`);
		s += `<circle class="sf-dot k-src sf-moving" r="3.5" cx="0" cy="0"${cue({ fx: 'move', path: pts.join(' ') })}/>`;
	});
	const [dx, dy] = row(dropDuplicates, 2);
	s += `<circle class="sf-drop" cx="${r(dx)}" cy="${r(dy)}" r="7"${cue({ fx: 'fade', at: 3.45, dur: 0.2, out: 3.5 })}/>`;
	s += dot([[660, 182], [silo[0], silo[1] - 30]], 5.25, 0.35, 'src');
	return s + knowledge(t);
}

/** René's second input, along the top of the inputs chapter: the knowledge index's run (api/app/console/knowledge.py:
 * read_sections, embed_sections, save_sections). The two public sites are cut into sections; only the new or changed
 * ones become vectors, in process, and land in their table (save_sections is drawn as that landing). Drawn with the
 * rest, lit after the ingest graph's last step. Its four marks stand on the ingest row's last four columns (`COLUMNS`,
 * drop_duplicates to archive_payloads), so the two inputs read as one grid. */
function knowledge(t: Words): string {
	const y = 96;
	const [pagesX, readX, embedX, tableX] = COLUMNS;
	const pages: Pt = [pagesX, y];
	const table: Pt = [tableX, y];
	const nodes = chain<Node>([
		{ id: 'read_sections', x: readX, y, above: true, t: KNOWLEDGE_AT }, // above: the wiki pile's label is beside
		{ id: 'embed_sections', x: embedX, y, low: true, t: KNOWLEDGE_AT + 0.6 },
	]);
	const [readSections, embedSections] = nodes;
	const left = pagesX - 26; // the title starts at the wiki pile's left edge
	let s = text(left, 34, t.knowledgeIndex, { cls: 'hdr', anchor: 'start' }) + text(left, 52, t.secondInput, { cls: 'sub', anchor: 'start' });
	s += line([pages[0] + 22, y], [readSections.x - 12, y], 'edge', { fx: 'draw', at: 1.6, dur: 0.4 });
	s += line([embedSections.x + 12, y], [table[0] - 26, y], 'edge arrow', { fx: 'draw', at: 1.7, dur: 0.4 });
	s += brick(pages[0], pages[1], 'src', { w: 26, h: 16, layers: 2, label: t.wikiDocs, sub: t.publicSites, c: { fx: 'rise', at: 1.5 } });
	s += rail(nodes, 1.6, 0.1);
	s += brick(table[0], table[1], 'src', { w: 30, h: 22, label: 'knowledge_chunk', sub: 'Postgres', mono: true, c: { fx: 'rise', at: 1.7 } });
	// read_sections: a page arrives and is cut into sections (three chips); embed_sections: they leave as
	// vectors for the table (save_sections, drawn as the table they land in).
	s += dot([[pages[0], y - 18], [readSections.x, y - 10]], 5.7, 0.3, 'src');
	const chipY = y - ORB.step - 5; // the sections ride just over the spheres, under read_sections' name
	[-9, 0, 9].forEach((dx, i) => {
		s += `<circle class="sf-dot k-src" r="2.5" cx="${readSections.x + dx}" cy="${chipY}"${cue({ fx: 'pop', at: 6.05 + i * 0.08, out: 6.6 })}/>`;
		s += dot([[readSections.x + dx, chipY], [embedSections.x + dx, chipY]], 6.3 + i * 0.03, 0.27, 'src', 2.5);
		const leave = 6.7 + i * 0.12; // each section leaves as its vector, a small flat column, for the table
		const path = `${r(embedSections.x + dx)},${chipY}@${r(leave)} ${r(table[0] + dx / 2)},${y - 26}@${r(leave + 0.3)}`;
		s += `<g class="k-step sf-moving"${cue({ fx: 'move', path })}>${matrix(0, 0, 1, 3, 3)}</g>`;
	});
	return s;
}

// ─── Scene 3: Understand (analyze graph) ──────────────────────────────────────────────────────────────
function understand(t: Words): string {
	const y1 = 172;
	const y2 = 316;
	const nodes = chain<Node>([
		{ id: 'load_unread_feedback', x: 70, y: y1, t: 1.5 }, // in from the edge: the longest label
		{ id: 'read_feedback', x: 152, y: y1, low: true, t: 2.1 },
		{ id: 'embed_feedback', x: 246, y: y1, t: 3.4 },
		{ id: 'assign_to_themes', x: 340, y: y1, low: true, t: 4.3 },
		{ id: 'group_new_themes', x: 434, y: y1, t: 4.9 },
		{ id: 'name_themes', x: 528, y: y1, low: true, t: 6.0 },
		{ id: 'save_themes', x: 622, y: y1, t: 7.2 }, // `next` set below: the trend is its own step
		{ id: 'plan_requests', x: 340, y: y2, t: 7.9 },
		{ id: 'match_to_backlog', x: 455, y: y2, low: true, t: 8.5 },
		{ id: 'write_requests', x: 565, y: y2, t: 9.4 },
		{ id: 'save_requests', x: 664, y: y2, low: true, t: 10.3 },
	]);
	const m: Pt = [340, 74]; // over the middle of the graph: its calls go out to both sides
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	at('save_themes').next = 7.4;
	let s = header(24, 34, 'analyze', t);
	s += model(m[0], m[1], t, 0.3);
	s += poly([[622, y1], [690, y1 + 40], [690, 252], [340, 252], [340, y2]], 'edge', { fx: 'fade', at: 0.9 }); // under the spheres
	s += rail(nodes.slice(0, 7), 0.2, 0.08);
	s += rail(nodes.slice(7), 0.8, 0.08);
	// embed_feedback: in-process, never a cloud API (hard rule 12).
	const fe: Pt = [246, 262];
	s += line([fe[0], y1 + ORB.step], [fe[0], fe[1] - 30], 'edge local', { fx: 'fade', at: 1.0 });
	s += brick(fe[0], fe[1], 'step', { w: 22, h: 16, label: 'fastembed', sub: t.inProcess, mono: true, c: { fx: 'rise', at: 1.0 } });
	s += `<g class="sf-brick k-step"${cue({ fx: 'fade', at: 3.4, dur: 0.3, out: 3.5, breathe: true })}>${box(fe[0], fe[1], 22, 22, 16, 0, ' hl')}</g>`;
	// A feedback goes in as a dot; it comes out as its vector, a flat matrix beside fastembed.
	s += dot([[fe[0], y1 + ORB.step], [fe[0], fe[1] - 30]], 3.3, 0.25, 'src');
	const vec: Pt = [176, 236]; // left of fastembed, its words a line above fastembed's
	s += g(matrix(vec[0], vec[1], 6, 2, 6), 'k-step', { fx: 'pop', at: 3.6 });
	onTop(text(vec[0], vec[1] + 21, t.vectorSize, { cls: 'sub' }), { fx: 'fade', at: 3.7 });
	// Model calls: read_feedback, name_themes, match_to_backlog, write_requests.
	for (const id of ['read_feedback', 'name_themes', 'match_to_backlog', 'write_requests']) {
		const n = at(id);
		s += call(mOut, crown(n), n.t as number);
	}
	s += token(nodes as { x: number; y: number; t: number }[]);
	// Themes: vectors scatter at embed_feedback, code groups them at group_new_themes, the model names them, code
	// finds the trend.
	const groups: { c: Pt; label: string; rising?: boolean }[] = [
		{ c: [428, 70], label: t.themeWebhooks },
		{ c: [536, 80], label: t.themeGantt, rising: true },
		{ c: [664, 70], label: t.themeFields },
	];
	const offs: Pt[] = [
		[-13, -5],
		[9, -8],
		[-4, 9],
		[13, 6],
		[0, -1],
	];
	let seed = 7;
	const rand = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280) * 2 - 1;
	groups.forEach((gr, gi) => {
		const ring = `<ellipse class="theme-ring${gr.rising ? ' rising' : ''}" cx="${gr.c[0]}" cy="${gr.c[1]}" rx="27" ry="19"${cue({ fx: 'fade', at: 5.5 })}/>`;
		s += ring;
		offs.forEach(([ox, oy], k) => {
			const end: Pt = [gr.c[0] + ox, gr.c[1] + oy];
			const start: Pt = [545 + rand() * 130, 78 + rand() * 32];
			const path = `${r(start[0])},${r(start[1])}@${Math.round((3.5 + (gi * 5 + k) * 0.03) * 100) / 100} ${r(start[0])},${r(start[1])}@4.9 ${r(end[0])},${r(end[1])}@5.6`;
			s += `<circle class="vec k-${gr.rising ? 'step' : 'src'} sf-moving" r="3" cx="0" cy="0"${cue({ fx: 'move', path })} data-stay="1"/>`;
			// the final frame (reduced motion, no script): the dot sits in its theme
			s += `<circle class="vec k-${gr.rising ? 'step' : 'src'} sf-still-only" r="3" cx="${r(end[0])}" cy="${r(end[1])}"/>`;
		});
		onTop(text(gr.c[0], gr.c[1] + 34, gr.label, { cls: `sub theme-lbl${gr.rising ? ' rising' : ''}` }), { fx: 'fade', at: 6.7 });
	});
	const rg = groups[1].c;
	s += g(
		`<path class="rise-arrow" d="M${rg[0] + 36},${rg[1] + 10} l0,-20 m-6,6 l6,-6 l6,6"/>` + text(rg[0] + 46, rg[1] + 4, t.rising, { cls: 'lbl rising-t', anchor: 'start' }),
		'',
		{ fx: 'pop', at: 7.4 },
	);
	s += `<ellipse class="theme-ring rising glow" cx="${rg[0]}" cy="${rg[1]}" rx="27" ry="19"${cue({ fx: 'fade', at: 7.4, dur: 0.3, out: 7.5, breathe: true })}/>`;
	return s;
}

// ─── Scene 4: Prioritize (prioritize graph) ───────────────────────────────────────────────────────────
function prioritize(t: Words): string {
	const y = 166;
	const nodes = chain<Node>([
		{ id: 'load_requests', x: 62, y, t: 1.3 },
		{ id: 'select_evidence', x: 149, y, low: true, t: 1.9 },
		{ id: 'assess_impact', x: 236, y, t: 2.5 },
		{ id: 'score_rice', x: 323, y, low: true, t: 3.7, kind: 'src' },
		{ id: 'propose_moscow', x: 410, y, t: 4.6 },
		{ id: 'rank_requests', x: 497, y, low: true, t: 5.6, kind: 'src' },
		{ id: 'explain_ranks', x: 584, y, t: 6.5 },
		{ id: 'save_scores', x: 671, y, low: true, t: 7.9 },
	]);
	const m: Pt = [410, 74];
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	let s = header(24, 34, 'prioritize', t);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes, 0.2, 0.08);
	for (const id of ['assess_impact', 'propose_moscow', 'explain_ranks']) {
		const n = at(id);
		s += call(mOut, crown(n), n.t as number);
	}
	s += token(nodes as { x: number; y: number; t: number }[]);
	// What the model returns (green): judgments and words, never a number it computed.
	s += chip(236, 236, t.impactLevel, 'ext', { fx: 'pop', at: 3.2 });
	s += chip(236, 262, t.tshirt, 'ext', { fx: 'pop', at: 3.35 });
	s += chip(410, 236, t.ceiling, 'ext', { fx: 'pop', at: 5.2 });
	// The calculator: code computes RICE and applies the MoSCoW capacity rule (hard rule 1).
	const calc: Pt = [323, 330];
	s += poly([[323, y + 48], [calc[0], calc[1] - 50]], 'edge', { fx: 'fade', at: 0.6 });
	s += poly([[497, y + 48], [497, 296], [calc[0] + 38, 316]], 'edge', { fx: 'fade', at: 0.6 });
	s += brick(calc[0], calc[1], 'src', { w: 40, h: 26, label: 'scoring.py', sub: t.codeComputes, mono: true, at: 'left', c: { fx: 'rise', at: 0.5 } });
	s += `<g class="sf-brick k-src"${cue({ fx: 'fade', at: 3.7, dur: 0.3, out: 3.8, breathe: true })}>${box(calc[0], calc[1], 40, 40, 26, 0, ' hl')}</g>`;
	s += `<g class="sf-brick k-src"${cue({ fx: 'fade', at: 5.6, dur: 0.3, out: 5.7, breathe: true })}>${box(calc[0], calc[1], 40, 40, 26, 0, ' hl')}</g>`;
	s += text(calc[0], calc[1] + 42, 'R × I × C ÷ E', { cls: 'sub mono' });
	// The ranking: numbers by code (neutral), MoSCoW by code from the model's ceilings, rationale by the model.
	const rows = [
		{ score: '42.0', tag: 'M', w: 96 },
		{ score: '18.5', tag: 'S', w: 50 },
		{ score: '6.2', tag: 'C', w: 20 },
	];
	s += g(text(528, 238, t.ranking, { cls: 'hdr', anchor: 'start' }), '', { fx: 'fade', at: 3.75 });
	rows.forEach((row, i) => {
		const ry = 260 + i * 42;
		s += text(528, ry + 4, String(i + 1), { cls: 'sub mono', anchor: 'start' });
		s += `<rect class="bar" x="542" y="${ry - 6}" width="${row.w}" height="12" rx="3"${cue({ fx: 'grow', at: 3.8 + i * 0.1, dur: 0.4 })}/>`;
		s += g(text(542 + row.w + 6, ry + 4, row.score, { cls: 'sub mono', anchor: 'start' }), '', { fx: 'fade', at: 3.95 + i * 0.1 });
		s += chip(686, ry, row.tag, 'src', { fx: 'pop', at: 5.7 + i * 0.1 }, true, 24);
		s += `<path class="scribble" d="M542,${ry + 16} q12,-5 24,0 t24,0 t24,0 t24,0"${cue({ fx: 'draw', at: 7.0 + i * 0.2, dur: 0.5 })} pathLength="1"/>`;
	});
	s += g(text(700, 392, t.rationale, { cls: 'sub model-t', anchor: 'end' }), '', { fx: 'fade', at: 7.0 });
	return s;
}

// ─── Scene 5: Formalize (stories graph) ───────────────────────────────────────────────────────────────
function formalize(t: Words): string {
	const y = 172;
	const nodes = chain<Node>([
		{ id: 'load_request', x: 52, y, t: 1.2 },
		{ id: 'draft', x: 136, y, low: true, t: 1.8 },
		{ id: 'invest_critic', x: 222, y, t: 2.8 },
		{ id: 'estimate', x: 322, y, low: true, t: 4.9 },
		{ id: 'review', x: 420, y, kind: 'po', t: 5.9 },
		{ id: 'approve', x: 515, y, low: true, t: 7.7 },
		{ id: 'push_to_plane', x: 604, y, t: 8.6 },
		{ id: 'export', x: 688, y, low: true, t: 9.5 },
	]);
	const revise: Node = { id: 'revise', x: 180, y: 112, above: true, t: 3.6, next: 4.6 };
	const m: Pt = [322, 70];
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	at('invest_critic').next = revise.t; // the run goes on to revise: the critic's light goes out
	let s = header(24, 34, 'stories', t);
	s += model(m[0], m[1], t, 0.3);
	// The critic sends a story with a ko to revise, at most twice, then on to estimate.
	s += poly([[222, y - 4], [180, 112], [136, y - 4]], 'edge loop', { fx: 'fade', at: 0.6 });
	s += tile(revise, 0.6);
	onTop(text(180, 64, t.twiceAtMost, { cls: 'sub' }), { fx: 'fade', at: 0.8 });
	s += rail(nodes, 0.2, 0.08);
	// reject: nothing leaves René.
	s += line([420, y + ORB.po], [420, 254], 'edge faint', { fx: 'fade', at: 0.9 });
	s += tile({ id: 'reject', x: 420, y: 262, kind: 'src' }, 0.9);
	for (const id of ['draft', 'invest_critic', 'estimate']) {
		const n = at(id);
		s += call(mOut, crown(n), n.t as number);
	}
	s += call(mOut, crown(revise), revise.t as number);
	// After revise, the run goes back through the critic and on to estimate, all in the move to estimate.
	const path: { x: number; y: number; t: number; leave?: number }[] = [...nodes.slice(0, 3), revise, nodes[2], ...nodes.slice(3)].map(
		(n) => ({ x: n.x, y: n.y, t: n.t as number }),
	);
	path[3] = { ...path[3], leave: 4.62 };
	path[4] = { ...path[4], t: 4.76, leave: 4.77 };
	s += token(path);
	// The story card: drafted, critiqued against INVEST, estimated.
	const cx0 = 26;
	const cy0 = 234;
	s += g(
		`<rect class="card" x="${cx0}" y="${cy0}" width="230" height="138" rx="10"/>` +
			text(cx0 + 14, cy0 + 24, t.userStory, { cls: 'lbl', anchor: 'start' }) +
			[0, 1, 2].map((i) => `<line class="txt" x1="${cx0 + 14}" y1="${cy0 + 44 + i * 16}" x2="${cx0 + (i === 2 ? 150 : 206)}" y2="${cy0 + 44 + i * 16}"/>`).join('') +
			text(cx0 + 14, cy0 + 94, 'Given · When · Then', { cls: 'sub mono', anchor: 'start' }),
		'sf-card k-step',
		{ fx: 'rise', at: 2.2 },
	);
	'INVEST'.split('').forEach((ch, i) => {
		const lx = cx0 + 22 + i * 22;
		s += g(text(lx, cy0 + 130, ch, { cls: 'sub mono invest' }) + `<path class="tick model" d="M${lx - 4},${cy0 + 113} l3,3 l6,-7"/>`, '', { fx: 'pop', at: 2.85 + i * 0.06 });
	});
	s += chip(cx0 + 196, cy0 + 24, t.points, 'ext', { fx: 'pop', at: 5.3 }, true, 48);
	// review: the graph stops on interrupt() and waits for the PO.
	s += g(text(420, 108, 'interrupt()', { cls: 'lbl mono po-t' }) + text(420, 124, t.waitsForPo, { cls: 'sub po-t' }), '', { fx: 'fade', at: 5.9 });
	// The gate is marked by its own lit ring (`lit`): no second ring, so the waiting moment reads at once.
	s += g(`<circle class="po-badge" cx="515" cy="124" r="11"/><path class="tick po" d="M509,124 l4,4 l8,-9"/>` + text(532, 128, t.approved, { cls: 'sub po-t', anchor: 'start' }), '', { fx: 'pop', at: 7.7 });
	// Only after approval: the work item in Plane, the Markdown export in storage.
	const plane: Pt = [566, 326];
	const silo: Pt = [680, 326];
	s += brick(plane[0], plane[1], 'ext', { w: 46, h: 30, label: 'Plane', sub: t.workItem, c: { fx: 'rise', at: 0.4 } });
	s += brick(silo[0], silo[1], 'src', { w: 34, h: 22, label: 'silo', sub: 'story.md', c: { fx: 'rise', at: 0.5 } });
	s += line([604, y + ORB.step], [plane[0] + 10, plane[1] - 46], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += line([688, y + ORB.step], [silo[0] + 2, silo[1] - 40], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += `<rect class="mini-card k-step sf-moving" x="-9" y="-6" width="18" height="12" rx="2"${cue({ fx: 'move', path: `604,160@8.6 ${plane[0] + 4},${plane[1] - 40}@9.0` })}/>`;
	s += `<g class="sf-brick k-ext"${cue({ fx: 'fade', at: 8.95, dur: 0.25, out: 9.0, breathe: true })}>${box(plane[0], plane[1], 46, 46, 30, 0, ' hl')}</g>`;
	s += dot([[688, 166], [silo[0], silo[1] - 30]], 9.6, 0.6, 'src');
	return s;
}

// ─── Scene 6: René (assistant graph) ──────────────────────────────────────────────────────────────────
function assistant(t: Words): string {
	const y = 128;
	const nodes = chain<Node>([
		{ id: 'prepare', x: 352, y, t: 1.6 },
		{ id: 'agent', x: 452, y, t: 2.2 },
		{ id: 'tools', x: 552, y, t: 3.1, next: 4.7 },
	]);
	const answer: Node = { id: 'answer', x: 452, y: 230, t: 5.6 };
	const m: Pt = [452, 66];
	const mOut: Pt = [m[0], m[1] - 6];
	const tools = ['search_feedback', 'get_themes', 'get_ranking', 'get_object', 'get_bug_triage', 'draft_story'];
	const pg: Pt = [652, 344];
	let s = header(696, 386, 'assistant', t, 'end');
	// The chat window.
	s += g(
		`<rect class="chat" x="22" y="30" width="262" height="342" rx="12"/>` +
			`<line class="hair" x1="22" y1="62" x2="284" y2="62"/>` +
			`<circle class="ai-dot" cx="42" cy="46" r="5"/>` +
			text(54, 51, 'René', { cls: 'lbl', anchor: 'start' }),
		'',
		{ fx: 'fade', at: 0.1 },
	);
	s += g(
		`<rect class="bubble q" x="${270 - t.question.length * 6.7 - 24}" y="84" width="${t.question.length * 6.7 + 24}" height="30" rx="15"/>` +
			text(258, 104, t.question, { cls: 'bubble-t', anchor: 'end' }),
		'',
		{ fx: 'pop', at: 0.8 },
	);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes, 0.3, 0.1) + lit(nodes[1], 4.7, 5.6); // the run comes back to agent
	s += line([452, y + ORB.step], [452, answer.y - ORB.step], 'edge', { fx: 'fade', at: 0.6 });
	s += `<path class="edge loop" d="M548,${y - 12} q-48,-34 -92,0"${cue({ fx: 'fade', at: 0.6 })}/>`;
	s += tile(answer, 0.6);
	// The six tools; get_themes is the one called here. It reads the database, René's own data.
	tools.forEach((name, i) => {
		const ty = 80 + i * 26;
		s += chip(640, ty, name, 'step', { fx: 'fade', at: 0.5 + i * 0.06 }, true, 116);
		if (name === 'get_themes')
			s += `<rect class="chip-hl" x="582" y="${ty - 10}" width="116" height="20" rx="10"${cue({ fx: 'fade', at: 3.3, dur: 0.2, out: 4.6, rest: 0.4 })}/>`;
	});
	s += line([566, y - 4], [582, 106], 'edge', { fx: 'fade', at: 0.6 });
	s += brick(pg[0], pg[1], 'src', { w: 40, h: 28, label: 'Postgres', at: 'left', c: { fx: 'rise', at: 0.6 } });
	s += line([640, 116], [pg[0], pg[1] - 46], 'beam db', { fx: 'fade', at: 3.5, dur: 0.2, out: 4.7 });
	s += dot([[640, 116], [pg[0], pg[1] - 40], [640, 116]], 3.5, 0.5, 'src', 3);
	s += dot([[pg[0] - 6, pg[1] - 40], [604, 112]], 3.9, 0.4, 'src', 3) + dot([[pg[0] + 6, pg[1] - 40], [676, 112]], 3.95, 0.4, 'src', 3);
	// The model chooses the tool (agent), then writes the answer; code checks every id and figure.
	s += call(mOut, crown(nodes[1]), 2.2);
	s += call(mOut, crown(nodes[1]), 4.7);
	s += `<line class="beam" x1="${mOut[0]}" y1="${mOut[1]}" x2="452" y2="${crown(answer)[1]}"${cue({ fx: 'fade', at: 5.6, dur: 0.2, out: 6.4 })}/>`;
	s += token([
		{ x: 352, y, t: 1.6 },
		{ x: 452, y, t: 2.2 },
		{ x: 552, y, t: 3.1 },
		{ x: 452, y, t: 4.7 },
		{ x: 452, y: answer.y, t: 5.6 },
	]);
	s += dot([[262, 100], [340, y - 8]], 1.2, 0.4, 'step', 3);
	s += g(
		`<path class="tick" d="M492,${answer.y - 4} l4,4 l8,-9"/>` + text(510, answer.y + 2, t.idsChecked, { cls: 'sub', anchor: 'start' }),
		'',
		{ fx: 'pop', at: 6.4 },
	);
	// The answer, with the feedback ids it rests on.
	s += dot([[452, answer.y - 8], [270, 196]], 6.5, 0.3, 'step', 3);
	s += g(
		`<rect class="bubble a" x="36" y="148" width="234" height="96" rx="14"/>` +
			text(50, 174, t.answer, { cls: 'bubble-t', anchor: 'start' }) +
			`<line class="txt" x1="50" y1="190" x2="240" y2="190"/><line class="txt" x1="50" y1="204" x2="196" y2="204"/>`,
		'sf-answer',
		{ fx: 'pop', at: 6.7 },
	);
	['#128', '#305', '#411'].forEach((id, i) => {
		s += chip(78 + i * 58, 226, id, 'src', { fx: 'pop', at: 6.9 + i * 0.1 }, true, 50);
	});
	s += g(text(36, 270, t.evidence, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: 7.1 });
	return s;
}

/** The chapters, in order; a page shows one with `<SystemFilm chapter="…" />`. */
export const CHAPTERS = ['stack', 'inputs', 'understand', 'prioritize', 'formalize', 'assistant'] as const;
export type ChapterKey = (typeof CHAPTERS)[number];
const DRAW = [stack, inputs, understand, prioritize, formalize, assistant];

/**
 * When each step fires on the authored clock, and what fires (the colour of its name in the subtitle: indigo
 * for a node of our code, green when the step calls the model or is the model, amber for the PO, grey for plain
 * infrastructure). In order, one entry per step of the chapter's `steps` in ./text.ts.
 */
const STEPS: [number, Kind][][] = [
	// stack, one brick per step: Traefik, Postgres, silo, Mailpit, Plane, copilot-api, copilot-web, fastembed,
	// LM Studio, the model swap, the cloud API (the `at` table in stack())
	[
		[0.3, 'src'], [1.0, 'src'], [1.6, 'src'], [2.2, 'ext'], [2.8, 'ext'], [3.4, 'step'], [4.0, 'step'], [4.6, 'step'],
		[5.4, 'ext'], [7.5, 'ext'], [8.0, 'ext'],
	],
	// inputs: the four fetches, normalize_messages, drop_duplicates, save_feedback, attribute_relayed,
	// archive_payloads; then the knowledge index, René's second input: read_sections, embed_sections (in process,
	// so ours: indigo)
	[[1.9, 'step'], [2.8, 'step'], [3.4, 'step'], [4.0, 'step'], [4.6, 'step'], [5.2, 'step'], [6.0, 'step'], [6.6, 'step']],
	// understand: the nodes of analyze, and the trend (computed by code when themes are read)
	[
		[1.5, 'step'], [2.1, 'ext'], [3.4, 'step'], [4.3, 'step'], [4.9, 'step'], [6.0, 'ext'],
		[7.2, 'step'], [7.4, 'src'], [7.9, 'step'], [8.5, 'ext'], [9.4, 'ext'], [10.3, 'step'],
	],
	// prioritize
	[[1.3, 'step'], [1.9, 'step'], [2.5, 'ext'], [3.7, 'src'], [4.6, 'ext'], [5.6, 'src'], [6.5, 'ext'], [7.9, 'step']],
	// formalize: … review and approve belong to the PO
	[[1.2, 'step'], [1.8, 'ext'], [2.8, 'ext'], [3.6, 'ext'], [4.9, 'ext'], [5.9, 'po'], [7.7, 'po'], [8.6, 'step'], [9.5, 'step']],
	// assistant: prepare, agent, tools, agent again, answer, check_answer
	[[1.6, 'step'], [2.2, 'ext'], [3.1, 'step'], [4.7, 'ext'], [5.6, 'ext'], [6.4, 'step']],
];

/** A step of a chapter on the real clock: its name, its words, what fires, and when its node is reached (its
 * dwell, DWELL seconds, starts then: timing.ts). */
export interface Step {
	label: string;
	text: string;
	kind: Kind;
	arrive: number;
}

const rr = (n: number) => Math.round(n * 100) / 100;

/** Every authored time of a drawn scene, mapped onto the real clock (timing.ts): effects keep their eased feel
 * (never longer than the pace's DUR_CAP × their authored length), leavings wait for the run to move on. */
function retime(svg: string, real: Clock, cap: number): string {
	return svg
		.replace(/data-at="([\d.]+)" data-dur="([\d.]+)"(?: data-out="([\d.]+)")?/g, (_, a: string, d: string, o?: string) => {
			const at = Number(a);
			const dur = Number(d);
			const start = real.map(at);
			const len = Math.max(0.15, Math.min(real.map(at + dur) - start, dur * cap));
			const out = o === undefined ? '' : ` data-out="${rr(Math.max(start + len, real.out(Number(o))))}"`;
			return `data-at="${rr(start)}" data-dur="${rr(len)}"${out}`;
		})
		.replace(/data-path="([^"]+)"/g, (_, path: string) => `data-path="${path.replace(/@([\d.]+)/g, (__, t: string) => `@${rr(real.map(Number(t)))}`)}"`);
}

/** One chapter's scene, numbered `as` in its film, at a pace (timing.ts): its SVG, its steps on the real clock and
 * its length. */
export function buildScene(t: Words, i: number, as = i, pace: PaceName = 'read'): { svg: string; steps: Step[]; length: number } {
	overlay = [];
	built = 0;
	const shapes = DRAW[i](t) + overlay.join('');
	const texts = t.chapterList[i].steps;
	const marks = STEPS[i];
	if (texts.length !== marks.length) throw new Error(`system film: chapter ${CHAPTERS[i]} has ${texts.length} step texts for ${marks.length} steps`);
	for (const [label, text] of texts)
		if (count(text) > MAX_WORDS) throw new Error(`system film: the step "${label}" (${CHAPTERS[i]}) has ${count(text)} words, more than a dwell can hold`);
	const real = clock(
		marks.map(([a]) => a),
		built,
		PACES[pace],
	);
	const steps = texts.map(([label, text], k) => ({ label, text, kind: marks[k][1], ...real.steps[k] }));
	const length = Math.round(real.length * 10) / 10;
	const svg = `<g class="sf-scene" data-scene="${as}" data-length="${length}" data-fx="fade" data-at="0" data-dur="0.4">${retime(shapes, real, PACES[pace].DUR_CAP)}</g>`;
	return { svg, steps, length };
}

// ─── Shared with the landing's product film (./product-scenes.ts) ─────────────────────────────────────
// The product film draws with these same primitives and cues. The drawing state (the label overlay, the build
// clock) stays in this module: drawScene() resets it around one scene.

/** Draws one scene: its shapes with their labels on top, and when it has finished building (authored seconds). */
export function drawScene(draw: () => string): { shapes: string; built: number } {
	overlay = [];
	built = 0;
	const shapes = draw() + overlay.join('');
	return { shapes, built };
}

export { r, cue, g, onTop, text, brick, tile, litTop, token, dot, line, call, chip, padlock, header, model, retime, box, footprint };
export type { Kind, Pt, Node, Cue };
