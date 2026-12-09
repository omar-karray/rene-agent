// The product film: the landing's film (README.md, "The landing"). One continuous scene that shows the system as a
// whole, how René is built and what it does, following the demo's scenario, and loops seamlessly. Drawn at build time
// with the system film's primitives and cues (./scenes.ts) and played by the same player (./player.ts).
//
// The owner's decisions, kept: the main animation in the centre, well worked; use the left and the right; the
// console, the web app and Plane on the right; no steps at the bottom; the system as a whole, how René is built, then
// the interactions, following the scenario (2026-12-05); no orbit or halo around René's chip (2026-12-05).
// The v2 pass (2026-12-09), the owner: « the two-cubes chip at the top; the stack with the LLM server at the top,
// LangGraph below, Postgres and silo on the other side; Mailpit, and Plane, cute like them, each one; the signals come
// from those stack bricks; Mailpit (or any SMTP / e-mail provider), Plane (or Jira, Asana…: any backlog tool with an
// intake); the right part is good, it has to comply with our v2: the v2 graphs; more minimal and good-looking ».
//
// The layout, on a stage wider than the docs film's (PRODUCT_VIEW):
// - Centre, René's chip: the model chip (`model()`: a slab and its die, the « two cubes »), in René's violet,
//   sitting on the LLM server, which stands above LangGraph; Postgres (+ pgvector) and silo (S3) on the
//   right of them, Mailpit and Plane on the left. Every brick is drawn in the chip's isometric style with one detail
//   of its own (the server's slots, a tiny graph on LangGraph, Postgres's disks, silo's objects, Mailpit's envelope,
//   Plane's backlog rows), each labelled, with a sub-line saying what else could stand there.
// - Every signal leaves a brick: an e-mail leaves Mailpit, an Intake ticket and a comment leave Plane, an in-app
//   message leaves silo (the in-app widget writes there: `fetch_storage_drops`); the model's work lights the chip
//   and the LLM server (a call goes up from LangGraph and the answer comes down); saves light Postgres, archives and
//   exports light silo; the approved story goes into Plane, and Plane's backlog (the frame) shows it.
// - Right, where the work shows up, on one bus from LangGraph: the developer console (one row per run, a pip per
//   node of the v2 graph, the node at work named beside them: the real `add_node` names), the PO's web app (its
//   real menu and words, web/lib/i18n/) and, wired from the Plane brick, Plane's backlog.
// - A caption of a few words, one per moment, at the top over the chip (the owner, round 2: in place of the « René »
//   heading, which the landing's own title now says); a quiet legend of the colours, top left. Plane's frame has no
//   name over it: its title bar says « Plane · Backlog ».
//
// Keep it TRUE to the code: the console's names are the add_node names of api/app/ingest/graph.py,
// analysis/graphs/pipeline.py (its four stages), prioritization/graphs/prioritize.py, stories/graphs/story.py and
// assistant/graph/build.py (main path); the ids are the product's typed keys (FB-, CAD-: web/lib/keys.ts); the RICE
// values are computed below with the formula and the demo strategy's values. Words are in ./product-text.ts (and the
// shared ones in ./text.ts), English and French.
//
// The scenario, on the real clock (no subtitles to hold, so the scene is authored directly in seconds): René and its
// stack build up (0–2.4), collect (2.5), understand (7.1), prioritize (13.2), write and the PO's approval (18.0), ask
// René (26.1), the whole system held (31.6–33.6), then the story clears away and the frame is the loop point's again.
//
// The loop (no fade, no rebuild): the scene is drawn in three layers. The intro (bricks, labels, wires, empty frames)
// is settled by LOOP and never changes after; the backlog's two rows slide down when the story lands and back up at
// the end; everything else, the story, sits in one group (`sf-held`) that fades out from OUTRO. So the last frame is
// exactly the frame at LOOP, and the player (`data-loop`) jumps back there: the jump shows nothing.
// Colour (SystemFilm.astro, .sf-product): René and what it writes in René's violet (`ext`); code, its numbers and the
// outside systems neutral (`src`, `step`); the Product Owner in white (`po`).
// Reduced motion: the markup is the final frame, the whole system: the stack, every console run done, the story sent
// to Plane, the chat's answer with its ids (`sf-held` stays shown without motion: SystemFilm.astro).

import { words as count } from './timing';
import type { Words } from './text';
import type { BrickId, ProductWords } from './product-text';
import { box, cue, drawScene, footprint, g, line, litTop, model, onTop, r, text, type Cue, type Kind, type Pt } from './scenes';

/** The product film's stage, wider than the docs film's (720 × 400): the landing gives it the full width. 960 units
 * wide, so at 1440 px (a 1344 px film) one unit is 1.4 px and the frames' smallest text (10 units) is 14 px. */
export const PRODUCT_VIEW = { w: 960, h: 480 };
/** Its length in seconds. */
const LENGTH = 36;
/** The loop point: the build-up is over, the stack and the empty frames stand. The player jumps back here. */
const LOOP = 2.4;
/** The story clears away from here (over OUT_DUR), then the backlog slides back: by SETTLED the frame is LOOP's. */
const OUTRO = 33.6;
const OUT_DUR = 0.7;
const SETTLED = 34.8;
/** A caption is a few words, over the chip: at most this many, or the build fails. */
const CAPTION_WORDS_MAX = 8;
/** The feedback that runs through the whole film, as the product names it (web/lib/keys.ts): kept, grouped, cited,
 * pushed, quoted. An e-mail, an Intake ticket, a comment, an in-app message. */
const IDS = ['FB-128', 'FB-305', 'FB-411', 'FB-517'];
const STORY_IDS = [IDS[0], IDS[2]];
const PLANE_REF = 'CAD-58';

const C = 0.8660254; // the isometric view's cos 30° (./scenes.ts)
const fade = (at: number, out?: number, dur = 0.35): Cue => ({ fx: 'fade', at, dur, out });
const pop = (at: number, out?: number): Cue => ({ fx: 'pop', at, dur: 0.35, out });

// ─── Where things sit ────────────────────────────────────────────────────────────────────────────────

/** A brick of the stack: its footprint's centre on the ground, size, colour, the colour it lights in, when it drops. */
interface Brick {
	x: number;
	y: number;
	w: number;
	h: number;
	kind: Kind;
	lit: Kind;
	drop: number;
	label: 'left' | 'right' | 'below';
}
const B: Record<BrickId, Brick> = {
	graphs: { x: 322, y: 296, w: 52, h: 22, kind: 'step', lit: 'step', drop: 0.25, label: 'below' },
	server: { x: 322, y: 160, w: 44, h: 26, kind: 'ext', lit: 'ext', drop: 0.35, label: 'left' },
	postgres: { x: 470, y: 214, w: 40, h: 30, kind: 'src', lit: 'step', drop: 0.55, label: 'right' },
	silo: { x: 470, y: 352, w: 40, h: 22, kind: 'src', lit: 'step', drop: 0.65, label: 'right' },
	mailpit: { x: 176, y: 222, w: 38, h: 22, kind: 'src', lit: 'step', drop: 0.75, label: 'left' },
	plane: { x: 176, y: 430, w: 42, h: 24, kind: 'src', lit: 'step', drop: 0.85, label: 'left' },
};
const CHIP_W = 40;
const CHIP_Y = B.server.y - B.server.h; // René's chip sits on the server's top
const CHIP_DROP = 0.6;

/** The frames, on the right: the bus from LangGraph to the console and the web app; Plane's from the Plane brick. */
const BUS = 588;
const FX = 606;
const FW = 338;
const CON = { x: FX, y: 34, h: 116 }; // the developer console
const APP = { x: FX, y: 176, h: 190 }; // the PO's web app
const PLN = { x: FX, y: 384, h: 88 }; // Plane's backlog
const CAPTION: Pt = [B.server.x, CHIP_Y - CHIP_W / 2 - 34];

// ─── Geometry of a brick ─────────────────────────────────────────────────────────────────────────────

const centre = (b: Brick): Pt => [b.x, b.y - b.h / 2];

/** The brick's outline on screen, a hexagon: top-back, top-right, right, front, left, top-left. */
function outline(b: Brick): Pt[] {
	const hw = b.w * C;
	return [
		[b.x, b.y - b.w / 2 - b.h],
		[b.x + hw, b.y - b.h],
		[b.x + hw, b.y],
		[b.x, b.y + b.w / 2],
		[b.x - hw, b.y],
		[b.x - hw, b.y - b.h],
	];
}

/** Where a wire leaves the brick toward `to`: its outline, crossed on the way from its centre, a little outside. */
function port(b: Brick, to: Pt, gap = 5): Pt {
	const [cx, cy] = centre(b);
	const [dx, dy] = [to[0] - cx, to[1] - cy];
	const hull = outline(b);
	let best = Infinity;
	hull.forEach((p, i) => {
		const q = hull[(i + 1) % hull.length];
		const [ex, ey] = [q[0] - p[0], q[1] - p[1]];
		const den = dx * ey - dy * ex;
		if (Math.abs(den) < 1e-9) return;
		const t = ((p[0] - cx) * ey - (p[1] - cy) * ex) / den; // along the ray
		const s = ((p[0] - cx) * dy - (p[1] - cy) * dx) / den; // along the edge
		if (t > 0 && s >= 0 && s <= 1) best = Math.min(best, t);
	});
	const n = Math.hypot(dx, dy);
	return [r(cx + dx * best + (dx / n) * gap), r(cy + dy * best + (dy / n) * gap)];
}

/** A wire between two bricks, port to port. */
const between = (a: BrickId, b: BrickId): [Pt, Pt] => [port(B[a], centre(B[b])), port(B[b], centre(B[a]))];

/** Points on a brick's faces, (u, v) from 0 to 1: left and right faces (u along the ground, v up), top (u, v across). */
function faces(b: Brick) {
	const [, b0, c0, d0] = footprint(b.x, b.y, b.w, b.w, 0);
	const [a1, b1, , d1] = footprint(b.x, b.y, b.w, b.w, b.h);
	return {
		left: (u: number, v: number): Pt => [d0[0] + (c0[0] - d0[0]) * u, d0[1] + (c0[1] - d0[1]) * u - b.h * v],
		right: (u: number, v: number): Pt => [c0[0] + (b0[0] - c0[0]) * u, c0[1] + (b0[1] - c0[1]) * u - b.h * v],
		top: (u: number, v: number): Pt => [a1[0] + (b1[0] - a1[0]) * u + (d1[0] - a1[0]) * v, a1[1] + (b1[1] - a1[1]) * u + (d1[1] - a1[1]) * v],
	};
}
const P = (p: Pt) => `${r(p[0])},${r(p[1])}`;
const seg = (a: Pt, b: Pt) => `M${P(a)} L${P(b)}`;

/** Each brick's own detail, drawn on its faces, so it reads at a glance and none is plainer than the chip. */
function detail(id: BrickId, b: Brick): string {
	const f = faces(b);
	const deco = (d: string) => `<path class="deco" d="${d}"/>`;
	const dot = (p: Pt, rad = 1.4) => `<circle class="deco-dot" cx="${r(p[0])}" cy="${r(p[1])}" r="${rad}"/>`;
	if (id === 'server') {
		// Two rack slots on its right face, a light at the end of each.
		return deco(seg(f.right(0.14, 0.64), f.right(0.62, 0.64)) + ' ' + seg(f.right(0.14, 0.34), f.right(0.62, 0.34))) + dot(f.right(0.8, 0.64)) + dot(f.right(0.8, 0.34));
	}
	if (id === 'graphs') {
		// A tiny graph on its top: three nodes, two edges.
		const n = [f.top(0.24, 0.3), f.top(0.52, 0.7), f.top(0.78, 0.26)];
		return deco(`${seg(n[0], n[1])} ${seg(n[1], n[2])}`) + n.map((p) => `<circle class="deco-node" cx="${r(p[0])}" cy="${r(p[1])}" r="2.6"/>`).join('');
	}
	if (id === 'postgres') {
		// Its disks: two bands around its faces.
		return deco([1 / 3, 2 / 3].map((v) => `${seg(f.left(0, v), f.left(1, v))} ${seg(f.right(0, v), f.right(1, v))}`).join(' '));
	}
	if (id === 'silo') {
		// Its objects: four small tiles on its top.
		const tile = (u: number, v: number) => `M${P(f.top(u, v))} L${P(f.top(u + 0.22, v))} L${P(f.top(u + 0.22, v + 0.22))} L${P(f.top(u, v + 0.22))} Z`;
		return deco([tile(0.2, 0.2), tile(0.58, 0.2), tile(0.2, 0.58), tile(0.58, 0.58)].join(' '));
	}
	if (id === 'mailpit') {
		// An envelope on its left face.
		const [a, bb, c, d] = [f.left(0.16, 0.82), f.left(0.84, 0.82), f.left(0.84, 0.18), f.left(0.16, 0.18)];
		return deco(`M${P(a)} L${P(bb)} L${P(c)} L${P(d)} Z M${P(a)} L${P(f.left(0.5, 0.42))} L${P(bb)}`);
	}
	// Plane: its backlog, three rows on its top.
	return deco([0.28, 0.5, 0.72].map((v) => seg(f.top(0.22, v), f.top(0.78, v))).join(' '));
}

// ─── Small marks ─────────────────────────────────────────────────────────────────────────────────────

/** A mark drawn at the origin, travelling along points, its time spread by distance. */
function travel(points: Pt[], at: number, dur: number, body: string, cls: string): string {
	const legs = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
	const total = legs.reduce((a, b) => a + b, 0) || 1;
	let t = at;
	const path = points.map(([x, y], i) => {
		if (i) t += (legs[i - 1] / total) * dur;
		return `${r(x)},${r(y)}@${Math.round(t * 100) / 100}`;
	});
	return `<g class="${cls} sf-moving"${cue({ fx: 'move', path: path.join(' ') })}>${body}</g>`;
}
const flow = (points: Pt[], at: number, dur: number, kind: Kind, rad = 3) =>
	travel(points, at, dur, `<circle class="sf-dot k-${kind}" r="${rad}" cx="0" cy="0"/>`, '');

/** A feedback key as code keeps it: a small neutral pill, centred on (x, y). */
const ID_W = 46; // its text is the frames' smallest: 10 units
const pill = (x: number, y: number, id: string) =>
	`<rect class="idc" x="${r(x - ID_W / 2)}" y="${r(y - 8)}" width="${ID_W}" height="16" rx="8"/>` + text(x, y + 3.5, id, { cls: 'idc-t mono' });
const idTag = (x: number, y: number, id: string, c?: Cue) => g(pill(x, y, id), '', c);
/** A key riding along a path (the evidence travelling with the work). */
const idRide = (points: Pt[], id: string, at: number, dur: number) => travel(points, at, dur, pill(0, 0, id), '');

/** A line of text as the product shows it, without the words: neutral (a customer's) or violet (René's). */
const bar = (x1: number, x2: number, y: number, cls: string, c?: Cue) =>
	`<line class="${cls}" x1="${r(x1)}" y1="${r(y)}" x2="${r(x2)}" y2="${r(y)}"${cue(c)}/>`;

/** A small tick (done, checked). */
const tick = (x: number, y: number) => `<path class="tick" d="M${r(x - 4)},${r(y)} l3,3 l6,-7"/>`;

/** About a short label's width at the frames' 10 units (IBM Plex Sans), to size a pill around it. */
const width = (s: string) => s.length * 4.6;

// ─── The intro layer: René, its stack, the wires, the empty frames (settled by LOOP) ─────────────────

/** The bricks' names and sub-lines, beside or under each. */
function brickLabel(id: BrickId, p: ProductWords, at: number) {
	const b = B[id];
	const [name, subs] = p.bricks[id];
	const n = 1 + subs.length;
	const [cx, cy] = centre(b);
	let x = cx;
	let y = b.y + b.w / 2 + 18; // under it
	let anchor: 'start' | 'middle' | 'end' = 'middle';
	if (b.label !== 'below') {
		anchor = b.label === 'left' ? 'end' : 'start';
		x = b.label === 'left' ? cx - b.w * C - 12 : cx + b.w * C + 12;
		y = cy - ((n - 1) * 13) / 2 + 4;
	}
	const words = [name, ...subs]
		.map((s, i) => text(x, y + i * 13, s, { cls: i ? 'stack-sub' : 'stack-t', anchor }))
		.join('');
	onTop(words, { fx: 'fade', at, dur: 0.4 });
}

/** The quiet wires: every brick to LangGraph, LangGraph to the bus and its two frames, Plane to its backlog. */
const TO_APP_Y = centre(B.graphs)[1];
const CON_Y = CON.y + 58;
const GRAPHS_OUT = port(B.graphs, [BUS, TO_APP_Y]);
const TO_APP: Pt[] = [GRAPHS_OUT, [FX, TO_APP_Y]];
const TO_CON: Pt[] = [GRAPHS_OUT, [BUS, TO_APP_Y], [BUS, CON_Y], [FX, CON_Y]];
const PLANE_Y = centre(B.plane)[1];
const TO_BACKLOG: Pt[] = [port(B.plane, [FX, PLANE_Y]), [FX, PLANE_Y], [FX + 40, PLN.y + 40]];
const back = (points: Pt[]) => [...points].reverse();
const SIDES: BrickId[] = ['server', 'postgres', 'silo', 'mailpit', 'plane'];

function wires(): string {
	let s = SIDES.map((id) => {
		const [a, b] = between(id, 'graphs');
		return line(a, b, 'wire');
	}).join('');
	s += line(GRAPHS_OUT, [FX, TO_APP_Y], 'wire') + line([BUS, TO_APP_Y], [BUS, CON_Y], 'wire') + line([BUS, CON_Y], [FX, CON_Y], 'wire');
	s += line(TO_BACKLOG[0], TO_BACKLOG[1], 'wire');
	return g(s, '', fade(1.0, undefined, 0.6));
}

/** The stack, back to front (a brick never hides another; René's chip on the server, drawn after it). */
function stack(t: Words, p: ProductWords): string {
	let s = '';
	const order = (Object.keys(B) as BrickId[]).sort((a, b) => B[a].y - B[b].y);
	for (const id of order) {
		const b = B[id];
		const c: Cue = { fx: 'drop', at: b.drop, dur: 0.45 };
		s += g(box(b.x, b.y, b.w, b.w, b.h) + detail(id, b), `sf-brick k-${b.kind}`, c);
		brickLabel(id, p, b.drop + 0.25);
		if (id === 'server') s += model(B.server.x, CHIP_Y, t, 0, { w: CHIP_W, c: { fx: 'drop', at: CHIP_DROP, dur: 0.45 }, bare: true });
	}
	return s;
}

/** A product frame: its outline, its title bar and the words in it (`title`, svg), and its name over it if any. */
function frame(f: { x: number; y: number; h: number }, title: string, surface: string | undefined, at: number): string {
	if (surface) onTop(text(f.x, f.y - 8, surface, { cls: 'surface-t', anchor: 'start' }), fade(at));
	return g(
		`<rect class="frame" x="${f.x}" y="${f.y}" width="${FW}" height="${f.h}" rx="9"/>` +
			`<line class="frame-rule" x1="${f.x}" y1="${f.y + 24}" x2="${f.x + FW}" y2="${f.y + 24}"/>` +
			title,
		'',
		{ fx: 'rise', at, dur: 0.5 },
	);
}

/** The web app's menu, in its order, as one line of text the browser lays out (so the spacing is the font's own).
 * `current`: the same line with only that screen shown, in white and underlined, laid over the menu (story layer). */
function navLine(p: ProductWords, current?: number): string {
	const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
	const spans = p.nav
		.map((label, i) => {
			const cls = current === undefined ? '' : ` class="${i === current ? 'on' : 'off'}"`;
			return `<tspan${i ? ' dx="11"' : ''}${cls}>${esc(label)}</tspan>`;
		})
		.join('');
	return `<text class="nav-t${current === undefined ? '' : ' nav-cur'}" x="${APP.x + 12}" y="${APP.y + 16}" text-anchor="start">${spans}</text>`;
}

/** The colours, said once, top left: René writes (violet), code computes (grey), you decide (white). */
function legend(p: ProductWords): string {
	const kinds: Kind[] = ['ext', 'step', 'po'];
	const s = p.legend
		.map((words, i) => `<circle class="sf-dot k-${kinds[i]}" cx="28" cy="${26 + i * 16}" r="3.5"/>` + text(38, 30 + i * 16, words, { cls: 'legend-t', anchor: 'start' }))
		.join('');
	return g(s, '', fade(1.4, undefined, 0.6));
}

function intro(t: Words, p: ProductWords): string {
	return (
		wires() +
		stack(t, p) +
		frame(CON, text(CON.x + 14, CON.y + 16, 'Console', { cls: 'frame-t', anchor: 'start' }) + text(CON.x + 78, CON.y + 16, 'Runs', { cls: 'nav-t', anchor: 'start' }), p.surfaces[1], 1.05) +
		frame(APP, navLine(p), p.surfaces[0], 1.15) +
		frame(PLN, text(PLN.x + 14, PLN.y + 16, 'Plane', { cls: 'frame-t', anchor: 'start' }) + text(PLN.x + 62, PLN.y + 16, 'Backlog', { cls: 'nav-t', anchor: 'start' }), undefined, 1.25) +
		legend(p)
	);
}

// ─── The backlog layer: Plane's rows, down a row when the story lands, back up at the end ────────────

const LANDS = 25.2; // the story lands in Plane's backlog

function backlogRows(): string {
	const row = (y: number, ref: string, len: number) =>
		text(PLN.x + 14, y + 3, ref, { cls: 'app-n mono', anchor: 'start' }) + bar(PLN.x + 66, PLN.x + 66 + len, y, 'txt-n');
	const items = row(PLN.y + 40, 'CAD-41', 150) + row(PLN.y + 58, 'CAD-37', 110);
	const path = `0,0@1.5 0,0@${LANDS - 0.25} 0,18@${LANDS + 0.05} 0,18@${OUTRO + OUT_DUR} 0,0@${SETTLED - 0.3}`;
	return `<g class="sf-moving"${cue({ fx: 'move', path })} data-stay="1">${items}</g><g class="sf-still-only" transform="translate(0,18)">${items}</g>`;
}

// ─── The story layer: everything that happens, cleared away from OUTRO ───────────────────────────────

/** What the story asks of each brick (lit faces) and of the chip (lit top). */
function light(id: BrickId, at: number, until: number): string {
	const b = B[id];
	const [, b0, c0, d0] = footprint(b.x, b.y, b.w, b.w, 0);
	const [a1, b1, c1, d1] = footprint(b.x, b.y, b.w, b.w, b.h);
	const poly = (list: Pt[]) => `<polygon class="hl" points="${list.map(P).join(' ')}"/>`;
	const top = id === 'server' ? '' : poly([a1, b1, c1, d1]); // the server's top is under René's chip
	return `<g class="k-${b.lit}"${cue({ fx: 'fade', at, dur: 0.3, out: until, breathe: true })}>${poly([d0, c0, c1, d1])}${poly([c0, b0, b1, c1])}${top}</g>`;
}

/** The model at work: a call goes up from LangGraph to the LLM server (code's, neutral), René's chip and the server
 * light while it answers, and the answer comes back down (René's, violet). */
const [UP_FROM, UP_TO] = between('graphs', 'server');
function thinks(at: number, until: number): string {
	return (
		flow([UP_FROM, UP_TO], at - 0.25, 0.25, 'step', 2.6) +
		litTop(B.server.x, CHIP_Y, 'ext', CHIP_W, 5, at, until) +
		light('server', at, until) +
		flow([UP_TO, UP_FROM], until - 0.05, 0.25, 'ext', 2.6)
	);
}

/** Code at work on a brick: a dot from LangGraph to it, the brick lit. */
function uses(id: BrickId, at: number, until: number): string {
	const [from, to] = between('graphs', id);
	return flow([from, to], at - 0.3, 0.3, 'step', 2.6) + light(id, at, until);
}

// The console: one run a row, a pip per node, the node at work named beside them, then a tick.

interface Run {
	graph: string;
	steps: [string, Kind, number][]; // node name (add_node), who does it, when it lights
	done: number; // when the run ends (its tick)
	wait?: [number, number]; // the stories run waits for the PO: from, until
}
const PIP_X = CON.x + 86;
const STEP_X = CON.x + 186; // after the longest row (ingest: nine nodes)

const RUNS: Run[] = [
	{
		graph: 'ingest', // api/app/ingest/graph.py: the four fetches (FETCHES), then the chain
		steps: [
			['fetch_mailpit', 'step', 2.8],
			['fetch_plane_intake', 'step', 3.15],
			['fetch_plane_comments', 'step', 3.5],
			['fetch_storage_drops', 'step', 3.85],
			['normalize_messages', 'step', 4.8],
			['drop_duplicates', 'step', 5.15],
			['save_feedback', 'step', 5.5],
			['attribute_relayed', 'step', 5.95],
			['archive_payloads', 'step', 6.3],
		],
		done: 6.8,
	},
	{
		graph: 'analyze', // api/app/analysis/graphs/pipeline.py: its four stages, each a compiled subgraph mixing code and
		// model steps, so neutral: the chip and the server light when the model works inside one
		steps: [
			['read_new_feedback', 'step', 7.4],
			['ground_needs', 'step', 9.0],
			['plan_requests', 'step', 10.35],
			['group_themes', 'step', 11.7],
		],
		done: 12.95,
	},
	{
		graph: 'prioritize', // api/app/prioritization/graphs/prioritize.py
		steps: [
			['load_requests', 'step', 13.4],
			['select_evidence', 'step', 13.7],
			['assess_impact', 'ext', 14.0],
			['score_rice', 'step', 15.2],
			['propose_moscow', 'ext', 15.5],
			['rank_requests', 'step', 16.15],
			['explain_ranks', 'ext', 16.45],
			['save_judgments', 'step', 17.25],
		],
		done: 17.65,
	},
	{
		graph: 'stories', // api/app/stories/graphs/story.py (the critic passes: no `revise`)
		steps: [
			['load_request', 'step', 18.2],
			['draft', 'ext', 18.5],
			['invest_critic', 'ext', 19.65],
			['estimate', 'ext', 20.35],
			['review', 'po', 21.0],
			['approve', 'step', 23.6],
			['push_to_plane', 'step', 23.95],
			['export', 'step', 24.9],
		],
		done: 25.4,
		wait: [21.0, 23.6],
	},
	{
		graph: 'assistant', // api/app/assistant/graph/build.py: one tool round
		steps: [
			['prepare', 'step', 27.55],
			['agent', 'ext', 27.85],
			['tools', 'step', 28.5],
			['agent', 'ext', 29.25],
			['answer', 'ext', 29.75],
		],
		done: 30.6,
	},
];

function run(k: number, e: Run): string {
	const y = CON.y + 42 + k * 16;
	const start = e.steps[0][2] - 0.2;
	let s = g(text(CON.x + 14, y + 3, e.graph, { cls: 'con-t mono', anchor: 'start' }) + e.steps.map((_, j) => `<circle class="pip" cx="${PIP_X + j * 10}" cy="${y}" r="3"/>`).join(''), 'k-src', fade(start));
	e.steps.forEach(([name, kind, at], j) => {
		const next = j + 1 < e.steps.length ? e.steps[j + 1][2] : e.done;
		const x = PIP_X + j * 10;
		s += `<circle class="pip-on k-${kind}" cx="${x}" cy="${y}" r="3"${cue(pop(at))}/>`;
		s += `<circle class="pip-ring k-${kind}" cx="${x}" cy="${y}" r="6"${cue({ fx: 'fade', at, dur: 0.2, out: next, breathe: kind === 'po' })}/>`;
		onTop(text(STEP_X, y + 3, name, { cls: `con-step mono${kind === 'ext' ? ' model-t' : kind === 'po' ? ' po-t' : ''}`, anchor: 'start' }), { fx: 'fade', at, dur: 0.15, out: next - 0.15 });
	});
	if (e.wait) onTop(text(STEP_X + 46, y + 3, 'interrupt()', { cls: 'con-step mono po-t', anchor: 'start' }), fade(e.wait[0] + 0.1, e.wait[1] - 0.2, 0.25));
	s += g(tick(CON.x + FW - 16, y), '', pop(e.done));
	return s;
}

// The web app.

const AX = APP.x;
const AY = APP.y;
/** The screens the film visits (index in the menu) and when each is on screen (the last stays). */
const SCREENS: [number, number, number | undefined][] = [
	[1, 5.5, 11.8], // Flux
	[2, 11.8, 13.6], // Analyse
	[4, 13.6, 18.3], // Priorisation
	[5, 18.3, undefined], // Stories
];

function screens(p: ProductWords): string {
	for (const [i, at, out] of SCREENS) onTop(navLine(p, i), fade(at, out, 0.25));
	return '';
}

/** Flux: the feedback as it arrives (neutral, the customer's words), then René's reading under each (violet). */
function flux(): string {
	let s = '';
	IDS.forEach((id, k) => {
		const y = AY + 46 + k * 32;
		s += g(pill(AX + 36, y, id) + bar(AX + 70, AX + FW - 20 - k * 16, y, 'txt-n'), '', { fx: 'pop', at: 6.1 + k * 0.2, dur: 0.35, out: 11.7 });
		s += bar(AX + 70, AX + 210 - k * 14, y + 11, 'txt-ai', { fx: 'grow', at: 9.0 + k * 0.12, dur: 0.4, out: 11.7 });
	});
	return s;
}

/** Analyse: code groups the ids (neutral), René names each theme (violet), code flags the rising one. */
function themes(t: Words, p: ProductWords): string {
	const out = 13.5;
	let s = g(`<rect class="pane" x="${AX + 14}" y="${AY + 38}" width="${FW - 28}" height="64" rx="7"/>` + `<rect class="pane" x="${AX + 14}" y="${AY + 112}" width="${FW - 28}" height="46" rx="7"/>`, '', fade(11.85, out));
	s += [IDS[0], IDS[2], IDS[3]].map((id, i) => idTag(AX + 50 + i * 54, AY + 84, id, pop(11.95 + i * 0.06, out))).join('');
	s += idTag(AX + 50, AY + 145, IDS[1], pop(12.05, out));
	onTop(text(AX + 28, AY + 60, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }), fade(12.45, out));
	onTop(text(AX + 28, AY + 128, t.themeWebhooks, { cls: 'app-ai strong', anchor: 'start' }), fade(12.55, out));
	s += g(`<path class="rise" d="M${AX + FW - 92},${AY + 62} v-12 m-4,4 l4,-4 l4,4"/>` + text(AX + FW - 82, AY + 60, p.rising, { cls: 'app-n', anchor: 'start' }), '', pop(12.75, out));
	return s;
}

/** RICE as code computes it (api/app/prioritization/rules/scoring.py: Reach × Impact × Confidence ÷ Effort), with
 * the demo strategy's values (seed/world/strategy.yaml: impact_scale high 2, medium 1, low 0.5; confidence values
 * high 1.0, medium 0.8, low 0.5; effort_tshirt_points S 2, M 5, L 8). Reach is the accounts in the evidence. The third
 * request, one of low Confidence, is a weak signal: its ceiling is capped at Could. */
const PLAN = [
	{ reach: 6, impact: 2, confidence: 1.0, effort: 5, moscow: 'Must' },
	{ reach: 4, impact: 1, confidence: 0.8, effort: 2, moscow: 'Should' },
	{ reach: 2, impact: 0.5, confidence: 0.5, effort: 8, moscow: 'Could' },
];
const rice = (e: (typeof PLAN)[number]) => (e.reach * e.impact * e.confidence) / e.effort;

/** Priorisation: René's requests and judgements (violet), code's RICE and MoSCoW category (neutral), then René's
 * reason for the first, with its ids. */
function ranking(p: ProductWords): string {
	const out = 18.2;
	const num = (x: number) => x.toFixed(2).replace('.', p.decimal);
	let s = '';
	onTop(text(AX + FW - 104, AY + 42, 'MoSCoW', { cls: 'app-n small', anchor: 'start' }) + text(AX + FW - 18, AY + 42, 'RICE', { cls: 'app-n small', anchor: 'end' }), fade(13.75, out));
	p.requests.forEach((title, k) => {
		const y = AY + 66 + k * 40;
		onTop(text(AX + 18, y, String(k + 1), { cls: 'app-n mono', anchor: 'start' }) + text(AX + 34, y, title, { cls: 'app-ai strong', anchor: 'start' }), fade(13.8 + k * 0.1, out));
		onTop(text(AX + 34, y + 14, p.judged[k], { cls: 'app-ai small', anchor: 'start' }), fade(15.0 + k * 0.12, out));
		onTop(text(AX + FW - 18, y, num(rice(PLAN[k])), { cls: 'app-n mono', anchor: 'end' }), fade(15.4 + k * 0.1, out));
		onTop(text(AX + FW - 104, y, PLAN[k].moscow, { cls: 'app-n', anchor: 'start' }), fade(16.3 + k * 0.1, out));
	});
	const y = AY + 66 + 27;
	s += bar(AX + 34, AX + 124, y, 'txt-ai', { fx: 'grow', at: 17.0, dur: 0.45, out });
	onTop(text(AX + 134, y + 3, STORY_IDS.join(' · '), { cls: 'app-n mono', anchor: 'start' }), fade(17.35, out));
	return s;
}

/** The story's button, where the PO clicks (on the left, so the PO's pointer comes in from the right). */
const BTN = { x: AX + 14, y: AY + 158, w: 200, h: 22 };
const BTN_C: Pt = [BTN.x + BTN.w / 2, BTN.y + BTN.h / 2];
const APPROVED = 23.0; // the PO's click

/** Stories: René's story (violet) resting on its ids, at the PO's gate; the PO approves; then the status. */
function story(t: Words, p: ProductWords): string {
	const out = 25.35; // the story stays, approved, until it has landed in Plane
	const [x, y, w] = [AX + 14, AY + 36, FW - 28];
	let s = g(
		`<rect class="card ai" x="${x}" y="${y}" width="${w}" height="114" rx="8"/>` +
			text(x + 12, y + 16, t.userStory, { cls: 'app-ai small', anchor: 'start' }) +
			text(x + 12, y + 34, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }),
		'',
		{ fx: 'rise', at: 19.2, dur: 0.5, out },
	);
	s += bar(x + 12, x + w - 30, y + 50, 'txt-ai', { fx: 'grow', at: 19.45, dur: 0.4, out });
	s += bar(x + 12, x + 170, y + 62, 'txt-ai', { fx: 'grow', at: 19.65, dur: 0.4, out });
	onTop(text(x + 12, y + 80, p.given, { cls: 'app-ai small mono', anchor: 'start' }), fade(19.9, out));
	s += STORY_IDS.map((id, i) => idTag(x + 36 + i * 54, y + 98, id, pop(20.1 + i * 0.1, out))).join('');
	// The gate: the story waits for the PO (white); the button is theirs.
	const tw = width(p.toReview) + 18;
	s += g(`<rect class="po-pill" x="${r(x + w - 12 - tw)}" y="${y + 7}" width="${r(tw)}" height="15" rx="7.5"/>` + text(x + w - 12 - tw / 2, y + 18, p.toReview, { cls: 'po-pill-t' }), '', pop(21.1, APPROVED));
	s += g(`<rect class="btn" x="${BTN.x}" y="${BTN.y}" width="${BTN.w}" height="${BTN.h}" rx="11"/>` + text(BTN_C[0], BTN_C[1] + 3.5, p.approve, { cls: 'btn-t' }), '', fade(21.2, out));
	s += g(`<rect class="btn-on" x="${BTN.x}" y="${BTN.y}" width="${BTN.w}" height="${BTN.h}" rx="11"/>` + text(BTN_C[0], BTN_C[1] + 3.5, p.approve, { cls: 'btn-on-t' }), '', fade(APPROVED, out, 0.15));
	// Sent: the web app says where it went (code's status, neutral).
	onTop(g(tick(AX + 24, AY + 44) + text(AX + 36, AY + 48, p.pushed(PLANE_REF), { cls: 'app-n', anchor: 'start' })), fade(25.5));
	return s;
}

/** The PO's pointer (white), from the corner of the web app to the button, a click. */
function poClick(): string {
	const arrow = `<path class="cursor" d="M0,0 v15 l4,-3.6 l3,6.4 l2.6,-1.2 l-3,-6.2 h5.2 z"/>` + text(12, 13, 'PO', { cls: 'po-t cursor-t', anchor: 'start' });
	const start: Pt = [AX + FW - 30, AY + 112];
	const end: Pt = [BTN.x + BTN.w - 14, BTN.y + BTN.h - 8];
	const path = [`${start[0]},${start[1]}@21.9`, `${end[0]},${end[1]}@22.7`, `${end[0]},${end[1]}@23.5`].join(' ');
	return (
		`<g class="sf-moving"${cue({ fx: 'move', path })}>${arrow}</g>` +
		`<circle class="click" cx="${end[0]}" cy="${end[1]}" r="11"${cue({ fx: 'pop', at: APPROVED, dur: 0.25, out: APPROVED + 0.3 })}/>`
	);
}

/** The chat (the web app's floating window): the PO's question (white), René's answer (violet) citing its ids
 * (neutral), which code checks. */
function chat(t: Words, p: ProductWords): string {
	const [x, y, w, h] = [AX + 12, AY + 60, 250, 124];
	let s = g(
		`<rect class="chat-win" x="${x}" y="${y}" width="${w}" height="${h}" rx="9"/>` +
			`<circle class="ai-dot" cx="${x + 14}" cy="${y + 13}" r="3"/>` +
			text(x + 24, y + 17, p.ask, { cls: 'frame-t', anchor: 'start' }) +
			`<line class="frame-rule" x1="${x}" y1="${y + 26}" x2="${x + w}" y2="${y + 26}"/>`,
		'',
		{ fx: 'rise', at: 26.1, dur: 0.5 },
	);
	const qw = t.question.length * 5.2 + 24;
	s += g(`<rect class="bubble-po" x="${r(x + w - 10 - qw)}" y="${y + 34}" width="${r(qw)}" height="20" rx="10"/>` + text(x + w - 21, y + 48, t.question, { cls: 'bubble-t', anchor: 'end' }), '', pop(26.6));
	s += g(
		`<rect class="bubble a" x="${x + 10}" y="${y + 62}" width="${w - 30}" height="54" rx="10"/>` + text(x + 22, y + 80, `${t.themeGantt} ↑`, { cls: 'bubble-t', anchor: 'start' }),
		'',
		pop(30.85),
	);
	s += STORY_IDS.map((id, i) => idTag(x + 44 + i * 54, y + 100, id, pop(31.05 + i * 0.1))).join('');
	s += g(tick(x + 132, y + 100) + text(x + 142, y + 103.5, t.idsChecked, { cls: 'app-n', anchor: 'start' }), '', pop(31.5));
	return s;
}

/** Plane's backlog: the approved story lands at the top, a work item written by René (violet), with its evidence. */
function landed(t: Words): string {
	const y = PLN.y + 40;
	return (
		g(text(PLN.x + 14, y + 3, PLANE_REF, { cls: 'app-n mono', anchor: 'start' }) + text(PLN.x + 66, y + 3, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }), '', pop(LANDS)) +
		STORY_IDS.map((id, i) => idTag(PLN.x + FW - 90 + i * 52, y, id, pop(LANDS + 0.2 + i * 0.08))).join('')
	);
}

/** The moving parts of the scenario: signals out of the bricks, the work on the bus, the PO's click and question. */
function flows(): string {
	let s = '';
	// Each run starts on LangGraph's word to the console (neutral: code runs the graph).
	for (const at of [2.45, 7.05, 13.15, 17.95, 27.3]) s += flow(TO_CON, at, 0.5, 'step');
	// Collect: each message leaves its brick with its key: an e-mail (Mailpit), an Intake ticket and a comment
	// (Plane), an in-app message (silo, where the widget drops it).
	const sources: [BrickId, string, number][] = [
		['mailpit', IDS[0], 2.8],
		['plane', IDS[1], 3.15],
		['plane', IDS[2], 3.5],
		['silo', IDS[3], 3.85],
	];
	for (const [id, key, at] of sources) {
		const [from, to] = between(id, 'graphs');
		s += idRide([from, to], key, at, 0.8);
		s += light(id, at - 0.05, at + 0.4);
	}
	s += uses('postgres', 5.5, 6.0); // save_feedback
	s += uses('silo', 6.3, 6.75); // archive_payloads
	IDS.forEach((_, k) => (s += flow(TO_APP, 5.45 + k * 0.2, 0.6, 'step'))); // Flux lists them
	// Understand: René reads; grounds against the wiki's sections (pgvector); writes the requests and matches them
	// to Plane's backlog; names the themes code grouped; saves.
	s += thinks(7.6, 8.6);
	[0, 1, 2, 3].forEach((k) => (s += flow(TO_APP, 8.6 + k * 0.12, 0.45, 'ext')));
	s += uses('postgres', 9.2, 9.6); // retrieve_sections
	s += thinks(9.75, 10.2); // judge_needs
	s += thinks(10.55, 11.05); // write_requests
	s += uses('plane', 11.2, 11.55); // match_to_backlog
	s += thinks(12.0, 12.45); // name_themes
	s += flow(TO_APP, 12.15, 0.4, 'ext');
	s += uses('postgres', 12.6, 12.9); // save_themes
	// Prioritize: René judges (violet), code computes (neutral), René explains (violet).
	s += thinks(14.2, 14.95);
	s += flow(TO_APP, 14.75, 0.4, 'ext');
	s += flow(TO_APP, 15.1, 0.4, 'step');
	s += thinks(15.7, 16.0);
	s += flow(TO_APP, 16.1, 0.4, 'step');
	s += thinks(16.65, 17.05);
	s += flow(TO_APP, 16.75, 0.4, 'ext');
	s += uses('postgres', 17.3, 17.65); // save_judgments
	// Write: René drafts the story (violet), checks and estimates it, then the graph waits.
	s += thinks(18.75, 19.45);
	s += flow(TO_APP, 18.95, 0.4, 'ext');
	s += thinks(19.85, 20.2);
	s += thinks(20.55, 20.85);
	// The PO's approval goes back to LangGraph (white); only then does the story go to Plane (violet, René's words),
	// and Plane's backlog shows it; its Markdown copy is exported to storage.
	s += flow(back(TO_APP), APPROVED + 0.1, 0.5, 'po', 3.5);
	const [toPlaneFrom, toPlaneTo] = between('graphs', 'plane');
	const card = `<rect class="mini-card" x="-10" y="-7" width="20" height="14" rx="2"/>`;
	s += travel([toPlaneFrom, toPlaneTo], 23.95, 0.6, card, 'k-ext');
	s += light('plane', 24.5, 24.95);
	s += travel(TO_BACKLOG, 24.6, 0.6, card, 'k-ext');
	s += uses('silo', 24.95, 25.35); // export
	// Ask: the question to LangGraph (white); a tool reads Postgres (code, neutral); René answers (violet).
	s += flow(back(TO_APP), 26.8, 0.5, 'po', 3.5);
	s += thinks(28.0, 28.35); // agent
	s += uses('postgres', 28.6, 29.1); // tools
	s += thinks(29.4, 29.6); // agent
	s += thinks(29.9, 30.3); // answer
	s += flow(TO_APP, 30.35, 0.45, 'ext');
	return s;
}

/** The captions: a few words, one per moment (the last stays until the story clears away). */
function captions(p: ProductWords): string {
	const when: [number, number | undefined][] = [
		[2.6, 6.9],
		[7.2, 13.0],
		[13.3, 17.8],
		[18.1, 20.9],
		[21.0, 25.9],
		[26.2, undefined],
	];
	p.beats.forEach((words, i) => {
		if (count(words) > CAPTION_WORDS_MAX) throw new Error(`product film: the caption "${words}" has ${count(words)} words, more than ${CAPTION_WORDS_MAX}`);
		onTop(text(CAPTION[0], CAPTION[1], words, { cls: 'caption-t' }), fade(when[i][0], when[i][1], 0.4));
	});
	return '';
}

function storyLayer(t: Words, p: ProductWords): string {
	return (
		RUNS.map((e, k) => run(k, e)).join('') +
		screens(p) +
		flux() +
		themes(t, p) +
		ranking(p) +
		story(t, p) +
		poClick() +
		chat(t, p) +
		landed(t) +
		captions(p) +
		flows()
	);
}

// ─── The scene ───────────────────────────────────────────────────────────────────────────────────────

/** The product film: one scene, its SVG and its length (seconds). */
export function buildProductFilm(t: Words, p: ProductWords): { svg: string; length: number } {
	const first = drawScene(() => intro(t, p));
	if (first.built > LOOP) throw new Error(`product film: the build-up ends at ${first.built} s, after the loop point (${LOOP} s)`);
	const rows = drawScene(backlogRows);
	const told = drawScene(() => storyLayer(t, p));
	if (told.built > OUTRO) throw new Error(`product film: the story runs until ${told.built} s, past its clearing (${OUTRO} s)`);
	if (rows.built > LENGTH) throw new Error(`product film: the backlog moves until ${rows.built} s, past its length (${LENGTH} s)`);
	const held = `<g class="sf-held"${cue({ fx: 'fade', at: 0, dur: 0.01, out: OUTRO, outDur: OUT_DUR })}>${told.shapes}</g>`;
	const svg = `<g class="sf-scene" data-scene="0" data-length="${LENGTH}" data-loop="${LOOP}" data-fx="fade" data-at="0" data-dur="0.4">${first.shapes}${rows.shapes}${held}</g>`;
	return { svg, length: LENGTH };
}
