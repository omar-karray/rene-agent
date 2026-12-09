// The product film: the landing's film (README.md, "The landing"). One continuous scene of about 35 s that shows the
// system as a whole, how René is built and what it does, following the demo's scenario, then fades and plays again.
// Drawn at build time with the system film's primitives and cues (./scenes.ts) and played by the same player
// (./player.ts). The owner, 2026-12-05: « the main animation in the centre, well worked; the stack as little cubes
// stacked under René; use the left and the right; no graphs: show the console, the web app and Plane; no steps at
// the bottom; the system as a whole, how René is built, then all the interactions, following the scenario ».
//
// The layout, on a stage wider than the docs film's (PRODUCT_VIEW):
// - Centre, René: the model chip (`model`), larger, named « René » over its sub-line; its top lights while the model
//   works (no orbit or halo around it: the owner, 2026-12-05). Under it, the stack it is built with, as slabs in the
//   chip's style stacked in one column (its graphs, the LLM server, Postgres + pgvector, storage), dropping in at the
//   start; a slab lights when the story uses it (the « LLM server » one whenever the model works).
//   René sits midway between the channels and the frames, so it reads as the centre of the composition.
// - Left, what comes in: the four channels (e-mails, Intake, comments, in-app), wired to René's left corner.
// - Right, where it shows up: three minimal product frames on one bus from René's right corner: the developer
//   console (a run per graph, its steps lighting as pips, the step's real node name beside them: no node graph), the
//   PO's web app (its real screens and words: Flux, Analyse, Priorisation, Stories, the chat) and Plane (the
//   backlog, where the approved story lands).
// - A caption of a few words under the stack, one per moment, and a quiet legend of the colours, bottom left.
//
// The scenario, on the real clock (no subtitles to hold, so the scene is authored directly in seconds; no
// ./timing.ts clock): René and its stack (0–1.5), collect (1.5: the first message rides in), understand (6.3),
// prioritize (11.5), write and the PO's approval (16.7), ask René (24.7), the whole system held (30–35). Keep it
// TRUE to the code: the console's node names are the add_node names of the graph modules in api/app/ (ingest, analyze, prioritize,
// stories, assistant; main path), the web app's words those of web/lib/i18n/.
//
// Colour (SystemFilm.astro, .sf-product): René and what it writes in René's violet (`ext`); code and its numbers
// neutral (`src`, `step`); the Product Owner in white (`po`). Evidence ids travel with the work: the same four
// feedback ids from the channels to the themes, the story, Plane and the chat's answer.
// Reduced motion: the markup is the final frame, which shows the whole system: René on its stack, the channels, every
// console run done, the story sent to Plane, and the chat's answer with its ids.
// Words are in ./product-text.ts (and the shared ones in ./text.ts), English and French.

import { words as count } from './timing';
import type { Words } from './text';
import type { ProductWords } from './product-text';
import { box, cue, drawScene, footprint, g, line, litTop, model, onTop, r, text, type Cue, type Kind, type Pt } from './scenes';

/** The product film's stage, wider than the docs film's (720 × 400): the landing gives it the full width. 960 units
 * wide, so at 1440 px (a 1344 px film) one unit is 1.4 px and the frames' smallest text (10 units) is 14 px. */
export const PRODUCT_VIEW = { w: 960, h: 480 };
/** Its length in seconds; then the player fades it out and plays it again. */
const LENGTH = 35;
/** A caption is a few words near the action: at most this many, or the build fails. */
const CAPTION_WORDS_MAX = 8;
/** The feedback ids that run through the whole film: kept, grouped, cited, pushed, quoted. */
const IDS = ['#128', '#305', '#411', '#517'];
const STORY_IDS = [IDS[0], IDS[2]];
const PLANE_REF = 'CAD-58';

const C = 0.8660254; // the isometric view's cos 30° (./scenes.ts)
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const fade = (at: number, out?: number, dur = 0.35): Cue => ({ fx: 'fade', at, dur, out });
const pop = (at: number, out?: number): Cue => ({ fx: 'pop', at, dur: 0.35, out });

// ─── Where things sit ────────────────────────────────────────────────────────────────────────────────

const CX = 380; // René's chip: midway between the channels' icons (x 152) and the frames (x 618)
const CY = 172;
const CHIP_W = 84;
const HALF = CHIP_W * C; // half the chip's width on screen
const DOOR: Pt = [r(CX - HALF - 8), CY]; // where the channels come in
const EXIT: Pt = [r(CX + HALF + 8), CY]; // where René's work goes out
/** The stack, top to bottom: its graphs (code), the LLM server (the model's), Postgres, storage. */
const SLAB_W = 66;
const SLAB_H = 13;
const SLAB_Y = [232, 262, 292, 322];
const SLAB_KIND: Kind[] = ['step', 'ext', 'src', 'src'];
const [, SERVER, POSTGRES, STORAGE] = [0, 1, 2, 3];
/** The channels, on the left. */
const ICON_X = 140;
const CH_Y = [112, 152, 192, 232];
/** The frames, on the right, on one bus from René. */
const BUS = 592;
const FX = 618;
const FW = 326;
const CON = { x: FX, y: 34, h: 116 }; // the developer console
const APP = { x: FX, y: 176, h: 190 }; // the PO's web app
const PLN = { x: FX, y: 388, h: 84 }; // Plane
const CAPTION_Y = 408;

// ─── Small marks ─────────────────────────────────────────────────────────────────────────────────────

/** A dot (or any mark drawn at the origin) travelling along points, its time spread by distance. */
function travel(points: Pt[], at: number, dur: number, body: string, cls: string, stay = false): string {
	const legs = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
	const total = legs.reduce((a, b) => a + b, 0) || 1;
	let t = at;
	const path = points.map(([x, y], i) => {
		if (i) t += (legs[i - 1] / total) * dur;
		return `${r(x)},${r(y)}@${Math.round(t * 100) / 100}`;
	});
	return `<g class="${cls} sf-moving"${cue({ fx: 'move', path: path.join(' ') })}${stay ? ' data-stay="1"' : ''}>${body}</g>`;
}
const dotMark = (kind: Kind, rad = 3.5) => `<circle class="sf-dot k-${kind}" r="${rad}" cx="0" cy="0"/>`;
const flow = (points: Pt[], at: number, dur: number, kind: Kind, rad = 3.5) => travel(points, at, dur, dotMark(kind, rad), '');

/** A feedback id as code keeps it: a small neutral pill. Centred on (x, y). */
const ID_W = 40; // an id pill's width (its text is the frames' smallest: 10 units)
function idTag(x: number, y: number, id: string, c?: Cue): string {
	return g(`<rect class="idc" x="${r(x - ID_W / 2)}" y="${r(y - 8)}" width="${ID_W}" height="16" rx="8"/>` + text(x, y + 3.5, id, { cls: 'idc-t mono' }), '', c);
}
/** An id riding along a path (the evidence travelling with the work). */
const idRide = (points: Pt[], id: string, at: number, dur: number) =>
	travel(points, at, dur, `<rect class="idc" x="${-ID_W / 2}" y="-8" width="${ID_W}" height="16" rx="8"/>` + text(0, 3.5, id, { cls: 'idc-t mono' }), '');

/** A line of text as the product shows it, without the words: neutral (a customer's) or violet (René's). */
const bar = (x1: number, x2: number, y: number, cls: string, c?: Cue) =>
	`<line class="${cls}" x1="${r(x1)}" y1="${r(y)}" x2="${r(x2)}" y2="${r(y)}"${cue(c)}/>`;

/** A small tick (done, checked). */
const tick = (x: number, y: number, cls = 'tick') => `<path class="${cls}" d="M${r(x - 4)},${r(y)} l3,3 l6,-7"/>`;

/** A product frame: its outline, its title bar and the words in it (`title`, svg). */
function frame(f: { x: number; y: number; h: number }, title: string, at: number): string {
	return g(
		`<rect class="frame" x="${f.x}" y="${f.y}" width="${FW}" height="${f.h}" rx="9"/>` +
			`<line class="frame-rule" x1="${f.x}" y1="${f.y + 24}" x2="${f.x + FW}" y2="${f.y + 24}"/>` +
			title,
		'',
		{ fx: 'rise', at, dur: 0.5 },
	);
}

// ─── René and its stack ──────────────────────────────────────────────────────────────────────────────

/** What the story asks of each slab (lit faces) and of the chip (lit top), collected while the timeline is written
 * and drawn with the tower, so an upper slab still hides the slab under it. */
const slabLights: string[][] = [[], [], [], []];
const chipLights: string[] = [];

/** A slab of the stack lit from `at` to `until`: its two front faces and its top, breathing. */
function useSlab(k: number, at: number, until: number) {
	const [x, y, w, h] = [CX, SLAB_Y[k], SLAB_W, SLAB_H];
	const [, b0, c0, d0] = footprint(x, y, w, w, 0);
	const [a1, b1, c1, d1] = footprint(x, y, w, w, h);
	const p = (list: Pt[]) => list.map(([px, py]) => `${r(px)},${r(py)}`).join(' ');
	slabLights[k].push(
		`<g class="k-${SLAB_KIND[k]}"${cue({ fx: 'fade', at, dur: 0.3, out: until, breathe: true })}>` +
			`<polygon class="hl" points="${p([d0, c0, c1, d1])}"/><polygon class="hl" points="${p([c0, b0, b1, c1])}"/><polygon class="hl" points="${p([a1, b1, c1, d1])}"/></g>`,
	);
}

/** René thinking: the chip's top lit and breathing, the LLM server under it at work. */
function thinks(at: number, until: number) {
	chipLights.push(litTop(CX, CY, 'ext', CHIP_W, 5, at, until));
	useSlab(SERVER, at, until);
}

/** The tower: the slabs from the bottom up (each hides the back of the one under it), then René's chip on top. */
function tower(t: Words, p: ProductWords): string {
	let s = '';
	for (let k = SLAB_Y.length - 1; k >= 0; k--) {
		const c: Cue = { fx: 'drop', at: 0.45 + (SLAB_Y.length - 1 - k) * 0.1, dur: 0.4 };
		s += g(box(CX, SLAB_Y[k], SLAB_W, SLAB_W, SLAB_H), `sf-brick k-${SLAB_KIND[k]}`, c) + slabLights[k].join('');
		const [name, sub] = p.stack[k];
		onTop(
			`<text class="stack-t" x="${r(CX + SLAB_W * C + 12)}" y="${SLAB_Y[k] - 2}">${esc(name)}<tspan class="stack-sub mono" dx="6">${esc(sub)}</tspan></text>`,
			{ fx: 'fade', at: c.at! + 0.15, dur: 0.3 },
		);
	}
	s += model(CX, CY, t, 0, { w: CHIP_W, c: { fx: 'rise', at: 0.1, dur: 0.6 }, bare: true });
	s += chipLights.join('');
	onTop(text(CX, CY - 84, 'René', { cls: 'hero-t' }) + text(CX, CY - 65, p.selfHosted, { cls: 'hero-sub' }), { fx: 'rise', at: 0.2, dur: 0.6 });
	return s;
}

// ─── Left: the channels ──────────────────────────────────────────────────────────────────────────────

/** The four channels' small marks: an envelope, a ticket, a comment, an app window. Centred on (x, y). */
function icon(i: number, x: number, y: number): string {
	const rim = `<rect class="icon" x="${x - 12}" y="${y - 8}" width="24" height="16" rx="3"/>`;
	if (i === 0) return rim + `<path class="icon-l" d="M${x - 12},${y - 7} l12,8 l12,-8"/>`;
	if (i === 1) return rim + `<line class="icon-l" x1="${x - 4}" y1="${y - 8}" x2="${x - 4}" y2="${y + 8}" stroke-dasharray="2 2"/>`;
	if (i === 2) return `<path class="icon" d="M${x - 12},${y - 8} h24 a3,3 0 0 1 3,3 v8 a3,3 0 0 1 -3,3 h-14 l-5,4 v-4 h-5 a3,3 0 0 1 -3,-3 v-8 a3,3 0 0 1 3,-3 z"/>`;
	return rim + `<line class="icon-l" x1="${x - 12}" y1="${y - 3}" x2="${x + 12}" y2="${y - 3}"/>`;
}

function channels(p: ProductWords): string {
	let s = '';
	p.channels.forEach((label, i) => {
		const y = CH_Y[i];
		s += g(icon(i, ICON_X, y), 'k-src', fade(0.85 + i * 0.06));
		onTop(text(ICON_X - 22, y + 4, label, { cls: 'side-t', anchor: 'end' }), fade(0.85 + i * 0.06));
	});
	onTop(text(ICON_X - 22, CH_Y[0] - 30, p.feedback, { cls: 'surface-t', anchor: 'end' }), fade(0.85));
	return s;
}

// ─── Right: the console ──────────────────────────────────────────────────────────────────────────────

interface Run {
	graph: string;
	steps: [string, Kind, number][]; // node name, who does it, when it lights
	done: number; // when the run ends (its tick)
	wait?: [number, number]; // the stories run waits for the PO: from, until
}
const PIP_X = CON.x + 88;
const STEP_X = CON.x + 198;

/** One run of the console: the graph's name, one pip per step lighting in turn (and staying lit), the step at work
 * named beside them, then a tick. A model step's pip is violet, code's grey, the PO's white. */
function run(k: number, e: Run): string {
	const y = CON.y + 40 + k * 15;
	const start = e.steps[0][2] - 0.3;
	let s = g(text(CON.x + 14, y + 3, e.graph, { cls: 'con-t mono', anchor: 'start' }) + e.steps.map((_, j) => `<circle class="pip" cx="${PIP_X + j * 10}" cy="${y}" r="3"/>`).join(''), 'k-src', fade(start));
	e.steps.forEach(([name, kind, at], j) => {
		const next = j + 1 < e.steps.length ? e.steps[j + 1][2] : e.done;
		const x = PIP_X + j * 10;
		s += `<circle class="pip-on k-${kind}" cx="${x}" cy="${y}" r="3"${cue(pop(at))}/>`;
		s += `<circle class="pip-ring k-${kind}" cx="${x}" cy="${y}" r="6"${cue({ fx: 'fade', at, dur: 0.2, out: next, breathe: kind === 'po' })}/>`;
		onTop(text(STEP_X, y + 3, name, { cls: `con-step mono${kind === 'ext' ? ' model-t' : kind === 'po' ? ' po-t' : ''}`, anchor: 'start' }), { fx: 'fade', at, dur: 0.15, out: next - 0.2 });
	});
	if (e.wait) onTop(text(STEP_X + 46, y + 3, 'interrupt()', { cls: 'con-step mono po-t', anchor: 'start' }), fade(e.wait[0] + 0.1, e.wait[1] - 0.2, 0.25));
	s += g(tick(CON.x + FW - 16, y, 'tick'), '', pop(e.done));
	return s;
}

const RUNS: Run[] = [
	{
		graph: 'ingest',
		steps: [
			['fetch_*', 'src', 1.9],
			['normalize_messages', 'step', 2.45],
			['drop_duplicates', 'step', 3.0],
			['save_feedback', 'step', 3.5],
			['attribute_relayed', 'step', 4.0],
			['archive_payloads', 'step', 4.4],
		],
		done: 5.0,
	},
	{
		graph: 'analyze',
		steps: [
			['load_unread_feedback', 'step', 6.6],
			['read_feedback', 'ext', 6.9],
			['embed_feedback', 'step', 7.8],
			['assign_to_themes', 'step', 8.1],
			['group_new_themes', 'step', 8.4],
			['name_themes', 'ext', 8.7],
			['save_themes', 'step', 9.2],
			['plan_requests', 'step', 9.5],
			['match_to_backlog', 'ext', 9.8],
			['write_requests', 'ext', 10.2],
			['save_requests', 'step', 10.7],
		],
		done: 11.0,
	},
	{
		graph: 'prioritize',
		steps: [
			['load_requests', 'step', 11.7],
			['select_evidence', 'step', 12.0],
			['assess_impact', 'ext', 12.3],
			['score_rice', 'step', 13.5],
			['propose_moscow', 'ext', 13.8],
			['rank_requests', 'step', 14.4],
			['explain_ranks', 'ext', 14.8],
			['save_scores', 'step', 15.8],
		],
		done: 16.1,
	},
	{
		graph: 'stories',
		steps: [
			['load_request', 'step', 16.9],
			['draft', 'ext', 17.2],
			['invest_critic', 'ext', 17.8],
			['estimate', 'ext', 18.4],
			['review', 'po', 19.1],
			['approve', 'po', 22.1],
			['push_to_plane', 'step', 22.5],
			['export', 'step', 23.3],
		],
		done: 23.6,
		wait: [19.1, 22.1],
	},
	{
		graph: 'assistant',
		steps: [
			['prepare', 'step', 26.4],
			['agent', 'ext', 26.8],
			['tools', 'step', 27.4],
			['answer', 'ext', 28.3],
		],
		done: 29.1,
	},
];

function consoleFrame(p: ProductWords): string {
	const title = text(CON.x + 14, CON.y + 16, 'Console', { cls: 'frame-t', anchor: 'start' }) + text(CON.x + 78, CON.y + 16, 'Runs', { cls: 'nav-t', anchor: 'start' });
	onTop(text(CON.x, CON.y - 8, p.surfaces[1], { cls: 'surface-t', anchor: 'start' }), fade(1.0));
	return frame(CON, title, 1.0) + RUNS.map((e, k) => run(k, e)).join('');
}

// ─── Right: the web app ──────────────────────────────────────────────────────────────────────────────

const AX = APP.x;
const AY = APP.y;
/** Its screens, as the menu names them, and when each is on screen (the last stays). */
const SCREENS: [number, number | undefined][] = [
	[1.2, 8.5],
	[8.5, 11.8],
	[11.8, 17.0],
	[17.0, undefined],
];

/** The web app's title bar: the product's name and its menu, the current screen in white and underlined. */
function appBar(p: ProductWords): string {
	let s = text(AX + 14, AY + 16, 'René', { cls: 'frame-t', anchor: 'start' });
	let x = AX + 62;
	p.nav.forEach((label, i) => {
		const w = label.length * 4.9; // about the label's width at 10.5 units (Plex Sans)
		s += text(x, AY + 16, label, { cls: 'nav-t', anchor: 'start' });
		const [at, out] = SCREENS[i];
		onTop(
			text(x, AY + 16, label, { cls: 'nav-t on', anchor: 'start' }) + `<line class="nav-on" x1="${r(x)}" y1="${AY + 24}" x2="${r(x + w)}" y2="${AY + 24}"/>`,
			fade(at, out, 0.25),
		);
		x += w + 14;
	});
	return s;
}

/** Flux: the feedback as it arrives (neutral, the customer's words), then René's reading under each (violet). */
function flux(): string {
	let s = '';
	IDS.forEach((id, k) => {
		const y = AY + 46 + k * 32;
		s += g(idTag(AX + 34, y, id) + bar(AX + 64, AX + FW - 18 - k * 14, y, 'txt-n'), '', { fx: 'pop', at: 3.65 + k * 0.25, dur: 0.35, out: 8.4 });
		s += bar(AX + 64, AX + 196 - k * 12, y + 11, 'txt-ai', { fx: 'grow', at: 7.55 + k * 0.15, dur: 0.4, out: 8.4 });
	});
	return s;
}

/** Analyse: the themes. Code groups the ids first (neutral), René names each group (violet), code flags the rising. */
function themes(t: Words, p: ProductWords): string {
	const out = 11.7;
	let s = g(`<rect class="pane" x="${AX + 14}" y="${AY + 38}" width="${FW - 28}" height="64" rx="7"/>` + `<rect class="pane" x="${AX + 14}" y="${AY + 110}" width="${FW - 28}" height="46" rx="7"/>`, '', fade(8.6, out));
	s += [IDS[0], IDS[2], IDS[3]].map((id, i) => idTag(AX + 46 + i * 46, AY + 84, id, pop(8.8 + i * 0.06, out))).join('');
	s += idTag(AX + 46, AY + 142, IDS[1], pop(8.9, out));
	onTop(text(AX + 28, AY + 60, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }), fade(9.2, out));
	onTop(text(AX + 28, AY + 128, t.themeWebhooks, { cls: 'app-ai strong', anchor: 'start' }), fade(9.35, out));
	s += g(`<path class="rise" d="M${AX + FW - 92},${AY + 62} v-12 m-4,4 l4,-4 l4,4"/>` + text(AX + FW - 82, AY + 60, p.rising, { cls: 'app-n', anchor: 'start' }), '', pop(9.6, out));
	return s;
}

/** Priorisation: René's requests and judgements (violet), code's rank, RICE score and bar (neutral), then René's
 * reason for the first, with its ids. */
function ranking(p: ProductWords): string {
	const out = 16.9;
	const scores = ['42.0', '18.5', '6.2'];
	const widths = [96, 42, 14];
	let s = '';
	onTop(text(AX + FW - 18, AY + 42, 'RICE', { cls: 'app-n mono', anchor: 'end' }), fade(11.9, out));
	p.requests.forEach((title, k) => {
		const y = AY + 62 + k * 42;
		onTop(text(AX + 34, y, title, { cls: 'app-ai strong', anchor: 'start' }), fade(12.0 + k * 0.1, out));
		onTop(text(AX + 34, y + 14, p.judged[k], { cls: 'app-ai small', anchor: 'start' }), fade(12.9 + k * 0.15, out));
		onTop(text(AX + 18, y, String(k + 1), { cls: 'app-n mono', anchor: 'start' }) + text(AX + FW - 18, y, scores[k], { cls: 'app-n mono', anchor: 'end' }), fade(14.1 + k * 0.12, out));
		s += `<rect class="score" x="${AX + FW - 18 - widths[k]}" y="${y + 9}" width="${widths[k]}" height="4" rx="2"${cue({ fx: 'grow', at: 14.15 + k * 0.12, dur: 0.45, out })}/>`;
	});
	const y = AY + 62 + 27;
	s += bar(AX + 34, AX + 120, y, 'txt-ai', { fx: 'grow', at: 15.1, dur: 0.45, out });
	onTop(text(AX + 130, y + 3, STORY_IDS.join(' · '), { cls: 'app-n mono', anchor: 'start' }), fade(15.5, out));
	return s;
}

/** The story's button, where the PO clicks (on the left, so the PO's pointer comes in from the right). */
const BTN = { x: AX + 14, y: AY + 158, w: 190, h: 22 };
const BTN_C: Pt = [BTN.x + BTN.w / 2, BTN.y + BTN.h / 2];

/** Stories: René's story (violet) resting on its ids, at the PO's gate; the PO approves; then the status. */
function story(t: Words, p: ProductWords): string {
	const out = 23.3; // the story stays, approved, until it has landed in Plane
	const [x, y, w] = [AX + 14, AY + 36, FW - 28];
	let s = g(
		`<rect class="card ai" x="${x}" y="${y}" width="${w}" height="114" rx="8"/>` +
			text(x + 12, y + 16, t.userStory, { cls: 'app-ai small', anchor: 'start' }) +
			text(x + 12, y + 34, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }),
		'',
		{ fx: 'rise', at: 17.5, dur: 0.5, out },
	);
	s += bar(x + 12, x + w - 30, y + 50, 'txt-ai', { fx: 'grow', at: 17.8, dur: 0.4, out });
	s += bar(x + 12, x + 170, y + 62, 'txt-ai', { fx: 'grow', at: 18.0, dur: 0.4, out });
	onTop(text(x + 12, y + 80, p.given, { cls: 'app-ai small mono', anchor: 'start' }), fade(18.3, out));
	s += STORY_IDS.map((id, i) => idTag(x + 32 + i * 46, y + 98, id, pop(18.5 + i * 0.1, out))).join('');
	// The gate: the story waits for the PO (white); the button is theirs.
	const tw = p.toReview.length * 4.6 + 16;
	s += g(`<rect class="po-pill" x="${r(x + w - 12 - tw)}" y="${y + 7}" width="${r(tw)}" height="15" rx="7.5"/>` + text(x + w - 12 - tw / 2, y + 18, p.toReview, { cls: 'po-pill-t' }), '', pop(19.2, 21.2));
	s += g(`<rect class="btn" x="${BTN.x}" y="${BTN.y}" width="${BTN.w}" height="${BTN.h}" rx="11"/>` + text(BTN_C[0], BTN_C[1] + 3.5, p.approve, { cls: 'btn-t' }), '', fade(19.3, out));
	s += g(`<rect class="btn-on" x="${BTN.x}" y="${BTN.y}" width="${BTN.w}" height="${BTN.h}" rx="11"/>` + text(BTN_C[0], BTN_C[1] + 3.5, p.approve, { cls: 'btn-on-t' }), '', fade(21.2, out, 0.15));
	// Sent: the web app says where it went (code's status, neutral).
	onTop(g(tick(AX + 24, AY + 44, 'tick') + text(AX + 36, AY + 48, p.pushed(PLANE_REF), { cls: 'app-n', anchor: 'start' })), fade(23.5));
	return s;
}

/** The PO's pointer (white), from the corner of the web app to the button, a click. */
function poClick(): string {
	const arrow = `<path class="cursor" d="M0,0 v15 l4,-3.6 l3,6.4 l2.6,-1.2 l-3,-6.2 h5.2 z"/>` + text(12, 13, 'PO', { cls: 'po-t cursor-t', anchor: 'start' });
	const start: Pt = [AX + FW - 30, AY + 112];
	const end: Pt = [BTN.x + BTN.w - 12, BTN.y + BTN.h - 8];
	const path = [`${start[0]},${start[1]}@19.9`, `${end[0]},${end[1]}@20.8`, `${end[0]},${end[1]}@21.7`].join(' ');
	return (
		`<g class="sf-moving"${cue({ fx: 'move', path })}>${arrow}</g>` +
		`<circle class="click" cx="${end[0]}" cy="${end[1]}" r="11"${cue({ fx: 'pop', at: 21.1, dur: 0.25, out: 21.4 })}/>`
	);
}

/** The chat (the web app's floating window, bottom left): the PO's question (white), René's answer (violet) citing
 * its ids (neutral), which code checks. */
function chat(t: Words, p: ProductWords): string {
	const [x, y, w, h] = [AX + 12, AY + 60, 240, 124];
	let s = g(
		`<rect class="chat-win" x="${x}" y="${y}" width="${w}" height="${h}" rx="9"/>` +
			`<circle class="ai-dot" cx="${x + 14}" cy="${y + 13}" r="3"/>` +
			text(x + 24, y + 17, p.ask, { cls: 'frame-t', anchor: 'start' }) +
			`<line class="frame-rule" x1="${x}" y1="${y + 26}" x2="${x + w}" y2="${y + 26}"/>`,
		'',
		{ fx: 'rise', at: 24.9, dur: 0.5 },
	);
	const qw = t.question.length * 5.2 + 24;
	s += g(`<rect class="bubble-po" x="${r(x + w - 10 - qw)}" y="${y + 34}" width="${r(qw)}" height="20" rx="10"/>` + text(x + w - 21, y + 48, t.question, { cls: 'bubble-t', anchor: 'end' }), '', pop(25.5));
	s += g(
		`<rect class="bubble a" x="${x + 10}" y="${y + 62}" width="${w - 30}" height="54" rx="10"/>` +
			text(x + 22, y + 80, `${t.themeGantt} ↑`, { cls: 'bubble-t', anchor: 'start' }),
		'',
		pop(29.1),
	);
	s += STORY_IDS.map((id, i) => idTag(x + 40 + i * 46, y + 100, id, pop(29.4 + i * 0.1))).join('');
	s += g(tick(x + 118, y + 100, 'tick') + text(x + 128, y + 103.5, t.idsChecked, { cls: 'app-n', anchor: 'start' }), '', pop(29.9));
	return s;
}

function appFrame(t: Words, p: ProductWords): string {
	onTop(text(AX, AY - 8, p.surfaces[0], { cls: 'surface-t', anchor: 'start' }), fade(1.1));
	return frame(APP, appBar(p), 1.1) + flux() + themes(t, p) + ranking(p) + story(t, p) + poClick() + chat(t, p);
}

// ─── Right: Plane ────────────────────────────────────────────────────────────────────────────────────

function planeFrame(t: Words, p: ProductWords): string {
	onTop(text(PLN.x, PLN.y - 8, p.surfaces[2], { cls: 'surface-t', anchor: 'start' }), fade(1.2));
	let s = frame(PLN, text(PLN.x + 14, PLN.y + 16, 'Plane', { cls: 'frame-t', anchor: 'start' }) + text(PLN.x + 62, PLN.y + 16, 'Backlog', { cls: 'nav-t', anchor: 'start' }), 1.2);
	// The backlog's items (neutral); when the approved story lands at the top, they move down a row.
	const row = (y: number, ref: string, len: number) => text(PLN.x + 14, y + 3, ref, { cls: 'app-n mono', anchor: 'start' }) + bar(PLN.x + 66, PLN.x + 66 + len, y, 'txt-n');
	const items = row(PLN.y + 40, 'CAD-41', 150) + row(PLN.y + 58, 'CAD-37', 110);
	s += `<g class="sf-moving"${cue({ fx: 'move', path: `0,0@1.4 0,0@23.1 0,18@23.4` })} data-stay="1">${items}</g>`;
	s += `<g class="sf-still-only" transform="translate(0,18)">${items}</g>`;
	// The story, now a work item: written by René (violet), with its evidence (the ids).
	const y = PLN.y + 40;
	s += g(
		text(PLN.x + 14, y + 3, PLANE_REF, { cls: 'app-n mono', anchor: 'start' }) + text(PLN.x + 66, y + 3, t.themeGantt, { cls: 'app-ai strong', anchor: 'start' }),
		'',
		pop(23.35),
	);
	s += STORY_IDS.map((id, i) => idTag(PLN.x + FW - 78 + i * 46, y, id, pop(23.55 + i * 0.08))).join('');
	return s;
}

// ─── The scene ───────────────────────────────────────────────────────────────────────────────────────

/** The wires: each channel into René, René onto the bus, the bus to each frame. Quiet, always there. */
function wires(): string {
	let s = CH_Y.map((y) => line([ICON_X + 18, y], DOOR, 'wire')).join('');
	s += line(EXIT, [BUS, CY], 'wire') + line([BUS, CON.y + 50], [BUS, PLN.y + 40], 'wire');
	for (const y of [CON.y + 50, APP.y + 96, PLN.y + 40]) s += line([BUS, y], [FX, y], 'wire');
	return g(s, '', fade(0.8, undefined, 0.5));
}
const toFrame = (y: number): Pt[] => [EXIT, [BUS, CY], [BUS, y], [FX, y]];
const TO_CON = toFrame(CON.y + 50);
const TO_APP = toFrame(APP.y + 96);
const TO_PLANE: Pt[] = [...toFrame(PLN.y + 40), [FX + 40, PLN.y + 40]]; // onto the backlog's first row
const back = (points: Pt[]) => [...points].reverse();

/** The moving parts of the scenario: messages in, work out, the PO's click and question back to René. */
function flows(): string {
	let s = '';
	// Collect: two messages a channel, four of them carrying their id; one is a repeat, dropped at René's door.
	const msgs: [number, number, string?][] = [
		[0, 1.5, IDS[0]],
		[1, 1.7, IDS[1]],
		[2, 1.9, IDS[2]],
		[3, 2.1, IDS[3]],
		[0, 2.4],
		[1, 2.6],
		[3, 3.0],
	];
	for (const [ch, at, id] of msgs) {
		const from: Pt = [ICON_X + 18, CH_Y[ch]];
		s += id ? idRide([from, DOOR], id, at, 1.0) : flow([from, DOOR], at, 1.0, 'src', 3);
	}
	const dup: Pt = [DOOR[0] - 70, r(CH_Y[2] + (CY - CH_Y[2]) * 0.72)];
	s += flow([[ICON_X + 18, CH_Y[2]], dup], 2.8, 0.6, 'src', 3);
	s += `<circle class="sf-drop" cx="${dup[0]}" cy="${dup[1]}" r="9"${cue({ fx: 'fade', at: 3.4, dur: 0.15, out: 3.65 })}/>`;
	useSlab(POSTGRES, 3.5, 4.0); // save_feedback
	useSlab(STORAGE, 4.4, 4.9); // archive_payloads
	// Each run starts on René's word to the console (neutral: code runs the graph).
	for (const at of [1.6, 6.3, 11.4, 16.6, 26.1]) s += flow(TO_CON, at, 0.5, 'step', 3);
	// The messages, kept with their ids, appear in the web app's Flux.
	IDS.forEach((id, k) => (s += idRide(TO_APP, id, 2.9 + k * 0.25, 0.8)));
	// Understand: René reads (violet to the web app), names the themes.
	thinks(6.9, 7.8);
	[0, 1, 2, 3].forEach((k) => (s += flow(TO_APP, 7.0 + k * 0.15, 0.55, 'ext', 3)));
	thinks(8.7, 9.2);
	s += flow(TO_APP, 8.7, 0.5, 'ext', 3);
	thinks(9.8, 10.7);
	// Prioritize: René judges (violet), code computes (neutral), René explains (violet).
	thinks(12.3, 13.4);
	s += flow(TO_APP, 12.5, 0.45, 'ext', 3);
	s += flow(TO_APP, 13.6, 0.45, 'step', 3);
	thinks(13.8, 14.3);
	thinks(14.8, 15.7);
	s += flow(TO_APP, 14.65, 0.45, 'ext', 3);
	// Write: René drafts the story (violet), then waits.
	thinks(17.2, 18.9);
	s += flow(TO_APP, 17.1, 0.45, 'ext', 3);
	// The PO's approval goes back to René (white); only then does the story go to Plane (violet, written by René).
	s += flow(back(TO_APP), 21.35, 0.6, 'po', 3.5);
	s += travel(TO_PLANE, 22.45, 0.85, `<rect class="mini-card" x="-10" y="-7" width="20" height="14" rx="2"/>`, 'k-ext');
	// Ask: the question to René (white); a tool reads Postgres (code, neutral); René answers (violet).
	s += flow(back(TO_APP), 25.75, 0.6, 'po', 3.5);
	thinks(26.8, 27.3);
	useSlab(POSTGRES, 27.4, 28.1);
	thinks(28.3, 29.0);
	s += flow(TO_APP, 28.5, 0.55, 'ext', 3);
	return s;
}

/** The captions: a few words under René, one per moment. */
function captions(p: ProductWords): string {
	const when: [number, number][] = [
		[1.6, 6.1],
		[6.4, 11.3],
		[11.6, 16.5],
		[16.8, 19.8],
		[19.9, 24.5],
		[24.9, 34.0], // the last one stays through the final hold
	];
	p.beats.forEach((words, i) => {
		if (count(words) > CAPTION_WORDS_MAX) throw new Error(`product film: the caption "${words}" has ${count(words)} words, more than ${CAPTION_WORDS_MAX}`);
		onTop(text(CX, CAPTION_Y, words, { cls: 'caption-t' }), fade(when[i][0], when[i][1], 0.4));
	});
	return '';
}

/** The colours, said once, bottom left: René writes (violet), code computes (grey), you decide (white). */
function legend(p: ProductWords): string {
	const kinds: Kind[] = ['ext', 'step', 'po'];
	let x = 40;
	let s = '';
	p.legend.forEach((words, i) => {
		s += `<circle class="sf-dot k-${kinds[i]}" cx="${x}" cy="${PRODUCT_VIEW.h - 18}" r="3.5"/>` + text(x + 9, PRODUCT_VIEW.h - 14, words, { cls: 'legend-t', anchor: 'start' });
		x += 9 + words.length * 4.9 + 22; // about the words' width at 10 units
	});
	return g(s, '', fade(1.4, undefined, 0.6));
}

function scene(t: Words, p: ProductWords): string {
	slabLights.forEach((l) => (l.length = 0));
	chipLights.length = 0;
	const moving = flows(); // registers the lights the tower draws
	return wires() + channels(p) + tower(t, p) + consoleFrame(p) + appFrame(t, p) + planeFrame(t, p) + legend(p) + captions(p) + moving;
}

/** The product film: one scene, its SVG and its length (seconds). */
export function buildProductFilm(t: Words, p: ProductWords): { svg: string; length: number } {
	const { shapes, built } = drawScene(() => scene(t, p));
	if (built > LENGTH) throw new Error(`product film: the scene builds until ${built} s, past its length (${LENGTH} s)`);
	const svg = `<g class="sf-scene" data-scene="0" data-length="${LENGTH}" data-fx="fade" data-at="0" data-dur="0.4">${shapes}</g>`;
	return { svg, length: LENGTH };
}
