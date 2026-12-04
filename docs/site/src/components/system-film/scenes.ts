// The system film's six scenes, drawn at build time as one inline SVG string (no client code for drawing).
//
// Keep it TRUE to the code. Every name below is a real one; when the stack or a graph changes, edit this file:
// - scene 0, the stack: services of docker-compose.yml (Traefik, postgres, silo, mailpit, plane-* , copilot-*);
// - scene 1, ingest: `add_node` names in api/app/graphs/ingest.py (FETCHES and the chain after them);
// - scene 2, analyze: api/app/graphs/analyze.py; scene 3, prioritize: api/app/graphs/prioritize.py;
// - scene 4, stories: api/app/graphs/stories.py (`review` holds the `interrupt()`);
// - scene 5, assistant: api/app/graphs/assistant.py and the six tools of assistant_tools.py (TOOLS).
// Words (labels, captions, transcript) are in ./text.ts, English and French.
//
// Drawing: isometric bricks in thin outline, coloured by the diagram classes (src grey, step indigo, po amber,
// ext green) through the --dg-* custom properties, so the site's light/dark switch restyles them live.
// Motion is declared, not coded here: an element carries data-fx (rise, fade, pop, grow, draw, move, pulse),
// data-at (seconds into its chapter) and optional data-dur, data-out, data-rest, data-to, data-path. The player
// (./player.ts) turns these into Web Animations. Without motion (reduced motion, or no script) the markup itself
// is the chapter's final frame: moving dots and transient beams are hidden then.
//
// Timing: each scene is written on a quick authored clock. STEPS below gives, per chapter, the authored moment
// each step fires (a node is reached, a brick rises) and what kind of thing fires; the step's words are in
// ./text.ts. ./timing.ts turns the step texts into the real clock (each step stays its reading time, then the
// motion moves on) and every authored time in the scene is mapped onto it after drawing.

import type { Words } from './text';
import { DUR_CAP, FX_DUR, clock, readTime } from './timing';

type Kind = 'src' | 'step' | 'po' | 'ext';
type Pt = [number, number];
interface Cue {
	fx: 'rise' | 'fade' | 'pop' | 'grow' | 'draw' | 'move' | 'pulse';
	at?: number;
	dur?: number;
	out?: number;
	rest?: number;
	to?: number;
	n?: number;
	path?: string;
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
		built = Math.max(built, ...[...c.path.matchAll(/@([\d.]+)/g)].map((m) => Number(m[1]) + 0.15));
	} else {
		const dur = c.dur ?? FX_DUR[c.fx] ?? 0.5;
		attrs.push(`data-at="${r(at)}"`, `data-dur="${r(dur)}"`);
		built = Math.max(built, at + dur);
		if (c.out !== undefined) {
			attrs.push(`data-out="${r(c.out)}"`);
			built = Math.max(built, c.out + 0.35);
		}
	}
	for (const key of ['rest', 'to', 'n'] as const) {
		if (c[key] !== undefined) attrs.push(`data-${key}="${r(c[key] as number)}"`);
	}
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

/** A graph node: a flat tile with its code name, and a highlight that lights when the run reaches it. */
interface Node {
	id: string;
	x: number;
	y: number;
	kind?: Kind;
	low?: boolean; // label one line lower, so neighbours never overlap
	above?: boolean;
	t?: number; // when the run reaches it
	next?: number; // when the run leaves it (highlight dims)
}
function tile(n: Node, appear: number): string {
	const kind = n.kind ?? 'step';
	const big = kind === 'po';
	const w = big ? 30 : 24;
	const h = big ? 14 : 6;
	const ly = n.above ? n.y - h - 18 : n.y + w / 2 + (n.low ? 30 : 16);
	let body = box(n.x, n.y, w, w, h);
	onTop(text(n.x, ly, n.id, { cls: 'lbl mono node' }), { fx: 'rise', at: appear });
	if (n.t !== undefined) {
		const [a, b, c2, d2] = footprint(n.x, n.y, w, w, h);
		body += `<polygon class="hl" points="${pts([a, b, c2, d2])}"${cue({ fx: 'fade', at: n.t, dur: 0.25, out: n.next, rest: 0.35 })}/>`;
	}
	return g(body, `sf-tile k-${kind}`, { fx: 'rise', at: appear });
}

/** A run token moving from node to node: arrives at each node's `t`, leaves `hop` seconds before the next. */
function token(nodes: { x: number; y: number; t: number }[], kind: Kind = 'step', hop = 0.3, lift = 10): string {
	const path: string[] = [];
	nodes.forEach((n, i) => {
		path.push(`${r(n.x)},${r(n.y - lift)}@${r(n.t)}`);
		const next = nodes[i + 1];
		if (next) path.push(`${r(n.x)},${r(n.y - lift)}@${r(next.t - hop)}`);
	});
	return `<circle class="sf-token k-${kind} sf-moving" r="5" cx="0" cy="0"${cue({ fx: 'move', path: path.join(' ') })}/>`;
}

/** A dot travelling along points, evenly in time from `at` over `dur`. */
function dot(points: Pt[], at: number, dur: number, kind: Kind = 'src', rad = 3.5): string {
	const step = dur / (points.length - 1);
	const path = points.map(([x, y], i) => `${r(x)},${r(y)}@${r(at + i * step)}`).join(' ');
	return `<circle class="sf-dot k-${kind} sf-moving" r="${rad}" cx="0" cy="0"${cue({ fx: 'move', path })}/>`;
}

const line = (a: Pt, b: Pt, cls = 'edge', c?: Cue) =>
	`<line class="${cls}" x1="${r(a[0])}" y1="${r(a[1])}" x2="${r(b[0])}" y2="${r(b[1])}"${c?.fx === 'draw' ? ' pathLength="1"' : ''}${cue(c)}/>`;
const poly = (list: Pt[], cls = 'edge', c?: Cue) =>
	`<polyline class="${cls}" points="${pts(list)}"${c?.fx === 'draw' ? ' pathLength="1"' : ''}${cue(c)}/>`;

/** A model call: a dashed green beam from the model brick to a node, and a dot going there and back. */
function call(from: Pt, to: Pt, at: number, len = 1.1): string {
	return (
		line(from, to, 'beam', { fx: 'fade', at, dur: 0.2, out: at + len }) +
		dot([to, from, to], at + 0.05, len - 0.1, 'ext', 3)
	);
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
function header(x: number, y: number, graph: string, t: Words, anchor: 'start' | 'end' = 'start'): string {
	const name = `<tspan class="mono">${esc(graph)}</tspan>`;
	const words = t.graphFirst ? `${esc(t.graphWord)} ${name}` : `${name} ${esc(t.graphWord)}`;
	return `<text x="${x}" y="${y}" class="hdr" text-anchor="${anchor}">${words}</text>`;
}

/** The model brick shared by the graph scenes: whichever provider is active (the Stack chapter shows which). */
const model = (x: number, y: number, t: Words, at = 0.3) =>
	brick(x, y, 'ext', { w: 36, h: 24, label: 'LLM', sub: t.activeModel, at: 'right', c: { fx: 'rise', at } });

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
	// The Docker stack.
	s += g(`<rect class="zone" x="8" y="10" width="510" height="374" rx="12"/><polygon class="plate" points="${pts(plate)}"/>`, '', {
		fx: 'fade',
		at: 0,
		dur: 0.6,
	});
	s += onTop(dockerMark(22, 19, 17) + text(46, 33, t.dockerStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: 0, dur: 0.6 });
	// Traefik: the only HTTP entry; routes to the services that have a UI or an API (drawn on the ground).
	s += line([traefik[0], 398], [traefik[0], traefik[1] + 20], 'edge', { fx: 'draw', at: 0.6, dur: 0.5 });
	s += onTop(text(traefik[0] - 8, 396, 'HTTP', { cls: 'sub', anchor: 'end' }), { fx: 'fade', at: 0.6 });
	for (const to of [web, api, plane, mail]) s += line(traefik, to, 'edge route', { fx: 'draw', at: 3.4, dur: 0.7 });
	s += brick(silo[0], silo[1], 'src', { w: 36, h: 24, label: 'silo', sub: t.s3, c: { fx: 'rise', at: 1.2 } });
	s += brick(pg[0], pg[1], 'src', { w: 36, h: 32, label: 'Postgres', sub: '+ pgvector', c: { fx: 'rise', at: 1.5 } });
	s += brick(mail[0], mail[1], 'ext', { w: 36, h: 20, label: 'Mailpit', sub: t.mail, c: { fx: 'rise', at: 1.8 } });
	s += brick(plane[0], plane[1], 'ext', { w: 42, h: 36, layers: 3, label: 'Plane', sub: t.planeServices, c: { fx: 'rise', at: 2.1 } });
	s += brick(api[0], api[1], 'step', { w: 40, h: 36, label: 'copilot-api', sub: t.apiSub, mono: true, c: { fx: 'rise', at: 2.4 } });
	// fastembed: the embeddings are computed inside copilot-api, never by a cloud API.
	s += g(box(api[0], api[1], 15, 15, 10, 36), 'sf-brick k-step', { fx: 'pop', at: 4.4 });
	s += brick(web[0], web[1], 'step', { w: 36, h: 24, label: 'copilot-web', sub: 'Next.js', mono: true, c: { fx: 'rise', at: 2.7 } });
	s += brick(traefik[0], traefik[1], 'src', { w: 44, h: 12, label: 'Traefik', sub: t.singleEntry, at: 'right', c: { fx: 'rise', at: 0.3 } });

	// The AI stack: a server we run (LM Studio on the Mac mini today) holding a swappable open-weight model,
	// and, apart, the cloud API, locked until pseudonymization.
	const ax = 621;
	const server: Pt = [ax, 122];
	const cloud: Pt = [ax - 26, 296];
	s += g(`<rect class="zone" x="530" y="10" width="182" height="374" rx="12"/>`, '', { fx: 'fade', at: 4.8 });
	s += onTop(g(chipGlyph(546, 21), 'k-ext') + text(570, 33, t.aiStack, { cls: 'hdr strong', anchor: 'start' }), { fx: 'fade', at: 4.8 });
	s += brick(server[0], server[1], 'ext', { w: 50, h: 40, c: { fx: 'rise', at: 5.0 } });
	s += onTop(
		text(ax, 166, 'LM Studio · Mac mini', { cls: 'lbl' }) +
			text(ax, 181, t.today, { cls: 'sub' }),
		{ fx: 'fade', at: 5.2 },
	);
	s += onTop(t.anyServer.map((l, i) => text(ax, 198 + i * 13, l, { cls: 'sub note' })).join(''), { fx: 'fade', at: 6.0 });
	// The model is a cartridge in the server: Gemma today, an open-weight Mistral just as well.
	const slot: Pt = [ax, server[1] - 14];
	s += modelChip(slot, 'Gemma', { fx: 'pop', at: 5.5, out: 7.2 });
	s += modelChip(slot, 'Mistral', { fx: 'pop', at: 7.5, out: 9.0 });
	s += modelChip(slot, 'Gemma', { fx: 'pop', at: 9.3 });
	// The network, from copilot-api to the server; a dashed stub to the locked cloud API.
	const link: Pt[] = [
		[api[0] + 34, api[1] + 4],
		[524, api[1] + 4],
		[524, server[1] + 6],
		[server[0] - 44, server[1] + 6],
	];
	s += poly(link, 'net', { fx: 'fade', at: 5.4 });
	s += onTop(text(440, api[1] - 2, t.network, { cls: 'sub' }), { fx: 'fade', at: 5.4 });
	s += dot(link, 5.8, 1.0, 'ext', 3) + dot([...link].reverse(), 6.9, 1.0, 'ext', 3);
	s += g(`<line class="divider" x1="544" y1="243" x2="698" y2="243"/>`, '', { fx: 'fade', at: 7.9 });
	s += poly([[524, api[1] + 4], [524, cloud[1] - 6], [cloud[0] - 22, cloud[1] - 6]], 'net faint', { fx: 'fade', at: 8.0 });
	s += brick(cloud[0], cloud[1], 'ext', { w: 26, h: 16, cls: 'dim', c: { fx: 'rise', at: 8.0 } });
	s += padlock(cloud[0] + 46, cloud[1] - 14, { fx: 'pop', at: 8.5 });
	s += onTop(
		text(ax, 334, t.cloudApi, { cls: 'lbl small' }) +
			t.cloudLocked.map((l, i) => text(ax, 349 + i * 13, l, { cls: 'sub' })).join(''),
		{ fx: 'fade', at: 8.3 },
	);
	return s;
}

// ─── Scene 2: the inputs (ingest graph) ───────────────────────────────────────────────────────────────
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
	const nodes: Node[] = [
		{ id: 'normalize', x: 345, y: 190 },
		{ id: 'dedupe', x: 420, y: 190, above: true },
		{ id: 'upsert', x: 495, y: 190 },
		{ id: 'attribute_relayed', x: 575, y: 190, above: true },
		{ id: 'archive_raw', x: 660, y: 190 },
	];
	const pg: Pt = [495, 318];
	const silo: Pt = [660, 318];
	let s = header(696, 34, 'ingest', t, 'end') + text(696, 52, t.noModel, { cls: 'sub', anchor: 'end' });
	channels.forEach(([label, sub], i) => {
		s += brick(58, ys[i], 'src', { w: 30, h: 18, label, sub, c: { fx: 'rise', at: 0.2 + i * 0.15 } });
		s += line([84, ys[i] - 4], [fx - 14, ys[i]], 'edge', { fx: 'draw', at: 0.8, dur: 0.4 });
		s += poly([[fx + 12, ys[i]], [300, 190], [nodes[0].x - 12, 190]], 'edge', { fx: 'draw', at: 1.0, dur: 0.5 });
		s += tile({ id: fetches[i], x: fx, y: ys[i] }, 0.5 + i * 0.1);
	});
	s += rail(nodes, 1.0, 0.1);
	s += line([pg[0], 196], [pg[0], pg[1] - 50], 'edge arrow', { fx: 'draw', at: 1.6, dur: 0.4 });
	s += line([silo[0], 196], [silo[0], silo[1] - 46], 'edge arrow', { fx: 'draw', at: 1.6, dur: 0.4 });
	s += brick(pg[0], pg[1], 'src', { h: 34, label: 'Postgres', sub: t.feedbackTable, c: { fx: 'rise', at: 1.3 } });
	s += brick(silo[0], silo[1], 'src', { w: 40, h: 24, label: 'silo', sub: t.rawArchive, c: { fx: 'rise', at: 1.4 } });
	// Feedback items, channel by channel: fetched in parallel, then one chain. One duplicate stops at dedupe.
	const via = (i: number): Pt[] => [
		[70, ys[i] - 8],
		[fx, ys[i] - 8],
		[300, 182],
		[345, 182],
		[420, 182],
		[495, 182],
		[pg[0], pg[1] - 36],
	];
	for (let wave = 0; wave < 3; wave++)
		for (let i = 0; i < 4; i++) {
			const at = 2.0 + wave * 1.4 + i * 0.32;
			if (wave === 1 && i === 2) s += dot(via(i).slice(0, 5), at, 1.5, 'src') + `<circle class="sf-drop sf-moving" cx="420" cy="182" r="7"${cue({ fx: 'pulse', at: at + 1.45, dur: 0.6, n: 1 })}/>`;
			else s += dot(via(i), at, 2.0, 'src');
		}
	s += dot([[660, 182], [silo[0], silo[1] - 30]], 6.6, 0.6, 'src') + dot([[660, 182], [silo[0], silo[1] - 30]], 7.2, 0.6, 'src');
	// The run reaches the chain's nodes as the first items arrive.
	nodes.forEach((n, i) => {
		const [a, b, c2, d2] = footprint(n.x, n.y, 24, 24, 6);
		s += `<polygon class="hl k-step" points="${pts([a, b, c2, d2])}"${cue({ fx: 'fade', at: 2.8 + i * 0.35, dur: 0.3, to: 0.6 })}/>`;
	});
	return s;
}

// ─── Scene 3: Understand (analyze graph) ──────────────────────────────────────────────────────────────
function understand(t: Words): string {
	const y1 = 172;
	const y2 = 316;
	const nodes = chain<Node>([
		{ id: 'load_unprocessed', x: 58, y: y1, t: 1.5 },
		{ id: 'extract', x: 152, y: y1, low: true, t: 2.1 },
		{ id: 'embed', x: 246, y: y1, t: 3.4 },
		{ id: 'assign_to_themes', x: 340, y: y1, low: true, t: 4.3 },
		{ id: 'cluster', x: 434, y: y1, t: 4.9 },
		{ id: 'name_themes', x: 528, y: y1, low: true, t: 6.0 },
		{ id: 'save_themes', x: 622, y: y1, t: 7.2 },
		{ id: 'gather_requests', x: 340, y: y2, t: 7.9 },
		{ id: 'match_backlog', x: 455, y: y2, low: true, t: 8.5 },
		{ id: 'write_requests', x: 565, y: y2, t: 9.4 },
		{ id: 'save_requests', x: 664, y: y2, low: true, t: 10.3 },
	]);
	const m: Pt = [246, 66];
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	let s = header(24, 34, 'analyze', t);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes.slice(0, 7), 0.2, 0.08);
	s += poly([[622, y1], [690, y1 + 40], [690, 252], [340, 252], [340, y2]], 'edge', { fx: 'fade', at: 0.9 });
	s += rail(nodes.slice(7), 0.8, 0.08);
	// embed: in-process, never a cloud API (hard rule 12).
	const fe: Pt = [246, 262];
	s += line([fe[0], y1 + 8], [fe[0], fe[1] - 30], 'edge local', { fx: 'fade', at: 1.0 });
	s += brick(fe[0], fe[1], 'step', { w: 22, h: 16, label: 'fastembed', sub: t.inProcess, mono: true, c: { fx: 'rise', at: 1.0 } });
	s += `<g class="sf-brick k-step"${cue({ fx: 'pulse', at: 3.4, dur: 0.9, n: 2 })}>${box(fe[0], fe[1], 22, 22, 16, 0, ' hl')}</g>`;
	// Model calls: extract, name_themes, match_backlog, write_requests.
	for (const id of ['extract', 'name_themes', 'match_backlog', 'write_requests']) {
		const n = at(id);
		s += call(mOut, [n.x, n.y - 8], n.t as number, id === 'extract' ? 1.2 : 0.9);
	}
	s += token(nodes as { x: number; y: number; t: number }[]);
	// Themes: vectors scatter at embed, code groups them at cluster, the model names them, code finds the trend.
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
			const path = `${r(start[0])},${r(start[1])}@${r(3.6 + (gi * 5 + k) * 0.04)} ${r(start[0])},${r(start[1])}@4.9 ${r(end[0])},${r(end[1])}@5.6`;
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
	s += `<ellipse class="theme-ring rising glow" cx="${rg[0]}" cy="${rg[1]}" rx="27" ry="19"${cue({ fx: 'pulse', at: 7.4, dur: 2.4, n: 3 })}/>`;
	return s;
}

// ─── Scene 4: Prioritize (prioritize graph) ───────────────────────────────────────────────────────────
function prioritize(t: Words): string {
	const y = 166;
	const nodes = chain<Node>([
		{ id: 'collect_candidates', x: 62, y, t: 1.3 },
		{ id: 'select_evidence', x: 149, y, low: true, t: 1.9 },
		{ id: 'llm_assess', x: 236, y, t: 2.5 },
		{ id: 'score', x: 323, y, low: true, t: 3.7, kind: 'src' },
		{ id: 'propose_moscow', x: 410, y, t: 4.6 },
		{ id: 'moscow', x: 497, y, low: true, t: 5.6, kind: 'src' },
		{ id: 'explain', x: 584, y, t: 6.5 },
		{ id: 'save_scores', x: 671, y, low: true, t: 7.9 },
	]);
	const m: Pt = [410, 66];
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	let s = header(24, 34, 'prioritize', t);
	s += model(m[0], m[1], t, 0.3);
	s += rail(nodes, 0.2, 0.08);
	for (const id of ['llm_assess', 'propose_moscow', 'explain']) {
		const n = at(id);
		s += call(mOut, [n.x, n.y - 8], n.t as number, 1.0);
	}
	s += token(nodes as { x: number; y: number; t: number }[]);
	// What the model returns (green): judgments and words, never a number it computed.
	s += chip(236, 236, t.impactLevel, 'ext', { fx: 'pop', at: 3.2 });
	s += chip(236, 262, t.tshirt, 'ext', { fx: 'pop', at: 3.35 });
	s += chip(410, 236, t.ceiling, 'ext', { fx: 'pop', at: 5.2 });
	// The calculator: code computes RICE and applies the MoSCoW capacity rule (hard rule 1).
	const calc: Pt = [323, 330];
	s += poly([[323, y + 34], [calc[0], calc[1] - 50]], 'edge', { fx: 'fade', at: 0.6 });
	s += poly([[497, y + 34], [497, 296], [calc[0] + 38, 316]], 'edge', { fx: 'fade', at: 0.6 });
	s += brick(calc[0], calc[1], 'src', { w: 40, h: 26, label: 'scoring.py', sub: t.codeComputes, mono: true, at: 'left', c: { fx: 'rise', at: 0.5 } });
	s += `<g class="sf-brick k-src"${cue({ fx: 'pulse', at: 3.7, dur: 0.8, n: 2 })}>${box(calc[0], calc[1], 40, 40, 26, 0, ' hl')}</g>`;
	s += `<g class="sf-brick k-src"${cue({ fx: 'pulse', at: 5.6, dur: 0.8, n: 2 })}>${box(calc[0], calc[1], 40, 40, 26, 0, ' hl')}</g>`;
	s += text(calc[0], calc[1] + 42, 'R × I × C ÷ E', { cls: 'sub mono' });
	// The ranking: numbers by code (neutral), MoSCoW by code from the model's ceilings, rationale by the model.
	const rows = [
		{ score: '42.0', tag: 'M', w: 96 },
		{ score: '18.5', tag: 'S', w: 50 },
		{ score: '6.2', tag: 'C', w: 20 },
	];
	s += g(text(528, 238, t.ranking, { cls: 'hdr', anchor: 'start' }), '', { fx: 'fade', at: 3.9 });
	rows.forEach((row, i) => {
		const ry = 260 + i * 42;
		s += text(528, ry + 4, String(i + 1), { cls: 'sub mono', anchor: 'start' });
		s += `<rect class="bar" x="542" y="${ry - 6}" width="${row.w}" height="12" rx="3"${cue({ fx: 'grow', at: 4.0 + i * 0.15, dur: 0.6 })}/>`;
		s += g(text(542 + row.w + 6, ry + 4, row.score, { cls: 'sub mono', anchor: 'start' }), '', { fx: 'fade', at: 4.4 + i * 0.15 });
		s += chip(686, ry, row.tag, 'src', { fx: 'pop', at: 6.0 + i * 0.15 }, true, 24);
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
		{ id: 'approve', x: 515, y, low: true, t: 8.0 },
		{ id: 'push_to_plane', x: 604, y, t: 8.6 },
		{ id: 'export', x: 688, y, low: true, t: 9.5 },
	]);
	const revise: Node = { id: 'revise', x: 180, y: 112, above: true, t: 3.6, next: 4.1 };
	const m: Pt = [322, 62];
	const mOut: Pt = [m[0], m[1] - 6];
	const at = (id: string) => nodes.find((n) => n.id === id) as Node;
	let s = header(24, 34, 'stories', t);
	s += model(m[0], m[1], t, 0.3);
	// The critic sends a story with a ko to revise, at most twice, then on to estimate.
	s += poly([[222, y - 4], [180, 112], [136, y - 4]], 'edge loop', { fx: 'fade', at: 0.6 });
	s += tile(revise, 0.6);
	onTop(text(180, 76, t.twiceAtMost, { cls: 'sub' }), { fx: 'fade', at: 0.8 });
	s += rail(nodes, 0.2, 0.08);
	// reject: nothing leaves René.
	s += line([420, y + 10], [420, 254], 'edge faint', { fx: 'fade', at: 0.9 });
	s += tile({ id: 'reject', x: 420, y: 262, kind: 'src' }, 0.9);
	for (const id of ['draft', 'invest_critic', 'estimate']) {
		const n = at(id);
		s += call(mOut, [n.x, n.y - 8], n.t as number, 0.9);
	}
	s += call(mOut, [revise.x, revise.y - 8], revise.t as number, 0.5);
	const path = [...nodes.slice(0, 3), revise, nodes[2], ...nodes.slice(3)].map((n) => ({ x: n.x, y: n.y, t: n.t as number }));
	path[4] = { ...path[4], t: 4.2 };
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
		s += g(text(lx, cy0 + 130, ch, { cls: 'sub mono invest' }) + `<path class="tick model" d="M${lx - 4},${cy0 + 113} l3,3 l6,-7"/>`, '', { fx: 'pop', at: 3.2 + i * 0.1 });
	});
	s += chip(cx0 + 196, cy0 + 24, t.points, 'ext', { fx: 'pop', at: 5.3 }, true, 48);
	// review: the graph stops on interrupt() and waits for the PO.
	s += g(text(420, 108, 'interrupt()', { cls: 'lbl mono po-t' }) + text(420, 124, t.waitsForPo, { cls: 'sub po-t' }), '', { fx: 'fade', at: 5.9 });
	s += `<ellipse class="gate-ring" cx="420" cy="${y - 4}" rx="34" ry="21"${cue({ fx: 'pulse', at: 6.0, dur: 2.0, n: 3 })}/>`;
	s += g(`<circle class="po-badge" cx="515" cy="124" r="11"/><path class="tick po" d="M509,124 l4,4 l8,-9"/>` + text(532, 128, t.approved, { cls: 'sub po-t', anchor: 'start' }), '', { fx: 'pop', at: 7.7 });
	// Only after approval: the work item in Plane, the Markdown export in storage.
	const plane: Pt = [566, 326];
	const silo: Pt = [680, 326];
	s += brick(plane[0], plane[1], 'ext', { w: 46, h: 30, label: 'Plane', sub: t.workItem, c: { fx: 'rise', at: 0.4 } });
	s += brick(silo[0], silo[1], 'src', { w: 34, h: 22, label: 'silo', sub: 'story.md', c: { fx: 'rise', at: 0.5 } });
	s += line([604, y + 10], [plane[0] + 10, plane[1] - 46], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += line([688, y + 10], [silo[0] + 2, silo[1] - 40], 'edge arrow', { fx: 'fade', at: 0.7 });
	s += `<rect class="mini-card k-step sf-moving" x="-9" y="-6" width="18" height="12" rx="2"${cue({ fx: 'move', path: `604,160@8.6 ${plane[0] + 4},${plane[1] - 40}@9.3` })}/>`;
	s += `<g class="sf-brick k-ext"${cue({ fx: 'pulse', at: 9.3, dur: 0.9, n: 1 })}>${box(plane[0], plane[1], 46, 46, 30, 0, ' hl')}</g>`;
	s += dot([[688, 166], [silo[0], silo[1] - 30]], 9.6, 0.6, 'src');
	return s;
}

// ─── Scene 6: René (assistant graph) ──────────────────────────────────────────────────────────────────
function assistant(t: Words): string {
	const y = 128;
	const nodes = chain<Node>([
		{ id: 'prepare', x: 352, y, t: 1.6 },
		{ id: 'agent', x: 452, y, t: 2.2 },
		{ id: 'tools', x: 552, y, t: 3.1 },
	]);
	const answer: Node = { id: 'answer', x: 452, y: 230, t: 5.6 };
	const m: Pt = [452, 52];
	const mOut: Pt = [m[0], m[1] - 6];
	const tools = ['search_feedback', 'get_themes', 'get_ranking', 'explain_item', 'get_bug_triage', 'draft_story'];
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
	s += rail(nodes, 0.3, 0.1);
	s += line([452, y + 10], [452, answer.y - 10], 'edge', { fx: 'fade', at: 0.6 });
	s += `<path class="edge loop" d="M548,${y - 12} q-48,-34 -92,0"${cue({ fx: 'fade', at: 0.6 })}/>`;
	s += tile(answer, 0.6);
	// The six tools; get_themes is the one called here. It reads the database, René's own data.
	tools.forEach((name, i) => {
		const ty = 80 + i * 26;
		s += chip(640, ty, name, 'step', { fx: 'fade', at: 0.5 + i * 0.06 }, true, 116);
		if (name === 'get_themes')
			s += `<rect class="chip-hl" x="582" y="${ty - 10}" width="116" height="20" rx="10"${cue({ fx: 'fade', at: 3.3, dur: 0.2, out: 5.2, rest: 0.4 })}/>`;
	});
	s += line([566, y - 4], [582, 106], 'edge', { fx: 'fade', at: 0.6 });
	s += brick(pg[0], pg[1], 'src', { w: 40, h: 28, label: 'Postgres', at: 'left', c: { fx: 'rise', at: 0.6 } });
	s += line([640, 116], [pg[0], pg[1] - 46], 'beam db', { fx: 'fade', at: 3.5, dur: 0.2, out: 4.7 });
	s += dot([[640, 116], [pg[0], pg[1] - 40], [640, 116]], 3.6, 1.0, 'src', 3);
	s += dot([[pg[0] - 6, pg[1] - 40], [604, 112]], 4.1, 0.6, 'src', 3) + dot([[pg[0] + 6, pg[1] - 40], [676, 112]], 4.25, 0.6, 'src', 3);
	// The model chooses the tool (agent), then writes the answer; code checks every id and figure.
	s += call(mOut, [452, y - 8], 2.2, 0.8);
	s += call(mOut, [452, y - 8], 4.7, 0.7);
	s += `<line class="beam" x1="${mOut[0]}" y1="${mOut[1]}" x2="452" y2="${answer.y - 8}"${cue({ fx: 'fade', at: 5.6, dur: 0.2, out: 6.4 })}/>`;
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
	s += dot([[452, answer.y - 8], [270, 196]], 6.6, 0.5, 'step', 3);
	s += g(
		`<rect class="bubble a" x="36" y="148" width="234" height="96" rx="14"/>` +
			text(50, 174, t.answer, { cls: 'bubble-t', anchor: 'start' }) +
			`<line class="txt" x1="50" y1="190" x2="240" y2="190"/><line class="txt" x1="50" y1="204" x2="196" y2="204"/>`,
		'sf-answer',
		{ fx: 'pop', at: 7.0 },
	);
	['#128', '#305', '#411'].forEach((id, i) => {
		s += chip(78 + i * 58, 226, id, 'src', { fx: 'pop', at: 7.5 + i * 0.2 }, true, 50);
	});
	s += g(text(36, 270, t.evidence, { cls: 'sub', anchor: 'start' }), '', { fx: 'fade', at: 8.2 });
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
	// stack: Traefik, Postgres (+ silo, Mailpit), Plane, copilot-api, fastembed, LM Studio, the model swap, the cloud API
	[[0.3, 'src'], [1.2, 'src'], [2.1, 'ext'], [2.4, 'step'], [4.4, 'step'], [5.0, 'ext'], [7.5, 'ext'], [8.0, 'ext']],
	// inputs: the four fetches, normalize, dedupe, upsert, attribute_relayed, archive_raw
	[[1.9, 'step'], [2.8, 'step'], [3.15, 'step'], [3.5, 'step'], [3.85, 'step'], [4.2, 'step']],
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

/** A step of a chapter on the real clock: its name, its words, what fires, when it shows and for how long. */
export interface Step {
	label: string;
	text: string;
	kind: Kind;
	at: number;
	read: number;
}

/** Every authored time of a drawn scene, mapped onto the real clock (timing.ts). */
function retime(svg: string, map: (t: number) => number): string {
	return svg
		.replace(/data-at="([\d.]+)" data-dur="([\d.]+)"(?: data-out="([\d.]+)")?/g, (_, a: string, d: string, o?: string) => {
			const at = Number(a);
			const dur = Number(d);
			const real = Math.max(0.15, Math.min(map(at + dur) - map(at), dur * DUR_CAP));
			return `data-at="${r(map(at))}" data-dur="${r(real)}"` + (o === undefined ? '' : ` data-out="${r(map(Number(o)))}"`);
		})
		.replace(/data-path="([^"]+)"/g, (_, path: string) => `data-path="${path.replace(/@([\d.]+)/g, (__, t: string) => `@${r(map(Number(t)))}`)}"`);
}

/** One chapter's scene, numbered `as` in its film: its SVG, its steps on the real clock and its length. */
export function buildScene(t: Words, i: number, as = i): { svg: string; steps: Step[]; length: number } {
	overlay = [];
	built = 0;
	const shapes = DRAW[i](t) + overlay.join('');
	const words = t.chapterList[i].steps;
	const marks = STEPS[i];
	if (words.length !== marks.length) throw new Error(`system film: chapter ${CHAPTERS[i]} has ${words.length} step texts for ${marks.length} steps`);
	const real = clock(
		marks.map(([a]) => a),
		words.map(([label, text]) => readTime(label, text)),
		built,
	);
	const steps = words.map(([label, text], k) => ({ label, text, kind: marks[k][1], ...real.steps[k] }));
	const length = Math.round(real.length * 10) / 10;
	const svg = `<g class="sf-scene" data-scene="${as}" data-length="${length}" data-fx="fade" data-at="0" data-dur="0.4">${retime(shapes, real.map)}</g>`;
	return { svg, steps, length };
}
