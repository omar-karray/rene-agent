// The system film's six scenes, drawn at build time as one inline SVG string (no client code for drawing).
//
// Keep it TRUE to the code. Every name below is a real one; when the stack or a graph changes, edit this file:
// - scene 0, the stack: services of docker-compose.yml and infra/prod/compose.prod.yml (Authelia, online only);
// - scene 1, analyze: the `analyze` run's four stages and the `add_node` names inside each
//   (api/app/analysis/graphs/{pipeline,read_feedback,ground_needs,plan_requests,group_themes}.py);
// - scene 2, prioritize: api/app/prioritization/graphs/prioritize.py, and the plan's numbers from the method
//   reference's worked examples (api/app/domain/method.py, computed by api/app/prioritization/rules/);
// - scene 3, story: api/app/stories/graphs/story.py (`review` holds the `interrupt()`);
// - scene 4, assistant: api/app/assistant/graph/build.py, the v2 tools (api/app/assistant/tools/sets/v2.py) and
//   the answer check (api/app/assistant/answers/check.py `check_answer`);
// - scene 5, changes: api/app/changes/graph.py (`await_decision` holds the `interrupt()`), the merge operation
//   (api/app/changes/ops/merge.py) and the reset that keeps what the PO shaped (api/app/console/reset.py).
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
/** The Stack chapter's steps, in authored seconds: a request comes in (Traefik, Authelia, copilot-web,
 * copilot-api), copilot-api reaches each service it uses, then the models. */
const STACK_AT = { traefik: 1.2, authelia: 1.8, web: 2.4, api: 3.0, pg: 3.6, silo: 4.2, mail: 4.8, plane: 5.4, server: 6.0, embed: 6.6, cloud: 7.2 };

function stack(t: Words): string {
	// Two framed zones: the Docker stack (the compose services, and Authelia online) and the AI stack (the models).
	// The Docker stack is an isometric grid on the compose "plate": world steps of 100 along each axis.
	const cx = 262;
	const cy = 214;
	const G = (u: number, v: number): Pt => [cx + (u - v) * 100 * C, cy + (u + v) * 100 * S];
	const plate = footprint(cx, cy, 270, 270, 0);
	const [traefik, authelia, web, api] = [G(1, 1), G(1, 0), G(0, 1), G(0, 0)];
	const [pg, silo, plane, mail] = [G(-1, 1), G(-1, 0), G(-1, -1), G(0, -1)];
	const at = STACK_AT;
	const top = (p: Pt, h: number): Pt => [p[0], p[1] - h - 6]; // just over a brick's top face
	const rise = (k: number): Cue => ({ fx: 'rise', at: 0.15 + k * 0.07 });
	let s = g(`<rect class="zone" x="8" y="10" width="510" height="374" rx="12"/><polygon class="plate" points="${pts(plate)}"/>`, '', {
		fx: 'fade',
		at: 0,
		dur: 0.5,
	});
	s += onTop(dockerMark(22, 19, 17) + text(46, 33, t.dockerStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: 0, dur: 0.5 });
	// Traefik routes, drawn on the ground: the PO's screens and Authelia's portal (the API's, Mailpit's and Plane's own
	// routes are left out so their lines do not cross the labels).
	for (const to of [web, authelia]) s += line(traefik, to, 'edge route', { fx: 'fade', at: 0.5 });
	s += line([traefik[0], 398], [traefik[0], traefik[1] + 22], 'edge', { fx: 'draw', at: 0.5, dur: 0.4 });
	s += onTop(text(traefik[0] - 8, 394, 'HTTP', { cls: 'sub', anchor: 'end' }), { fx: 'fade', at: 0.5 });
	// The bricks, back to front, all standing before the request comes in.
	s += brick(plane[0], plane[1], 'ext', { w: 42, h: 36, layers: 3, c: rise(0) });
	onTop(
		text(plane[0], plane[1] - 92, 'Plane', { cls: 'lbl' }) + t.planeAny.map((l, i) => text(plane[0], plane[1] - 79 + i * 13, l, { cls: 'sub' })).join(''),
		rise(0),
	);
	s += brick(silo[0], silo[1], 'src', { w: 36, h: 24, label: 'silo', sub: t.s3, c: rise(1) });
	s += brick(mail[0], mail[1], 'ext', { w: 36, h: 20, label: 'Mailpit', sub: t.mailAny, at: 'right', c: rise(2) });
	s += brick(pg[0], pg[1], 'src', { w: 36, h: 32, label: 'Postgres', sub: '+ pgvector', c: rise(3) });
	s += brick(api[0], api[1], 'step', { w: 40, h: 36, label: 'copilot-api', sub: t.apiSub, mono: true, c: rise(4) });
	s += brick(authelia[0], authelia[1], 'src', { w: 30, h: 20, label: 'Authelia', sub: t.signIn, at: 'right', c: rise(5) });
	s += brick(web[0], web[1], 'step', { w: 32, h: 24, label: 'copilot-web', sub: 'Next.js', mono: true, c: rise(6) });
	s += brick(traefik[0], traefik[1], 'src', { w: 44, h: 12, label: 'Traefik', sub: t.singleEntry, at: 'right', c: rise(7) });
	// The request: in through Traefik, checked by Authelia, to the PO's screens, then to René's API, where it stays.
	const entry: { p: Pt; t?: number }[] = [
		{ p: [traefik[0], 392], t: at.traefik - 0.3 },
		{ p: top(traefik, 12), t: at.traefik },
		{ p: top(authelia, 20), t: at.authelia },
		{ p: top(web, 24), t: at.web },
		{ p: top(api, 36), t: at.api },
	];
	s += `<circle class="sf-token k-src sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: tour(entry) })} data-stay="1"/>`;
	s += litTop(traefik[0], traefik[1], 'src', 44, 12, at.traefik + 0.05, at.authelia);
	s += litTop(authelia[0], authelia[1], 'src', 30, 20, at.authelia + 0.05, at.web);
	s += litTop(web[0], web[1], 'step', 32, 24, at.web + 0.05, at.api);
	s += litTop(api[0], api[1], 'step', 40, 36, at.api + 0.05, at.pg);
	// copilot-api reaches each service it uses: a call out and back, the service lit while it is read.
	const apiTop = top(api, 36);
	const services: [Pt, number, number, Kind, number, number][] = [
		[pg, 36, 32, 'src', at.pg, at.silo],
		[silo, 36, 24, 'src', at.silo, at.mail],
		[mail, 36, 20, 'ext', at.mail, at.plane],
		[plane, 42, 36, 'ext', at.plane, at.server],
	];
	for (const [p, w, h, kind, a, next] of services) {
		s += dot([apiTop, top(p, h), apiTop], a + 0.03, 0.24, kind, 3);
		s += litTop(p[0], p[1], kind, w, h, a + 0.05, next);
	}

	// The AI stack: the self-hosted model server (chat and, by default, embeddings) and, apart, the Mistral cloud API,
	// behind the pseudonymisation of copilot-api.
	const ax = 621;
	const server: Pt = [ax, 118];
	const cloud: Pt = [ax, 318];
	s += g(`<rect class="zone" x="530" y="10" width="182" height="374" rx="12"/>`, '', { fx: 'fade', at: 0.3, dur: 0.5 });
	s += onTop(g(chipGlyph(546, 21), 'k-ext') + text(570, 33, t.aiStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: 0.3, dur: 0.5 });
	s += brick(server[0], server[1], 'ext', { w: 50, h: 40, c: { fx: 'rise', at: 0.55 } });
	s += modelChip([ax, server[1] - 14], 'Gemma', { fx: 'pop', at: 0.8 });
	s += onTop(
		text(ax, 166, t.modelServer, { cls: 'lbl' }) + t.serverSub.map((l, i) => text(ax, 181 + i * 13, l, { cls: 'sub' })).join(''),
		{ fx: 'fade', at: 0.6 },
	);
	const apiSide: Pt = [api[0] + 34, api[1] + 4];
	const link: Pt[] = [apiSide, [524, apiSide[1]], [524, server[1] + 6], [server[0] - 44, server[1] + 6]];
	s += poly(link, 'net', { fx: 'fade', at: 0.6 });
	s += onTop(text(440, api[1] - 2, t.network, { cls: 'sub' }), { fx: 'fade', at: 0.6 });
	s += dot(link, at.server + 0.03, 0.12, 'ext', 3) + dot([...link].reverse(), at.server + 0.16, 0.12, 'ext', 3);
	s += litTop(server[0], server[1], 'ext', 50, 40, at.server + 0.05, at.embed);
	// Embeddings: the same server by default (in process is the fallback), never a cloud API.
	s += dot(link, at.embed + 0.03, 0.12, 'ext', 3);
	s += litTop(server[0], server[1], 'ext', 50, 40, at.embed + 0.05, at.cloud);
	s += g(matrix(568, 246, 6, 2, 5), 'k-ext', { fx: 'pop', at: at.embed + 0.14 });
	s += onTop(text(594, 250, t.vectors, { cls: 'sub', anchor: 'start' }), { fx: 'fade', at: at.embed + 0.16 });
	// The cloud API: what goes there is masked on the way out, restored on the way back.
	s += g(`<line class="divider" x1="544" y1="276" x2="698" y2="276"/>`, '', { fx: 'fade', at: 0.6 });
	const cloudLink: Pt[] = [[524, apiSide[1]], [524, cloud[1]], [cloud[0] - 30, cloud[1]]];
	s += poly(cloudLink, 'net faint', { fx: 'fade', at: 0.6 });
	s += brick(cloud[0], cloud[1], 'ext', { w: 30, h: 18, c: { fx: 'rise', at: 0.7 } });
	s += onTop(text(ax, 352, 'Mistral API', { cls: 'lbl small' }) + text(ax, 366, t.cloudMasked, { cls: 'sub' }), { fx: 'fade', at: 0.75 });
	s += chip(524, 292, '[PERSONNE_1]', 'step', { fx: 'pop', at: at.cloud + 0.05 }, true);
	s += dot([apiSide, ...cloudLink], at.cloud + 0.08, 0.18, 'ext', 3);
	s += litTop(cloud[0], cloud[1], 'ext', 30, 18, at.cloud + 0.05);
	return s;
}

// ─── Scene 2: analyze (the four stages of the analyze run) ────────────────────────────────────────────
/** The analyze run's four stages (api/app/analysis/graphs/pipeline.py) and the `add_node` names inside each. */
const STAGES: [string, string[]][] = [
	['read_new_feedback', ['load_unread_feedback', 'read_feedback', 'check_readings', 'embed_needs', 'save_readings']],
	['ground_needs', ['load_ungrounded_needs', 'retrieve_sections', 'judge_needs', 'save_groundings']],
	['plan_requests', ['load_open_needs', 'attach_to_requests', 'group_new_needs', 'write_requests', 'match_to_backlog', 'save_requests']],
	['group_themes', ['load_unthemed_requests', 'assign_to_themes', 'group_new_themes', 'name_themes', 'save_themes']],
];
/** The steps of the analyze chapter: the nodes where the run stops for one e-mail; it passes the others. */
const ANALYZE_AT: Record<string, number> = {
	load_unread_feedback: 1.2,
	read_feedback: 1.8,
	check_readings: 2.6,
	embed_needs: 3.2,
	retrieve_sections: 4.0,
	judge_needs: 4.6,
	group_new_needs: 5.4,
	write_requests: 6.0,
	match_to_backlog: 6.8,
	assign_to_themes: 7.6,
	save_themes: 8.2,
};
const LANES = [100, 186, 272, 358] as const; // one row per stage
const LANE_X = [300, 620] as const; // a stage's first and last node

function analyze(t: Words): string {
	const at = ANALYZE_AT;
	const lanes: Node[][] = STAGES.map(([, ids], li) =>
		ids.map((id, k) => ({
			id,
			x: LANE_X[0] + (k * (LANE_X[1] - LANE_X[0])) / (ids.length - 1),
			y: LANES[li],
			rad: 12,
			above: k % 2 === 1,
			t: at[id],
			next: at[id] === undefined ? undefined : nextStep(at, id),
		})),
	);
	const node = (id: string) => lanes.flat().find((n) => n.id === id) as Node;
	const m: Pt = [676, 62];
	const mOut: Pt = [m[0], m[1] - 6];
	let s = header(24, 34, 'analyze', t);
	s += model(m[0], m[1], t, 0.3);
	// Each stage on its row, its name on the left; a faint path takes the run from one stage to the next.
	lanes.forEach((lane, li) => {
		const appear = 0.15 + li * 0.12;
		s += onTop(text(24, LANES[li] - 22, STAGES[li][0], { cls: 'hdr mono', anchor: 'start' }), { fx: 'fade', at: appear });
		if (li < lanes.length - 1) {
			const y = LANES[li];
			const mid = y + 43;
			s += poly([[LANE_X[1] + 12, y], [LANE_X[1] + 30, y], [LANE_X[1] + 30, mid], [LANE_X[0], mid], [LANE_X[0], LANES[li + 1] - 12]], 'edge faint', {
				fx: 'fade',
				at: appear + 0.3,
			});
		}
		s += rail(lane, appear, 0.04);
	});
	for (const id of ['read_feedback', 'judge_needs', 'write_requests', 'match_to_backlog']) s += call(mOut, crown(node(id)), at[id]);
	const way: { p: Pt; t?: number }[] = [];
	lanes.forEach((lane, li) => {
		lane.forEach((n) => way.push({ p: [n.x, n.y], t: n.t }));
		if (li < lanes.length - 1) {
			const mid = LANES[li] + 43;
			way.push({ p: [LANE_X[1] + 30, LANES[li]] }, { p: [LANE_X[1] + 30, mid] }, { p: [LANE_X[0], mid] });
		}
	});
	s += `<circle class="sf-token k-step sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: tour(way) })}/>`;

	// One e-mail, FB-612, followed down the left column: what each stage makes of it.
	const left = (label: string, mono: boolean) => 24 + chipWidth(label, mono) / 2; // a chip set against the column's edge
	const [y1, y2, y3, y4] = LANES;
	s += chip(left('FB-612', true), y1 + 4, 'FB-612', 'src', { fx: 'pop', at: at.load_unread_feedback + 0.05 }, true);
	s += onTop(text(88, y1 + 8, t.email, { cls: 'sub', anchor: 'start' }), { fx: 'fade', at: at.load_unread_feedback + 0.08 });
	s += chip(left(t.quote, false), y1 + 30, t.quote, 'src', { fx: 'pop', at: at.read_feedback + 0.1 });
	s += g(`<path class="tick code" d="M${r(24 + chipWidth(t.quote, false) + 6)},${y1 + 30} l3,3 l6,-7"/>`, '', { fx: 'pop', at: at.check_readings + 0.08 });
	s += g(matrix(168, y1 + 4, 6, 2, 5), 'k-ext', { fx: 'pop', at: at.embed_needs + 0.1 });
	s += onTop(text(196, y1 + 8, t.vectorSize, { cls: 'sub', anchor: 'start' }), { fx: 'fade', at: at.embed_needs + 0.12 });
	s += chip(left(t.sections, false), y2 + 4, t.sections, 'src', { fx: 'pop', at: at.retrieve_sections + 0.08 });
	s += chip(left('known_limit', true), y2 + 30, 'known_limit', 'ext', { fx: 'pop', at: at.judge_needs + 0.14 }, true);
	const needs: Pt[] = [
		[36, y3 + 6],
		[50, y3 - 2],
		[54, y3 + 12],
	];
	needs.forEach(([x, y], i) => (s += `<circle class="vec k-src" r="3.5" cx="${x}" cy="${y}"${cue({ fx: 'pop', at: at.group_new_needs + 0.04 + i * 0.04 })}/>`));
	s += `<ellipse class="theme-ring" cx="46" cy="${y3 + 5}" rx="21" ry="14"${cue({ fx: 'fade', at: at.group_new_needs + 0.16 })}/>`;
	s += onTop(text(74, y3 + 9, t.threeNeeds, { cls: 'sub', anchor: 'start' }), { fx: 'fade', at: at.group_new_needs + 0.18 });
	s += chip(left(t.requestTitle, false), y3 + 30, t.requestTitle, 'ext', { fx: 'pop', at: at.write_requests + 0.14 });
	const match = `CAD-57 · ${t.sameNeed}`;
	s += chip(128 + chipWidth(match, false) / 2, y3 + 4, match, 'ext', { fx: 'pop', at: at.match_to_backlog + 0.14 });
	s += chip(left(t.themeGantt, false), y4 + 4, t.themeGantt, 'step', { fx: 'pop', at: at.assign_to_themes + 0.08 });
	s += chip(24 + chipWidth(t.themeGantt, false) + 8 + chipWidth('FB-612', true) / 2, y4 + 4, 'FB-612', 'src', { fx: 'pop', at: at.save_themes + 0.08 }, true);
	return s;
}

// ─── Scene 3: prioritize (prioritize graph, and the plan code builds) ─────────────────────────────────
/** The steps: the eight nodes, and inside `rank_requests` the two rules that place the plan's lines
 * (api/app/prioritization/rules/capacity.py `cut_line`, rules/triage.py `triage`). */
const PRIORITIZE_AT: Record<string, number> = {
	load_requests: 1.2,
	select_evidence: 1.8,
	assess_impact: 2.4,
	score_rice: 3.2,
	propose_moscow: 3.8,
	rank_requests: 4.6,
	cut_line: 5.2,
	triage: 5.8,
	explain_ranks: 6.4,
	save_judgments: 7.2,
};

function prioritize(t: Words): string {
	const y = 140;
	const at = PRIORITIZE_AT;
	const ids = ['load_requests', 'select_evidence', 'assess_impact', 'score_rice', 'propose_moscow', 'rank_requests', 'explain_ranks', 'save_judgments'];
	const nodes: Node[] = ids.map((id, i) => ({ id, x: 62 + i * 87, y, low: i % 2 === 1, t: at[id], next: nextStep(at, id) }));
	const node = (id: string) => nodes.find((n) => n.id === id) as Node;
	const m: Pt = [410, 62];
	const mOut: Pt = [m[0], m[1] - 6];
	let s = header(24, 34, 'prioritize', t);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes, 0.2, 0.08);
	for (const id of ['assess_impact', 'propose_moscow', 'explain_ranks']) s += call(mOut, crown(node(id)), at[id]);
	s += `<circle class="sf-token k-step sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: tour(nodes.map((n) => ({ p: [n.x, n.y] as Pt, t: n.t }))) })}/>`;
	// One request's RICE (the method reference's worked example, computed by scoring.py): the model's judgment in
	// green, code's numbers neutral.
	s += g(text(24, 222, t.riceOne, { cls: 'hdr', anchor: 'start' }), '', { fx: 'fade', at: 0.5 });
	s += chip(24 + 52, 248, t.impactHigh, 'ext', { fx: 'pop', at: at.assess_impact + 0.14 }, false, 104);
	s += chip(24 + 104 + 10 + 42, 248, t.sizeM, 'ext', { fx: 'pop', at: at.assess_impact + 0.2 }, false, 84);
	s += g(text(24, 282, t.riceFormula, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: at.score_rice + 0.05 });
	s += g(text(24, 308, t.riceSum, { cls: 'lbl mono', anchor: 'start' }), '', { fx: 'fade', at: at.score_rice + 0.1 });
	s += g(text(24, 328, t.riceFacts, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: at.score_rice + 0.15 });
	s += chip(node('propose_moscow').x, 196, t.ceilingMust, 'ext', { fx: 'pop', at: at.propose_moscow + 0.14 });
	// The plan (the reference's examples): 3 sprints of 40 points; 20 % kept for bugs; MoSCoW fills the 96 points
	// left, eight requests of 13 points proposed Must: 4 Must, 1 Should, 2 Could, 1 Won't; the next sprint holds
	// the head of the plan that fits 32 points.
	const x0 = 290;
	const k = 3.4; // px per point
	const by = 262;
	s += g(text(x0, 222, t.plan, { cls: 'hdr', anchor: 'start' }), '', { fx: 'fade', at: 0.5 });
	s += g(text(x0, 244, t.features, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: at.rank_requests + 0.05 });
	'MMMMSCC'.split('').forEach((cat, i) => {
		const bx = x0 + i * 13 * k;
		s += `<rect class="bar" x="${r(bx)}" y="${by - 7}" width="${r(13 * k - 3)}" height="14" rx="3"${cue({ fx: 'grow', at: at.rank_requests + 0.06 + i * 0.03, dur: 0.25 })}/>`;
		s += g(text(bx + (13 * k - 3) / 2, by + 28, cat, { cls: 'sub mono', anchor: 'middle' }), '', { fx: 'fade', at: at.rank_requests + 0.1 + i * 0.03 });
	});
	const wx = x0 + 96 * k + 12; // Won't: outside the capacity
	s += `<rect class="bar" x="${r(wx)}" y="${by - 7}" width="${r(13 * k - 3)}" height="14" rx="3" opacity="0.3"${cue({ fx: 'grow', at: at.rank_requests + 0.3, dur: 0.25, to: 0.3 })}/>`;
	s += g(text(wx + (13 * k - 3) / 2, by + 28, 'W', { cls: 'sub mono', anchor: 'middle' }), '', { fx: 'fade', at: at.rank_requests + 0.32 });
	for (const [pts60, label] of [[57.6, '60 %'], [76.8, '80 %'], [96, '96']] as [number, string][]) {
		const mx = x0 + pts60 * k;
		s += g(`<line class="divider" x1="${r(mx)}" y1="${by - 12}" x2="${r(mx)}" y2="${by + 14}"/>` + text(mx, by + 42, label, { cls: 'sub mono', anchor: 'middle' }), '', {
			fx: 'fade',
			at: at.rank_requests + 0.2,
		});
	}
	const cx = x0 + 26 * k - 1.5; // after the two requests that fit: 26 of the 32 points, drawn in the gap between bars
	s += line([cx, by - 14], [cx, by + 46], 'edge local', { fx: 'draw', at: at.cut_line + 0.05, dur: 0.2 });
	s += g(text(cx, by + 58, t.nextSprint, { cls: 'sub', anchor: 'middle' }), '', { fx: 'fade', at: at.cut_line + 0.1 });
	s += `<rect class="hl k-step" x="${x0 - 2}" y="${by - 9}" width="${r(2 * 13 * k + 1)}" height="18" rx="4"${cue({ fx: 'fade', at: at.cut_line + 0.08, dur: 0.2, out: at.triage, breathe: true })}/>`;
	// Bugs: never in RICE; their own lane in the 24-point reserve, by severity.
	s += g(text(x0, 344, t.bugs, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: at.triage + 0.05 });
	['S1', 'S2', 'S2', 'S3'].forEach((sev, i) => (s += chip(x0 + 14 + i * 34, 366, sev, 'src', { fx: 'pop', at: at.triage + 0.08 + i * 0.04 }, true, 28)));
	// The rationale: the model's words, written from code's facts.
	[0, 1].forEach((i) => {
		s += `<path class="scribble" d="M470,${352 + i * 14} q12,-5 24,0 t24,0 t24,0 t24,0 t24,0 t24,0"${cue({ fx: 'draw', at: at.explain_ranks + 0.08 + i * 0.08, dur: 0.25 })} pathLength="1"/>`;
	});
	s += g(text(700, 392, t.rationale, { cls: 'sub model-t', anchor: 'end' }), '', { fx: 'fade', at: at.explain_ranks + 0.1 });
	return s;
}

// ─── Scene 4: a story (stories graph) ─────────────────────────────────────────────────────────────────
function story(t: Words): string {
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
	s += tile({ id: 'reject', x: 420, y: 262 }, 0.9);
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
	// The story card: drafted from the request's evidence, critiqued against INVEST, estimated.
	const cx0 = 26;
	const cy0 = 226;
	s += g(
		`<rect class="card" x="${cx0}" y="${cy0}" width="230" height="166" rx="10"/>` +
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
	// The evidence: the feedback the request rests on, ids set by code and never changed by the PO's edits.
	['FB-612', 'FB-640', 'FB-655'].forEach((id, i) => (s += chip(cx0 + 44 + i * 62, cy0 + 150, id, 'src', { fx: 'pop', at: 1.3 + i * 0.05 }, true, 56)));
	s += chip(cx0 + 196, cy0 + 24, t.points, 'ext', { fx: 'pop', at: 5.3 }, true, 48);
	// review: the graph stops on interrupt() and waits for the PO.
	s += g(text(420, 108, 'interrupt()', { cls: 'lbl mono po-t' }) + text(420, 124, t.waitsForPo, { cls: 'sub po-t' }), '', { fx: 'fade', at: 5.9 });
	// Her approval, then approve (code) keeps her words: the gate is marked by its own lit ring (`lit`).
	s += g(`<circle class="po-badge" cx="515" cy="124" r="11"/><path class="tick po" d="M509,124 l4,4 l8,-9"/>` + text(532, 128, t.approved, { cls: 'sub po-t', anchor: 'start' }), '', { fx: 'pop', at: 7.7 });
	// Only after approval: the work item in Plane, the Markdown export in storage.
	const plane: Pt = [566, 326];
	const silo: Pt = [680, 326];
	s += brick(plane[0], plane[1], 'ext', { w: 46, h: 30, label: 'Plane', sub: t.workItem, c: { fx: 'rise', at: 0.4 } });
	s += brick(silo[0], silo[1], 'src', { w: 34, h: 22, label: 'silo', sub: 'story.md', c: { fx: 'rise', at: 0.5 } });
	// The links start under the nodes' labels, so they never cross them.
	s += line([600, y + 36], [plane[0] + 10, plane[1] - 46], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += line([687, y + 50], [silo[0] + 2, silo[1] - 40], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += `<rect class="mini-card k-step sf-moving" x="-9" y="-6" width="18" height="12" rx="2"${cue({ fx: 'move', path: `604,160@8.6 ${plane[0] + 4},${plane[1] - 40}@9.0` })}/>`;
	s += `<g class="sf-brick k-ext"${cue({ fx: 'fade', at: 8.95, dur: 0.25, out: 9.0, breathe: true })}>${box(plane[0], plane[1], 46, 46, 30, 0, ' hl')}</g>`;
	s += dot([[688, 166], [silo[0], silo[1] - 30]], 9.6, 0.6, 'src');
	return s;
}

// ─── Scene 5: René (assistant graph) ──────────────────────────────────────────────────────────────────
/** The steps: prepare, agent, tools, agent, answer, check, answer again, check again. */
const ASSISTANT_AT = { prepare: 1.2, agent: 1.8, tools: 2.6, agent2: 3.2, answer: 4.0, check: 4.8, answer2: 5.4, check2: 6.2 };
/** René's default read tools and draft_story (api/app/assistant/tools/sets/v2.py). */
const TOOLS_V2 = ['get_items', 'list_items', 'count_items', 'search', 'get_method', 'get_activity', 'simulate_ranking', 'draft_story'];

function assistant(t: Words): string {
	const y = 128;
	const at = ASSISTANT_AT;
	const nodes = chain<Node>([
		{ id: 'prepare', x: 352, y, t: at.prepare },
		{ id: 'agent', x: 452, y, t: at.agent },
		{ id: 'tools', x: 552, y, t: at.tools, next: at.agent2 },
	]);
	const answer: Node = { id: 'answer', x: 452, y: 236, t: at.answer, next: at.check };
	const m: Pt = [452, 62];
	const mOut: Pt = [m[0], m[1] - 6];
	const pg: Pt = [664, 340];
	let s = header(696, 392, 'assistant', t, 'end');
	// The chat window and the PO's question.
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
		{ fx: 'pop', at: 0.6 },
	);
	s += dot([[262, 100], [340, y - 8]], 0.85, 0.3, 'step', 3);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes, 0.3, 0.1) + lit(nodes[1], at.agent2, at.answer); // the run comes back to agent
	s += line([452, y + ORB.step + 22], [452, answer.y - ORB.step], 'edge', { fx: 'fade', at: 0.6 }); // under agent's label
	s += `<path class="edge loop" d="M548,${y - 12} q-48,-34 -92,0"${cue({ fx: 'fade', at: 0.6 })}/>`;
	s += tile(answer, 0.6) + lit(answer, at.answer2, at.check2);
	// The tools; list_items is the one called here: the themes by trend, from René's database.
	TOOLS_V2.forEach((name, i) => {
		const ty = 70 + i * 24;
		s += chip(640, ty, name, 'step', { fx: 'fade', at: 0.5 + i * 0.05 }, true, 120);
		if (name === 'list_items')
			s += `<rect class="chip-hl" x="580" y="${ty - 10}" width="120" height="20" rx="10"${cue({ fx: 'fade', at: at.tools + 0.08, dur: 0.2, out: at.agent2, rest: 0.4 })}/>`;
	});
	s += line([566, y - 4], [580, 94], 'edge', { fx: 'fade', at: 0.6 });
	s += brick(pg[0], pg[1], 'src', { w: 40, h: 28, label: 'Postgres', at: 'left', c: { fx: 'rise', at: 0.6 } });
	const toDb: Pt[] = [[700, 94], [708, 100], [708, 290], [pg[0] + 10, pg[1] - 40]];
	s += dot(toDb, at.tools + 0.06, 0.12, 'src', 3) + dot([...toDb].reverse(), at.tools + 0.2, 0.12, 'src', 3);
	// The model picks the tool (agent), reads its result, then writes the answer; code checks it (check_answer).
	s += call(mOut, crown(nodes[1]), at.agent);
	s += call(mOut, crown(nodes[1]), at.agent2);
	for (const a of [at.answer, at.answer2])
		s += `<line class="beam" x1="${mOut[0]}" y1="${mOut[1]}" x2="452" y2="${crown(answer)[1]}"${cue({ fx: 'fade', at: a, dur: 0.2, out: a + 0.1 })}/>`;
	s += `<circle class="sf-token k-step sf-moving" r="5" cx="0" cy="0"${cue({
		fx: 'move',
		path: tour([
			{ p: [352, y], t: at.prepare },
			{ p: [452, y], t: at.agent },
			{ p: [552, y], t: at.tools },
			{ p: [452, y], t: at.agent2 },
			{ p: [452, answer.y], t: at.answer },
		]),
	})} data-stay="1"/>`;
	const check: Pt = [452, 300];
	const checkW = chipWidth('check_answer', true);
	s += line([452, answer.y + ORB.step + 22], [452, check[1] - 10], 'edge', { fx: 'fade', at: 0.6 }); // under answer's label
	s += chip(check[0], check[1], 'check_answer', 'step', { fx: 'fade', at: 0.6 }, true);
	for (const [a, next] of [[at.check, at.answer2], [at.check2, undefined]] as [number, number | undefined][])
		s += `<rect class="hl k-step" x="${r(check[0] - checkW / 2)}" y="${check[1] - 10}" width="${r(checkW)}" height="20" rx="10"${cue({ fx: 'fade', at: a + 0.05, dur: 0.2, out: next, breathe: true })}/>`;
	s += g(`<path class="tick code" d="M${r(check[0] + checkW / 2 + 8)},${check[1]} l4,4 l8,-9"/>` + text(check[0] + checkW / 2 + 24, check[1] + 4, t.idsChecked, { cls: 'sub', anchor: 'start' }), '', {
		fx: 'pop',
		at: at.check2 + 0.1,
	});
	s += g(text(check[0], check[1] + 30, t.fallbackNote, { cls: 'sub' }), '', { fx: 'fade', at: at.check2 + 0.15 });
	// The first answer cites a figure no tool returned: code refuses it, the PO's view resets, one retry.
	const bubble = (inner: string) =>
		`<rect class="bubble a" x="36" y="148" width="234" height="96" rx="14"/>` +
		text(50, 174, t.answer, { cls: 'bubble-t', anchor: 'start' }) +
		`<line class="txt" x1="50" y1="190" x2="240" y2="190"/><line class="txt" x1="50" y1="204" x2="196" y2="204"/>` +
		inner;
	s += dot([[452, answer.y - 8], [270, 196]], at.answer + 0.04, 0.12, 'step', 3);
	s += g(bubble(chip(78, 226, t.wrongFigure, 'ext', undefined, true, 50)), 'sf-answer', { fx: 'pop', at: at.answer + 0.15, out: at.answer2 });
	s += g(`<line class="strike" x1="50" y1="226" x2="106" y2="226"/>`, '', { fx: 'fade', at: at.check + 0.1, out: at.answer2 });
	s += dot([[452, answer.y - 8], [270, 196]], at.answer2 + 0.04, 0.12, 'step', 3);
	s += g(
		bubble(['FB-612', 'FB-640', 'FB-655'].map((id, i) => chip(80 + i * 62, 226, id, 'src', undefined, true, 56)).join('')),
		'sf-answer',
		{ fx: 'pop', at: at.answer2 + 0.15 },
	);
	return s;
}

// ─── Scene 6: a change (changes graph) ────────────────────────────────────────────────────────────────
/** The steps: René's proposal (a write tool of the organising skill), the changes graph's three nodes, then the
 * analysis reset and the PO's undo. */
const CHANGES_AT = { propose_merge: 1.2, load_proposal: 1.8, await_decision: 2.4, apply_decision: 3.2, reset: 4.0, undo: 4.8 };

function changes(t: Words): string {
	const y = 100;
	const at = CHANGES_AT;
	const nodes = chain<Node>([
		{ id: 'load_proposal', x: 360, y, t: at.load_proposal },
		{ id: 'await_decision', x: 470, y, kind: 'po', t: at.await_decision },
		{ id: 'apply_decision', x: 580, y, t: at.apply_decision, next: at.reset },
	]);
	let s = header(696, 34, 'changes', t, 'end');
	// The chat: the PO started the organising skill; René proposes one change, on a card.
	s += g(
		`<rect class="chat" x="22" y="30" width="262" height="342" rx="12"/>` +
			`<line class="hair" x1="22" y1="62" x2="284" y2="62"/>` +
			`<circle class="ai-dot" cx="42" cy="46" r="5"/>` +
			text(54, 51, 'René', { cls: 'lbl', anchor: 'start' }),
		'',
		{ fx: 'fade', at: 0.1 },
	);
	s += g(`<rect class="bubble q" x="168" y="80" width="102" height="30" rx="15"/>` + text(258, 100, '/organiser', { cls: 'bubble-t mono', anchor: 'end' }), '', { fx: 'pop', at: 0.5 });
	const card = `x="36" y="128" width="234" height="104" rx="12"`;
	s += g(
		`<rect class="chip" ${card}/>` +
			text(50, 154, t.mergeTitle, { cls: 'bubble-t', anchor: 'start' }) +
			text(50, 172, 'propose_merge', { cls: 'sub mono', anchor: 'start' }),
		'sf-chip k-ext',
		{ fx: 'pop', at: at.propose_merge + 0.05 },
	);
	s += `<rect class="hl k-ext" ${card}${cue({ fx: 'fade', at: at.propose_merge + 0.1, dur: 0.2, out: at.load_proposal, breathe: true })}/>`;
	s += chip(88, 208, t.apply, 'src', { fx: 'fade', at: at.load_proposal + 0.1 }, false, 80);
	s += chip(176, 208, t.ignore, 'src', { fx: 'fade', at: at.load_proposal + 0.12 }, false, 80);
	s += `<rect class="hl k-po" x="48" y="198" width="80" height="20" rx="10"${cue({ fx: 'pop', at: at.await_decision + 0.35 })}/>`; // she applies
	s += dot([[270, 180], [nodes[0].x - 14, y + 4]], at.propose_merge + 0.12, 0.15, 'ext', 3);
	// The graph: interrupt() at await_decision; only her decision resumes it.
	s += rail(nodes, 0.2, 0.08);
	s += g(text(470, 62, 'interrupt()', { cls: 'lbl mono po-t' }), '', { fx: 'fade', at: at.await_decision + 0.05 });
	s += `<circle class="sf-token k-step sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: tour(nodes.map((n) => ({ p: [n.x, n.y] as Pt, t: n.t }))) })} data-stay="1"/>`;
	// The requests: REQ-57 is merged into REQ-41; REQ-63 is René's alone, so a reset clears it.
	const cy0 = 214;
	s += g(text(310, 200, t.requests, { cls: 'hdr', anchor: 'start' }), '', { fx: 'fade', at: 0.5 });
	const req = (x: number, key: string) => `<rect class="card" x="${x}" y="${cy0}" width="110" height="54" rx="8"/>` + text(x + 12, cy0 + 20, key, { cls: 'lbl mono', anchor: 'start' });
	const slot = (x: number, j: number): Pt => [x + 18 + j * 14, cy0 + 38];
	const needDots = (x: number, n: number) =>
		Array.from({ length: n }, (_, j) => `<circle class="vec k-src" r="3.5" cx="${r(slot(x, j)[0])}" cy="${slot(x, j)[1]}"/>`).join('');
	const [a41, a57, a63] = [310, 440, 570];
	const stays = (until: number) => cue({ fx: 'move', path: `0,0@0.5 0,0@${until}` }); // shown, then gone at `until`
	s += g(req(a41, 'REQ-41') + needDots(a41, 3), '', { fx: 'fade', at: 0.5 });
	s += `<g class="sf-moving"${stays(at.apply_decision + 0.35)}>${req(a57, 'REQ-57')}</g>`;
	s += `<g class="sf-moving"${stays(at.reset + 0.15)}>${req(a63, 'REQ-63')}${needDots(a63, 2)}</g>`;
	// The undo brings REQ-57 back with its id: its card, drawn under the needs that come back into it.
	s += g(req(a57, 'REQ-57'), '', { fx: 'pop', at: at.undo + 0.06 });
	// REQ-57's two needs: into REQ-41 on apply, back on undo (the inverse, no model).
	[0, 1].forEach((j) => {
		const [hx, hy] = slot(a57, j);
		const [kx, ky] = slot(a41, 3 + j);
		const path = `${r(hx)},${hy}@0.5 ${r(hx)},${hy}@${at.apply_decision + 0.08} ${r(kx)},${ky}@${at.apply_decision + 0.28} ${r(kx)},${ky}@${at.undo + 0.12} ${r(hx)},${hy}@${at.undo + 0.32}`;
		s += `<circle class="vec k-src sf-moving" r="3.5" cx="0" cy="0"${cue({ fx: 'move', path })} data-stay="1"/>`;
		s += `<circle class="vec k-src sf-still-only" r="3.5" cx="${r(hx)}" cy="${hy}"/>`;
	});
	s += g(text(a41 + 55, cy0 + 74, t.kept, { cls: 'sub po-t' }), '', { fx: 'pop', at: at.apply_decision + 0.4 });
	s += g(text(310, 322, t.logged, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: at.apply_decision + 0.42 });
	// The reset clears what René derived and keeps what the PO shaped.
	const resetW = chipWidth(t.resetLabel, false);
	const resetX = Math.min(a63 + 55, 700 - resetW / 2); // the longer French label stays inside the frame
	s += chip(resetX, 300, t.resetLabel, 'src', { fx: 'pop', at: at.reset + 0.05 });
	s += `<rect class="hl k-step" x="${r(resetX - resetW / 2)}" y="290" width="${r(resetW)}" height="20" rx="10"${cue({ fx: 'fade', at: at.reset + 0.08, dur: 0.2, out: at.undo, breathe: true })}/>`;
	// The undo: an entry of its own in the log.
	const undoW = chipWidth(t.undoLabel, false);
	s += chip(310 + undoW / 2, 352, t.undoLabel, 'src', { fx: 'pop', at: at.undo + 0.04 });
	s += `<rect class="hl k-step" x="310" y="342" width="${r(undoW)}" height="20" rx="10"${cue({ fx: 'fade', at: at.undo + 0.08, dur: 0.2, breathe: true })}/>`;
	return s;
}

/** The chapters, in order; a page shows one with `<SystemFilm chapter="…" />`. */
export const CHAPTERS = ['stack', 'analyze', 'prioritize', 'story', 'assistant', 'changes'] as const;
export type ChapterKey = (typeof CHAPTERS)[number];
const DRAW = [stack, analyze, prioritize, story, assistant, changes];

/** Steps of a chapter in authored order, from its table of moments and the kind of each. */
const steps = (at: Record<string, number>, kinds: Record<string, Kind>): [number, Kind][] =>
	Object.entries(at)
		.sort((a, b) => a[1] - b[1])
		.map(([id, a]) => [a, kinds[id] ?? 'step']);

/**
 * When each step fires on the authored clock, and what fires (the colour of its name in the subtitle: indigo
 * for a node of our code, green when the step calls the model or is the model, amber for the PO, grey for plain
 * infrastructure). In order, one entry per step of the chapter's `steps` in ./text.ts.
 */
const STEPS: [number, Kind][][] = [
	// stack: the request's way in, then each service copilot-api uses, then the models
	steps(STACK_AT, { traefik: 'src', authelia: 'src', pg: 'src', silo: 'src', mail: 'ext', plane: 'ext', server: 'ext', embed: 'ext', cloud: 'ext' }),
	// analyze: the model reads, judges, writes and matches; the embedding model runs on the model server
	steps(ANALYZE_AT, { read_feedback: 'ext', embed_needs: 'ext', judge_needs: 'ext', write_requests: 'ext', match_to_backlog: 'ext' }),
	// prioritize
	steps(PRIORITIZE_AT, { assess_impact: 'ext', propose_moscow: 'ext', explain_ranks: 'ext' }),
	// story: review belongs to the PO; approve is code, after her decision
	[[1.2, 'step'], [1.8, 'ext'], [2.8, 'ext'], [3.6, 'ext'], [4.9, 'ext'], [5.9, 'po'], [7.7, 'step'], [8.6, 'step'], [9.5, 'step']],
	// assistant: prepare, agent, tools, agent again, answer, check_answer, answer again, check_answer again
	steps(ASSISTANT_AT, { agent: 'ext', agent2: 'ext', answer: 'ext', answer2: 'ext' }),
	// changes: René proposes (the model's tool call); the PO decides at await_decision
	steps(CHANGES_AT, { propose_merge: 'ext', await_decision: 'po' }),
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

// ─── Helpers of the chapter scenes (v2) ───────────────────────────────────────────────────────────────
// Added for the six chapters above; the shared primitives before them keep their behaviour.

/** A chip's width, as `chip` sizes it when no width is given. */
function chipWidth(label: string, mono = false): number {
	return Math.max(30, label.length * (mono ? 6.4 : 6.6) + 16);
}

/** The authored moment of the step after `id` in a chapter's table of moments, if any. */
function nextStep(at: Record<string, number>, id: string): number | undefined {
	const a = at[id];
	if (a === undefined) return undefined;
	const later = Object.values(at).filter((v) => v > a);
	return later.length ? Math.min(...later) : undefined;
}

/** A run token's path through `points` (nodes and corners, in order), for a `move` cue: it stops at the points
 * that carry a time `t` (a step's anchor) and passes the others during the move into the next stop, timed by
 * distance along the way, so it never reaches a node before the dwell it leaves is over. */
function tour(points: { p: Pt; t?: number }[], hop = 0.3): string {
	const stops = points.map((q, i) => (q.t === undefined ? -1 : i)).filter((i) => i >= 0);
	const out: string[] = [];
	const at = (p: Pt, t: number) => out.push(`${r(p[0])},${r(p[1])}@${Math.round(t * 100) / 100}`);
	stops.forEach((i, k) => {
		const here = points[i].t as number;
		at(points[i].p, here);
		const j = stops[k + 1];
		if (j === undefined) return;
		const arrive = points[j].t as number;
		const leave = Math.max(here, arrive - hop);
		at(points[i].p, leave);
		const way = points.slice(i, j + 1).map((q) => q.p);
		const lens = way.slice(1).map((p, n) => Math.hypot(p[0] - way[n][0], p[1] - way[n][1]));
		const total = lens.reduce((a, b) => a + b, 0) || 1;
		let run = 0;
		for (let n = 1; n < way.length - 1; n++) {
			run += lens[n - 1];
			at(way[n], leave + (run / total) * (arrive - leave));
		}
	});
	return out.join(' ');
}
