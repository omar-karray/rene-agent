// The product film: René's story for a Product Owner, the landing's short film (README.md, "The landing"). Six short
// chapters, drawn at build time with the system film's own primitives and cues (./scenes.ts) and played by the same
// player (./player.ts) at its own pace (./timing.ts, PACES.product). Minimal and René-first (the owner, 2026-12-05):
//
// - René is the chip: the model chip (`model`, labelled « René », « self-hosted LLM »), centred and steady in every
//   chapter, René's violet. Under it, the box of the stack it is built with (the LLM server, Postgres + pgvector,
//   storage, Plane): it drops in fast in the opening chapter, then stays, its bricks lighting when the story uses
//   them (Postgres keeps the feedback, the server runs the model, Plane receives the story).
// - On the left, the channels (e-mails, Intake, comments, in-app) arriving into René; to its right, the story, one or
//   two marks per step (ids, themes, a ranking, a story at the PO's gate, an answer).
// - On the right, the machine: the chapter's real graph drawn with the spheres (`tile`), model steps violet, code's
//   grey, the PO's gate white; the node doing the work lights and shows its real name (the add_node names in
//   api/app/graphs/), and the run's token travels the edges. Keep it TRUE to the code, as the system film: ingest.py,
//   analyze.py, prioritize.py, stories.py and assistant.py (main path; the system film draws every branch).
//
// Colour (SystemFilm.astro, .sf-product): the model and what it writes in René's violet (the `ext` kind); code and the
// numbers it computes neutral (`src`, `step`); the Product Owner in white (`po`).
// Words are in ./product-text.ts (and the shared ones in ./text.ts), English and French.

import { HOP, MAX_WORDS, PACES, clock, words as count, type PaceName } from './timing';
import type { Words } from './text';
import type { ProductWords } from './product-text';
import {
	brick,
	call,
	chip,
	cue,
	dot,
	drawScene,
	g,
	header,
	line,
	litTop,
	model,
	onTop,
	r,
	retime,
	text,
	tile,
	token,
	type Cue,
	type Kind,
	type Node,
	type Pt,
	type Step,
} from './scenes';

/** The authored moment each step fires: one every 1.2 authored seconds, so every chapter reads at the same rhythm. */
const A = [1.0, 2.2, 3.4];
/** The feedback ids that run through the whole film: the same messages are kept, grouped, cited and pushed. */
const IDS = ['#128', '#305', '#411', '#517'];
const PO_WORDS_MAX = 8; // a product subtitle is shorter than the system film's (MAX_WORDS): it is read in 2.15 s
/** Present from the chapter's first frame: what stays put from one chapter to the next (the scene itself fades in). */
const STILL: Cue = { fx: 'fade', at: 0, dur: 0.01 };

// ─── The frame: René, its stack, the channels ────────────────────────────────────────────────────────

const CHIP: Pt = [230, 128]; // René's mark, the model chip
const CHIP_W = 52;
const DOOR: Pt = [190, 124]; // where the channels come in (the chip's left corner)
const OUT: Pt = [270, 122]; // where René's work goes out (its right corner)
const STACK_Y = 262;
const STACK_X = [143, 201, 259, 317]; // LLM server, Postgres, storage, Plane
const STACK_KIND: Kind[] = ['ext', 'src', 'src', 'src'];
const [POSTGRES, PLANE] = [1, 3];
const CH_X = 104;
const CH_Y = [86, 114, 142, 170];
/** The story's column, between René and the graph. */
const SX0 = 368;
const SX1 = 536;

/** René: the model chip, labelled « René », its sub-line saying what it is. */
const rene = (t: Words, p: ProductWords, c: Cue) => model(CHIP[0], CHIP[1], { ...t, activeModel: p.selfHosted }, 0, { label: 'René', w: CHIP_W, c });

/** The box under René: the stack it is built with. `drop`: its bricks fall in fast (the opening); otherwise steady. */
function stack(p: ProductWords, drop?: number): string {
	const box: Cue = drop === undefined ? STILL : { fx: 'fade', at: drop - 0.25, dur: 0.3 };
	let s = line([CHIP[0], CHIP[1] + 34], [CHIP[0], 192], 'edge faint', box);
	s += g(`<rect class="zone" x="104" y="192" width="252" height="126" rx="10"/>`, '', box);
	onTop(text(118, 210, p.builtWith, { cls: 'sub', anchor: 'start' }), box);
	p.stack.forEach(([name, sub], i) => {
		const c: Cue = drop === undefined ? STILL : { fx: 'drop', at: drop + i * 0.1, dur: 0.35 };
		s += brick(STACK_X[i], STACK_Y, STACK_KIND[i], { w: 24, h: 16, c });
		onTop(text(STACK_X[i], 289, name, { cls: 'sub stack-t' }) + text(STACK_X[i], 302, sub, { cls: 'sub' }), c);
	});
	return s;
}

/** René thinking: its chip glows while the model works (a model step), violet. */
const thinks = (at: number, next?: number) => litTop(CHIP[0], CHIP[1], 'ext', CHIP_W, 5, at, next);

/** A stack brick lit while the story uses it. */
const useBrick = (i: number, at: number, next?: number) => litTop(STACK_X[i], STACK_Y, STACK_KIND[i], 24, 16, at, next);

/** The four channels on the left, each a small message; quieter once their chapter is told. */
function channels(p: ProductWords, quiet: boolean): string {
	const body = p.channels
		.map(
			(label, i) =>
				`<rect class="chip" x="${CH_X - 12}" y="${CH_Y[i] - 8}" width="24" height="16" rx="3"/>` +
				`<line class="txt thin" x1="${CH_X - 6}" y1="${CH_Y[i]}" x2="${CH_X + 6}" y2="${CH_Y[i]}"/>` +
				text(CH_X - 20, CH_Y[i] + 4, label, { cls: 'sub', anchor: 'end' }),
		)
		.join('');
	return g(body, `k-src${quiet ? ' dim' : ''}`, quiet ? STILL : { fx: 'fade', at: 0.2, dur: 0.4 });
}

/** Every chapter after the opening: René, its stack and the channels, where they were. */
const frame = (t: Words, p: ProductWords, quiet = true) => rene(t, p, STILL) + stack(p) + channels(p, quiet);

// ─── On the right: the chapter's graph ───────────────────────────────────────────────────────────────

const GX = [582, 634, 686]; // the graph's columns
const GY = [100, 162, 224, 286]; // its rows (a row runs left to right, the next back: the run snakes down)

interface GNode {
	id: string; // the real node name
	x: number;
	y: number;
	kind?: Kind;
}
interface Name {
	id: string;
	above?: boolean; // the name above the sphere (default: below)
	text?: string; // shown instead of the id (`fetch_*`)
	x?: number; // centred on this x instead of the node's (a group of nodes)
}
interface Light {
	ids: string[]; // the nodes doing the work at this step
	names?: Name[]; // the names shown (default: the last id's, below)
	via?: string[]; // nodes the run passes through on its way in
	late?: Record<string, number>; // a node lit later in the step (authored seconds after it fires)
}
interface Graph {
	graph: string;
	nodes: GNode[];
	edges: [string, string][];
	lights: Light[]; // one per step of the chapter
	noModel?: boolean;
	run?: { id: string; t: number; leave?: number }[]; // the token's own path, when a step visits nodes in turn
}

/** The panel's spheres: smaller than the docs film's (15, the PO's 18), so a graph fits its narrow column and
 * every lit name stays clear of the next row. */
const orb = (kind?: Kind) => (kind === 'po' ? 12 : 10);

/** The chapter's real graph, on the right, under its name (« ingest graph »). */
function graph(t: Words, e: Graph): string {
	const at = (id: string) => {
		const n = e.nodes.find((m) => m.id === id);
		if (!n) throw new Error(`product film: unknown node ${id} in ${e.graph}`);
		return n;
	};
	const steps = e.lights.length;
	const next = (k: number) => (k + 1 < steps ? A[k + 1] : undefined);
	let s = g(`<line class="divider" x1="550" y1="36" x2="550" y2="330"/>`, '', { fx: 'fade', at: 0, dur: 0.4 });
	onTop(header(566, 50, e.graph, t) + (e.noModel ? text(566, 65, t.noModel, { cls: 'sub', anchor: 'start' }) : ''), { fx: 'fade', at: 0.1 });
	for (const [a, b] of e.edges) {
		const [na, nb] = [at(a), at(b)];
		s += line([na.x, na.y], [nb.x, nb.y], 'edge', { fx: 'fade', at: 0.3 });
	}
	// Each node lights at the step it does the work and goes out when the story moves on.
	const lit = new Map<string, number>();
	e.lights.forEach((l, k) => l.ids.forEach((id) => lit.set(id, k)));
	const late = (k: number, id: string) => e.lights[k].late?.[id] ?? 0;
	e.nodes.forEach((n, i) => {
		const k = lit.get(n.id);
		const node: Node = { id: '', x: n.x, y: n.y, kind: n.kind ?? 'step', rad: orb(n.kind) };
		if (k !== undefined) Object.assign(node, { t: A[k] + late(k, n.id), next: next(k) });
		s += tile(node, 0.15 + i * 0.03);
	});
	// The working node's real name, while its step is told.
	e.lights.forEach((l, k) => {
		const names = l.names ?? [{ id: l.ids[l.ids.length - 1] }];
		for (const nm of names) {
			const n = at(nm.id);
			const rad = orb(n.kind);
			const x = nm.x ?? n.x;
			const y = nm.above ? n.y - rad - 9 : n.y + rad + 15;
			const anchor = nm.x !== undefined ? 'middle' : x < GX[1] - 10 ? 'start' : x > GX[1] + 10 ? 'end' : 'middle';
			const tx = anchor === 'start' ? x - 16 : anchor === 'end' ? x + 16 : x;
			onTop(text(tx, y, nm.text ?? nm.id, { cls: 'lbl mono node lit-name', anchor }), { fx: 'fade', at: A[k] + late(k, nm.id) + 0.05, dur: 0.3, out: next(k) });
		}
	});
	// The run: from working node to working node, through the nodes between on the way.
	let path: { x: number; y: number; t: number; leave?: number }[] = [];
	if (e.run) path = e.run.map((p) => ({ x: at(p.id).x, y: at(p.id).y, t: p.t, leave: p.leave }));
	else
		e.lights.forEach((l, k) => {
			const via = (l.via ?? []).map(at);
			via.forEach((v, m) => {
				const tv = A[k] - HOP + ((m + 1) * HOP) / (via.length + 1);
				path.push({ x: v.x, y: v.y, t: r(tv), leave: r(tv + 0.02) });
			});
			const ns = l.ids.map(at);
			const x = ns.reduce((sum, n) => sum + n.x, 0) / ns.length;
			const y = ns.reduce((sum, n) => sum + n.y, 0) / ns.length;
			path.push({ x, y, t: A[k], leave: k + 1 < steps ? r(A[k + 1] - HOP) : undefined });
		});
	if (path.length > 1) s += token(path);
	return s;
}

/** The edges of a chain of nodes. */
const chainEdges = (ids: string[]): [string, string][] => ids.slice(1).map((id, i) => [ids[i], id]);
/** Nodes laid out in reading order, row after row, each row turning back (the run snakes down the panel). */
function snake(list: [string, Kind?][]): GNode[] {
	return list.map(([id, kind], i) => {
		const row = Math.floor(i / 3);
		const col = row % 2 ? 2 - (i % 3) : i % 3;
		return { id, x: GX[col], y: GY[row], kind };
	});
}

// ─── Small things of the story ───────────────────────────────────────────────────────────────────────

/** A message as René keeps it: a row with its id and a line of text. */
function message(y: number, c: Cue): string {
	return g(
		`<rect class="chat" x="${SX0}" y="${y - 12}" width="${SX1 - SX0}" height="24" rx="6"/>` +
			`<line class="txt" x1="${SX0 + 58}" y1="${y}" x2="${SX1 - 14}" y2="${y}"/>`,
		'',
		c,
	);
}
const ROWS = [90, 120, 150, 180];
/** A feedback id, as code keeps it (neutral). */
const idChip = (x: number, y: number, id: string, c: Cue) => chip(x, y, id, 'src', c, true, 44);
const messages = (c: (i: number) => Cue) => ROWS.map((y, i) => message(y, c(i)) + idChip(SX0 + 29, y, IDS[i], c(i))).join('');

// ─── 0. René (the opening) ──────────────────────────────────────────────────────────────────────────

function opening(t: Words, p: ProductWords): string {
	// René rises and glows while it is named; then the stack it is built with drops in, fast, under it.
	let s = rene(t, p, { fx: 'rise', at: A[0] - HOP - 0.2, dur: 0.6 });
	s += thinks(A[0], A[1]);
	s += stack(p, A[1] - 0.15);
	// On the right, where each chapter's graph will run: René's five graphs, quiet.
	const graphs = ['ingest', 'analyze', 'prioritize', 'stories', 'assistant'];
	s += g(`<line class="divider" x1="550" y1="36" x2="550" y2="330"/>`, '', { fx: 'fade', at: A[1] + 0.3 });
	onTop(text(566, 50, p.graphs, { cls: 'hdr', anchor: 'start' }), { fx: 'fade', at: A[1] + 0.3 });
	graphs.forEach((name, i) => {
		const y = 92 + i * 52;
		const c: Cue = { fx: 'fade', at: A[1] + 0.4 + i * 0.08 };
		s += g(tile({ id: '', x: GX[0], y }, A[1] + 0.4 + i * 0.08), 'dim', c);
		onTop(text(GX[0] + 26, y + 4, name, { cls: 'lbl mono node', anchor: 'start' }), c);
	});
	return s;
}

// ─── 1. Every channel, one inbox (ingest) ───────────────────────────────────────────────────────────

function collect(t: Words, p: ProductWords): string {
	let s = rene(t, p, STILL) + stack(p) + channels(p, false);
	// Every channel into René.
	CH_Y.forEach((y, i) => (s += dot([[CH_X + 14, y], DOOR], A[0] + i * 0.1, 0.5, 'src', 3)));
	// A repeat (the same e-mail again, as a comment) is dropped at René's door; each message is kept once, with its id.
	s += dot([[CH_X + 14, CH_Y[2]], [DOOR[0] - 16, DOOR[1] + 4]], A[1] - HOP, HOP, 'src', 3);
	s += `<circle class="sf-drop" cx="${DOOR[0] - 16}" cy="${DOOR[1] + 4}" r="8"${cue({ fx: 'fade', at: A[1] + 0.02, dur: 0.2, out: A[1] + 0.1 })}/>`;
	ROWS.forEach((y, i) => (s += dot([OUT, [SX0 - 2, y]], A[1] + 0.05 + i * 0.06, 0.3, 'src', 3)));
	s += messages((i) => ({ fx: 'pop', at: A[1] + 0.3 + i * 0.08 }));
	s += useBrick(POSTGRES, A[1] + 0.2);
	return (
		s +
		graph(t, {
			graph: 'ingest',
			noModel: true,
			nodes: [
				{ id: 'fetch_mailpit', x: 564, y: GY[0] },
				{ id: 'fetch_plane_intake', x: 604, y: GY[0] },
				{ id: 'fetch_plane_comments', x: 644, y: GY[0] },
				{ id: 'fetch_storage_drops', x: 684, y: GY[0] },
				...snake([['normalize_messages'], ['drop_duplicates'], ['save_feedback'], ['attribute_relayed'], ['archive_payloads']]).map((n) => ({ ...n, y: n.y + GY[1] - GY[0] })),
			],
			edges: [
				['fetch_mailpit', 'normalize_messages'],
				['fetch_plane_intake', 'normalize_messages'],
				['fetch_plane_comments', 'normalize_messages'],
				['fetch_storage_drops', 'normalize_messages'],
				...chainEdges(['normalize_messages', 'drop_duplicates', 'save_feedback', 'attribute_relayed', 'archive_payloads']),
			],
			lights: [
				{ ids: ['fetch_mailpit', 'fetch_plane_intake', 'fetch_plane_comments', 'fetch_storage_drops'], names: [{ id: 'fetch_mailpit', text: 'fetch_*', x: 624 }] },
				{ ids: ['save_feedback'], via: ['normalize_messages', 'drop_duplicates'] },
			],
		})
	);
}

// ─── 2. René understands (analyze) ──────────────────────────────────────────────────────────────────

function understand(t: Words, p: ProductWords): string {
	let s = frame(t, p) + messages(() => STILL);
	// René reads each message (violet: the model, and what it makes of each one).
	ROWS.forEach((y, i) => {
		s += call(OUT, [SX0 + 50, y - 6], A[0] + i * 0.08);
		s += `<line class="txt ai" x1="${SX0 + 58}" y1="${y}" x2="${SX1 - 14}" y2="${y}"${cue({ fx: 'grow', at: A[0] + 0.2 + i * 0.08, dur: 0.35 })}/>`;
	});
	s += thinks(A[0], A[1]);
	// Themes: code groups the alike (the ids gather), René names them (violet), code finds the one rising.
	const themes: { c: Pt; label: string; rows: number[]; rising?: boolean }[] = [
		{ c: [404, 256], label: t.themeGantt, rows: [0, 2], rising: true },
		{ c: [500, 256], label: p.themeWebhooks, rows: [1] },
	];
	themes.forEach((th, ti) => {
		s += `<ellipse class="theme-ring${th.rising ? ' rising' : ''}" cx="${th.c[0]}" cy="${th.c[1]}" rx="26" ry="18"${cue({ fx: 'fade', at: A[1] + 0.1 })}/>`;
		th.rows.forEach((row, k) => {
			const end: Pt = [th.c[0] + (th.rows.length > 1 ? (k ? 8 : -8) : 0), th.c[1]];
			const path = `${SX0 + 29},${ROWS[row]}@${r(A[1] - HOP + 0.05 * k)} ${end[0]},${end[1]}@${r(A[1] + 0.35 + ti * 0.08)}`;
			s += `<circle class="vec k-${th.rising ? 'step' : 'src'} sf-moving" r="3.5" cx="0" cy="0"${cue({ fx: 'move', path })} data-stay="1"/>`;
			s += `<circle class="vec k-${th.rising ? 'step' : 'src'} sf-still-only" r="3.5" cx="${end[0]}" cy="${end[1]}"/>`;
		});
		onTop(text(th.c[0], th.c[1] + 33, th.label, { cls: 'sub model-t' }), { fx: 'fade', at: A[1] + 0.55 + ti * 0.08 });
		onTop(text(th.c[0], th.c[1] + 47, th.rows.map((row) => IDS[row]).join(' · '), { cls: 'sub mono' }), { fx: 'fade', at: A[1] + 0.65 });
	});
	s += call(OUT, [themes[0].c[0], themes[0].c[1] - 20], A[1] + 0.45);
	s += thinks(A[1] + 0.45);
	const rg = themes[0].c;
	s += g(`<path class="rise-arrow" d="M${rg[0] + 34},${rg[1] - 4} l0,-20 m-5,5 l5,-5 l5,5"/>`, '', { fx: 'pop', at: A[1] + 0.8 });
	return (
		s +
		graph(t, {
			graph: 'analyze',
			nodes: snake([
				['load_unread_feedback'],
				['read_feedback', 'ext'],
				['embed_feedback'],
				['assign_to_themes'],
				['group_new_themes'],
				['name_themes', 'ext'],
				['save_themes'],
				['plan_requests'],
				['match_to_backlog', 'ext'],
				['write_requests', 'ext'],
				['save_requests'],
			]),
			edges: chainEdges(['load_unread_feedback', 'read_feedback', 'embed_feedback', 'assign_to_themes', 'group_new_themes', 'name_themes', 'save_themes', 'plan_requests', 'match_to_backlog', 'write_requests', 'save_requests']),
			lights: [
				{ ids: ['read_feedback'] },
				{ ids: ['group_new_themes', 'name_themes'], names: [{ id: 'group_new_themes', above: true }, { id: 'name_themes' }], via: ['embed_feedback', 'assign_to_themes'] },
			],
		})
	);
}

// ─── 3. Ranked, with reasons (prioritize) ───────────────────────────────────────────────────────────

function prioritize(t: Words, p: ProductWords): string {
	let s = frame(t, p);
	const ys = [84, 158, 232];
	const scores = ['42.0', '18.5', '6.2'];
	const bars = [128, 56, 19];
	ys.forEach((y, i) => {
		// The requests, as René wrote them (violet).
		onTop(text(SX0 + 16, y, p.requests[i], { cls: 'sub model-t strong-t', anchor: 'start' }), { fx: 'fade', at: 0.3 + i * 0.05 });
		// René judges impact and effort: words and levels, never a number it computed.
		s += call(OUT, [SX0 + 10, y - 4], A[0] + i * 0.08);
		onTop(text(SX0 + 16, y + 16, p.judged[i], { cls: 'sub model-t', anchor: 'start' }), { fx: 'pop', at: A[0] + 0.2 + i * 0.08 });
		// Code computes: the RICE score and the rank (neutral).
		onTop(text(SX0, y, String(i + 1), { cls: 'sub mono', anchor: 'start' }) + text(SX1, y, scores[i], { cls: 'sub mono', anchor: 'end' }), {
			fx: 'fade',
			at: A[1] + 0.1 + i * 0.1,
		});
		s += `<rect class="bar" x="${SX0 + 16}" y="${y + 24}" width="${bars[i]}" height="5" rx="2"${cue({ fx: 'grow', at: A[1] + 0.15 + i * 0.1, dur: 0.4 })}/>`;
	});
	s += thinks(A[0], A[1]);
	// Why: René writes the rank's rationale from the computed facts (violet), with its evidence (the ids, neutral).
	s += call(OUT, [SX0 + 16, ys[0] + 40], A[2]);
	s += `<path class="scribble" d="M${SX0 + 16},${ys[0] + 42} q10,-5 20,0 t20,0 t20,0"${cue({ fx: 'draw', at: A[2] + 0.15, dur: 0.5 })} pathLength="1"/>`;
	onTop(text(SX1, ys[0] + 45, `${IDS[0]} · ${IDS[2]}`, { cls: 'sub mono', anchor: 'end' }), { fx: 'fade', at: A[2] + 0.5 });
	s += thinks(A[2]);
	return (
		s +
		graph(t, {
			graph: 'prioritize',
			nodes: snake([
				['load_requests'],
				['select_evidence'],
				['assess_impact', 'ext'],
				['score_rice'],
				['propose_moscow', 'ext'],
				['rank_requests'],
				['explain_ranks', 'ext'],
				['save_scores'],
			]),
			edges: chainEdges(['load_requests', 'select_evidence', 'assess_impact', 'score_rice', 'propose_moscow', 'rank_requests', 'explain_ranks', 'save_scores']),
			lights: [
				{ ids: ['assess_impact'], via: ['load_requests', 'select_evidence'] },
				{ ids: ['score_rice', 'rank_requests'], names: [{ id: 'score_rice', above: true }, { id: 'rank_requests' }] },
				{ ids: ['explain_ranks'] },
			],
		})
	);
}

// ─── 4. A story, then your call (stories) ───────────────────────────────────────────────────────────

function write(t: Words, p: ProductWords): string {
	let s = frame(t, p);
	const [x0, y0, w, h] = [SX0, 46, SX1 - SX0, 128];
	const gate: Pt = [452, 252];
	const wait: Pt = [gate[0], gate[1] - 36];
	const plane: Pt = [STACK_X[PLANE], STACK_Y - 22];
	// René drafts the story (violet), resting on the ids of its feedback (neutral).
	s += call(OUT, [x0, y0 + 30], A[0]);
	s += g(
		`<rect class="card ai" x="${x0}" y="${y0}" width="${w}" height="${h}" rx="10"/>` +
			text(x0 + 14, y0 + 24, t.userStory, { cls: 'lbl model-t', anchor: 'start' }) +
			[0, 1].map((i) => `<line class="txt" x1="${x0 + 14}" y1="${y0 + 44 + i * 14}" x2="${x0 + (i ? 110 : w - 14)}" y2="${y0 + 44 + i * 14}"/>`).join('') +
			text(x0 + 14, y0 + 86, 'Given · When · Then', { cls: 'sub mono model-t', anchor: 'start' }),
		'',
		{ fx: 'rise', at: A[0] + 0.05 },
	);
	s += idChip(x0 + 38, y0 + 108, IDS[0], { fx: 'pop', at: A[0] + 0.35 }) + idChip(x0 + 88, y0 + 108, IDS[1], { fx: 'pop', at: A[0] + 0.42 });
	s += thinks(A[0], A[1]);
	// Your call: the run stops and waits for the Product Owner (white). Nothing goes to Plane without them.
	s += `<ellipse class="gate-ring" cx="${gate[0]}" cy="${gate[1]}" rx="30" ry="19"${cue({ fx: 'fade', at: A[1] - HOP })}/>`;
	s += `<ellipse class="gate-ring" cx="${gate[0]}" cy="${gate[1]}" rx="30" ry="19"${cue({ fx: 'fade', at: A[1], dur: 0.3, out: A[2], breathe: true })}/>`;
	onTop(text(gate[0], gate[1] + 4, 'PO', { cls: 'lbl po-t' }), { fx: 'fade', at: A[1] - HOP, out: A[2] - HOP });
	onTop(text(gate[0], gate[1] + 38, 'interrupt()', { cls: 'lbl mono po-t' }), { fx: 'fade', at: A[1] + 0.05 });
	onTop(text(gate[0], gate[1] + 53, p.waitsForYou, { cls: 'sub po-t' }), { fx: 'fade', at: A[1] + 0.1, out: A[2] - HOP });
	// The story travels to the gate, waits for the PO's decision, and only then goes down into Plane.
	const path = [`${gate[0]},${y0 + h}@${r(A[1] - HOP)}`, `${wait[0]},${wait[1]}@${A[1]}`, `${wait[0]},${wait[1]}@${r(A[2] - 0.05)}`, `${plane[0]},${plane[1]}@${r(A[2] + 0.35)}`].join(' ');
	s += `<rect class="mini-card k-ext sf-moving" x="-9" y="-6" width="18" height="12" rx="2"${cue({ fx: 'move', path })}/>`;
	s += g(
		`<circle class="po-badge" cx="${gate[0]}" cy="${gate[1]}" r="11"/><path class="tick po" d="M${gate[0] - 6},${gate[1]} l4,4 l8,-9"/>` +
			text(gate[0], gate[1] + 53, t.approved, { cls: 'sub po-t' }),
		'',
		{ fx: 'pop', at: A[2] - HOP },
	);
	s += useBrick(PLANE, A[2] + 0.35);
	return (
		s +
		graph(t, {
			graph: 'stories',
			nodes: [
				...snake([['load_request'], ['draft', 'ext'], ['invest_critic', 'ext'], ['estimate', 'ext'], ['review', 'po'], ['approve', 'po'], ['push_to_plane'], ['export']]).map((n) => ({ ...n, y: n.y + 14 })),
				{ id: 'revise', x: GX[2], y: GY[0] - 38, kind: 'ext' },
			],
			edges: [...chainEdges(['load_request', 'draft', 'invest_critic', 'estimate', 'review', 'approve', 'push_to_plane', 'export']), ['invest_critic', 'revise']],
			lights: [{ ids: ['draft'], via: ['load_request'] }, { ids: ['review'], via: ['invest_critic', 'estimate'] }, { ids: ['push_to_plane'], via: ['approve'] }],
		})
	);
}

// ─── 5. Ask René (assistant) ────────────────────────────────────────────────────────────────────────

function ask(t: Words, p: ProductWords): string {
	let s = frame(t, p);
	// The question (the PO's: white).
	const qw = t.question.length * 6.6 + 26;
	s += g(`<rect class="bubble q" x="${r(SX1 - qw)}" y="40" width="${r(qw)}" height="28" rx="14"/>` + text(SX1 - 13, 58, t.question, { cls: 'bubble-t', anchor: 'end' }), '', {
		fx: 'pop',
		at: A[0] - 0.15,
	});
	s += dot([[SX1 - qw, 54], OUT], A[0] + 0.05, 0.4, 'po', 3);
	// René picks one of its tools; code runs it against René's own data, in Postgres (neutral)...
	const db: Pt = [STACK_X[POSTGRES] + 14, STACK_Y - 26];
	s += line(OUT, db, 'beam db', { fx: 'fade', at: A[1] - 0.05, dur: 0.2, out: A[1] + 0.3 });
	s += dot([OUT, db, OUT], A[1], 0.45, 'src', 3);
	s += useBrick(POSTGRES, A[1]);
	// ...and answers (violet: written by the model), citing the feedback ids it rests on; code checks each one.
	s += call(OUT, [SX0, 120], A[1] + 0.4);
	s += thinks(A[1]);
	s += g(
		`<rect class="bubble a" x="${SX0}" y="92" width="${SX1 - SX0}" height="84" rx="14"/>` +
			text(SX0 + 14, 116, `${t.themeGantt} ↑`, { cls: 'bubble-t', anchor: 'start' }) +
			`<line class="txt" x1="${SX0 + 14}" y1="132" x2="${SX1 - 30}" y2="132"/>`,
		'',
		{ fx: 'pop', at: A[1] + 0.5 },
	);
	s += idChip(SX0 + 38, 156, IDS[0], { fx: 'pop', at: A[1] + 0.65 }) + idChip(SX0 + 88, 156, IDS[2], { fx: 'pop', at: A[1] + 0.72 });
	s += g(`<path class="tick" d="M${SX0 + 4},196 l4,4 l8,-9"/>` + text(SX0 + 22, 202, t.idsChecked, { cls: 'sub', anchor: 'start' }), '', { fx: 'pop', at: A[1] + 0.9 });
	const T = A[1];
	return (
		s +
		graph(t, {
			graph: 'assistant',
			nodes: [
				{ id: 'prepare', x: GX[0], y: GY[0] },
				{ id: 'agent', x: GX[1], y: GY[0], kind: 'ext' },
				{ id: 'answer', x: GX[2], y: GY[0], kind: 'ext' },
				{ id: 'tools', x: GX[1], y: GY[1] },
			],
			edges: [
				['prepare', 'agent'],
				['agent', 'answer'],
				['agent', 'tools'],
			],
			lights: [{ ids: ['prepare'] }, { ids: ['tools', 'answer'], names: [{ id: 'tools' }, { id: 'answer' }], late: { answer: 0.5 } }],
			// The agent asks for a tool, code runs it, the agent reads the result and answers.
			run: [
				{ id: 'prepare', t: A[0], leave: r(T - HOP) },
				{ id: 'agent', t: r(T - 0.12), leave: r(T - 0.1) },
				{ id: 'tools', t: T, leave: r(T + 0.25) },
				{ id: 'agent', t: r(T + 0.35), leave: r(T + 0.37) },
				{ id: 'answer', t: r(T + 0.5) },
			],
		})
	);
}

// ─── The film ────────────────────────────────────────────────────────────────────────────────────────

/** The chapters, in order. */
export const PRODUCT_CHAPTERS = ['rene', 'collect', 'understand', 'prioritize', 'write', 'ask'] as const;
const DRAW = [opening, collect, understand, prioritize, write, ask];
/** What fires at each step (the colour of its name in the subtitle): violet the model, grey code, white the PO. */
const KINDS: Kind[][] = [
	['ext', 'src'],
	['src', 'step'],
	['ext', 'step'],
	['ext', 'step', 'ext'],
	['ext', 'po', 'step'],
	['po', 'ext'],
];

/** The drawing sits a little lower in the frame, so it is centred in it (the stage is the system film's, 720 × 400). */
const LIFT = 26;

/** One chapter of the product film, numbered `as`: its SVG, its steps on the real clock and its length. */
export function buildProductScene(t: Words, p: ProductWords, i: number, as = i, pace: PaceName = 'product'): { svg: string; steps: Step[]; length: number } {
	const { shapes, built } = drawScene(() => DRAW[i](t, p));
	const texts = p.chapterList[i].steps;
	const kinds = KINDS[i];
	if (texts.length !== kinds.length) throw new Error(`product film: chapter ${PRODUCT_CHAPTERS[i]} has ${texts.length} step texts for ${kinds.length} steps`);
	for (const [label, words] of texts)
		if (count(words) > Math.min(MAX_WORDS, PO_WORDS_MAX)) throw new Error(`product film: the step "${label}" (${PRODUCT_CHAPTERS[i]}) has ${count(words)} words, more than ${PO_WORDS_MAX}`);
	const real = clock(A.slice(0, kinds.length), built, PACES[pace]);
	const steps = texts.map(([label, words], k) => ({ label, text: words, kind: kinds[k], ...real.steps[k] }));
	const length = Math.round(real.length * 10) / 10;
	const svg = `<g class="sf-scene" data-scene="${as}" data-length="${length}" data-fx="fade" data-at="0" data-dur="0.4"><g transform="translate(0,${LIFT})">${retime(shapes, real, PACES[pace].DUR_CAP)}</g></g>`;
	return { svg, steps, length };
}
