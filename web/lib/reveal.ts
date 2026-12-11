/**
 * One reveal for every answer René's window shows live (the owner, 2026-12-11: « the text streamed directly in its final
 * form, … answers written by code streamed at the same pace as the model's, all of it uniform »).
 *
 * The model's tokens and code's whole answers go into the same buffer, `Reveal`; the window lets it out at a steady pace:
 * the model's rate measured on this turn's tokens (characters per second, from what the stream brought and when), else
 * the last rate this chat measured, else `DEFAULT_RATE`. No rate comes from the network. When the model writes faster
 * than the reveal, the reveal catches up smoothly; a whole answer (code's, or the model's tail once the `answer` event
 * lands) is paced like a stream, its tail held to `MAX_TAIL_S`.
 *
 * What is shown is the answer's own Markdown cut at a point it renders as it will stay (`renderable`): an open `**` is
 * closed for the time being, a half key (« FB-2 » of « FB-29 »), a half link or a bare list marker wait for their end.
 *
 * Pure and clock-free: the caller passes the time. A `.ts` file with no React, so `node --test` reads it.
 */

/** Characters per second when nothing was measured yet: about a local model's pace on this hardware. */
export const DEFAULT_RATE = 120;
/** A measured rate is kept within these bounds (a burst from a replay or a stall says nothing of the model's pace). */
export const MIN_RATE = 40;
export const MAX_RATE = 600;
/** A rate is measured once this much text came over at least this long. */
const MIN_SAMPLE_CHARS = 24;
const MIN_SAMPLE_MS = 250;
/** When the text waiting to be shown passes this many seconds of reveal, the reveal speeds up to show it in `CATCH_UP_S`. */
const LAG_S = 1.2;
const CATCH_UP_S = 0.8;
/** A whole text (its source finished) is never revealed over more than this. */
export const MAX_TAIL_S = 6;
/** Reduced motion: the text comes in steps this far apart, each to the end of a sentence or a line. */
export const CHUNK_MS = 400;

export type Reveal = {
  /** All the source brought so far: the stream's text, then the answer's. */
  target: string;
  /** How many of its characters are let out. */
  shown: number;
  /** The source is finished (the `answer` landed, or code's answer came whole): nothing more will come. */
  done: boolean;
  /** Characters per second. */
  rate: number;
  /** The fraction of a character the last step owed (a steady pace at any frame rate). */
  carry: number;
  /** A draft code refused, kept on screen (faded) until its correction starts: never a flash of nothing. */
  held: string | null;
};

export function startReveal(rate: number = DEFAULT_RATE): Reveal {
  return { target: "", shown: 0, done: false, rate: clampRate(rate), carry: 0, held: null };
}

export function clampRate(rate: number): number {
  return Number.isFinite(rate) ? Math.min(MAX_RATE, Math.max(MIN_RATE, rate)) : DEFAULT_RATE;
}

/** The pace of a stream: the characters after the first token over the time since it; null until there is enough to say. */
export type RateSample = { firstAt: number; lastAt: number; chars: number };

export function sampleTokens(sample: RateSample | null, chars: number, at: number): RateSample {
  return sample === null ? { firstAt: at, lastAt: at, chars: 0 } : { ...sample, lastAt: at, chars: sample.chars + chars };
}

export function measuredRate(sample: RateSample | null): number | null {
  if (sample === null) return null;
  const ms = sample.lastAt - sample.firstAt;
  if (sample.chars < MIN_SAMPLE_CHARS || ms < MIN_SAMPLE_MS) return null;
  return clampRate((sample.chars * 1000) / ms);
}

/** The longest start `a` and `b` share. */
export function commonPrefix(a: string, b: string): number {
  const n = Math.min(a.length, b.length);
  let i = 0;
  while (i < n && a.charCodeAt(i) === b.charCodeAt(i)) i++;
  return i;
}

/**
 * The source's new state. A longer text that starts with what is shown carries on from there; a text that differs from
 * what is shown carries on from where they part (nothing before is redrawn); a cleared draft (`reset`) stays on screen,
 * held, until its correction comes, which then carries on from what both say alike.
 */
export function retarget(r: Reveal, target: string, done: boolean): Reveal {
  const visible = r.held ?? r.target.slice(0, r.shown);
  if (target === "" && !done) {
    return visible === "" ? { ...r, target, done } : { ...r, target, done, shown: 0, carry: 0, held: visible };
  }
  // the correction still says what the held draft says: the draft stays, nothing is taken back yet
  if (r.held !== null && !done && r.held.startsWith(target)) return { ...r, target, done };
  const shared = commonPrefix(visible, target);
  const shown = Math.min(visible.length, shared);
  // a finished text gets the pace that ends it within MAX_TAIL_S, set once (a pace recomputed from what is left would never end)
  const rate = done ? Math.max(r.rate, (target.length - shown) / MAX_TAIL_S) : r.rate;
  return { ...r, target, done, shown, rate, held: null };
}

/** The pace now: the rate, faster when the waiting text grows past `LAG_S`, and a finished text within `MAX_TAIL_S`. */
export function paceOf(r: Reveal): number {
  const waiting = r.target.length - r.shown;
  let rate = r.rate;
  if (!r.done && waiting > r.rate * LAG_S) rate = Math.max(rate, waiting / CATCH_UP_S);
  return rate;
}

/**
 * `ms` later. `reduced` (prefers-reduced-motion): the text moves only in whole sentences or lines, so it does not crawl;
 * the caller steps it every `CHUNK_MS`.
 */
export function advance(r: Reveal, ms: number, reduced = false): Reveal {
  if (r.shown >= r.target.length || ms <= 0) return { ...r, carry: 0 };
  const budget = (paceOf(r) * ms) / 1000 + r.carry;
  const whole = Math.floor(budget + 1e-9); // 99.999… of float sums is 100
  let shown = Math.min(r.target.length, r.shown + whole);
  if (reduced && shown > r.shown) shown = chunkEnd(r.target, r.shown, shown, r.done);
  return { ...r, shown, carry: shown >= r.target.length ? 0 : Math.max(0, budget - whole) };
}

/**
 * The end of the sentence or line `at` falls in; a finished text ends anywhere. While the sentence's end has not come
 * yet, the last whole word before `at` (or nothing more, `from`): never part of a word.
 */
function chunkEnd(text: string, from: number, at: number, done: boolean): number {
  const stop = /[.!?:;](\s|$)|\n/.exec(text.slice(at - 1));
  if (stop) return at + stop.index;
  if (done) return text.length;
  const space = text.slice(from, at).search(/\s\S*$/);
  return space < 0 ? from : from + space + 1;
}

/** Everything is shown and nothing more will come: the answer can be the thread's entry. */
export function finished(r: Reveal): boolean {
  return r.done && r.held === null && r.shown >= r.target.length;
}

// ── What can be drawn ────────────────────────────────────────────────────────────────────────────────

/** A typed key as answers write it (lib/keys.ts: FB-382, REQ-34, TH-12, US-5, CAD-17, ACC-05, RUN-281). */
const KEY_TEXT = /\b(?:FB|REQ|TH|US|CAD|ACC|RUN)-\d{1,9}\b/g;
/** A whole key at the start of a text. */
const KEY_AT = /^(?:FB|REQ|TH|US|CAD|ACC|RUN)-\d{1,9}(?![\w-])/;
/** The end of a text that may be the start of a key: « F », « FB », « FB- », « FB-2 ». */
const KEY_START = /(?:^|[^\w-])((?:F|FB|R|RE|REQ|T|TH|U|US|C|CA|CAD|A|AC|ACC|RU|RUN)(?:-\d{0,9})?)$/;

/**
 * The text to draw when `n` of `text`'s characters are out: cut back so nothing half-written shows (a key, a link, a
 * list marker, an emphasis opened on nothing), and any emphasis or code span still open closed for now, so the
 * Markdown renders as it will stay. `done`: nothing will follow `text`.
 */
export function renderable(text: string, n: number, done: boolean): { text: string; cut: number } {
  const whole = done && n >= text.length;
  let cut = Math.min(n, text.length);
  if (!whole) cut = holdKey(text, cut);
  if (!whole) cut = holdLink(text, cut);
  if (!whole) cut = holdLineStart(text, cut);
  const { cut: kept, closers } = closeOpen(text.slice(0, cut), whole);
  // a closer must touch its words (« **gras** », never « **gras ** »): the spaces before it wait with the rest
  const body = closers ? text.slice(0, kept).replace(/\s+$/, "") : text.slice(0, kept);
  return { text: body + closers, cut: kept };
}

/** A key cut mid-way waits: « FB-2 » shows once the next character says it is not « FB-29 »; « RE » of « REQ-4 » too. */
function holdKey(text: string, cut: number): number {
  const m = KEY_START.exec(text.slice(0, cut));
  if (!m) return cut;
  const start = cut - m[1].length;
  if (cut >= text.length) return start; // what comes next is not known yet
  const key = KEY_AT.exec(text.slice(start));
  return key && start + key[0].length > cut ? start : cut;
}

/** A Markdown link waits until its `)`. */
function holdLink(text: string, cut: number): number {
  const before = text.slice(0, cut);
  const open = before.lastIndexOf("[");
  if (open < 0) return cut;
  const tail = before.slice(open);
  if (/^\[[^\]]*\]\([^)]*\)/.test(tail)) return cut; // a whole link
  if (/^\[[^\]]*\][^(]/.test(tail)) return cut; // brackets, no link
  return open;
}

/** A line that holds only its marker (« - », « 2. », « ## », a fence) waits for its first word. */
function holdLineStart(text: string, cut: number): number {
  const lineAt = text.lastIndexOf("\n", cut - 1) + 1;
  const line = text.slice(lineAt, cut);
  return line !== "" && /^\s*(?:[-*+]|\d{1,3}[.)]?|#{1,6}|>|`{1,3}|\|)?\s*$/.test(line) ? lineAt : cut;
}

/**
 * The emphasis (`**`, `*`, `__`, `_`) and code spans (`` ` ``) still open at the end of `shown`: closed for now
 * (`closers`), or, opened on nothing yet, cut before. A fence (```) open at the end is closed on its own line.
 */
function closeOpen(shown: string, whole: boolean): { cut: number; closers: string } {
  if (whole) return { cut: shown.length, closers: "" };
  const fences = shown.match(/^```/gm)?.length ?? 0;
  if (fences % 2 === 1) return { cut: shown.length, closers: shown.endsWith("\n") ? "```" : "\n```" };
  const stack: { mark: string; at: number }[] = [];
  let i = 0;
  while (i < shown.length) {
    const c = shown[i];
    if (c === "\\") {
      i += 2;
      continue;
    }
    if (c === "`") {
      const end = shown.indexOf("`", i + 1);
      if (end < 0) {
        stack.push({ mark: "`", at: i });
        break;
      }
      i = end + 1;
      continue;
    }
    if (c === "*" || c === "_") {
      const mark = shown.startsWith(c + c, i) ? c + c : c;
      const prev = shown[i - 1] ?? " ";
      const next = shown[i + mark.length] ?? "";
      const top = stack.at(-1);
      if (top?.mark === mark && !/\s/.test(prev)) stack.pop();
      else if (next !== "" && !/\s/.test(next) && !(c === "_" && /\w/.test(prev))) stack.push({ mark, at: i });
      else if (next === "" && (/\s/.test(prev) || i === 0 || prev === "\n")) stack.push({ mark, at: i });
      i += mark.length;
      continue;
    }
    i++;
  }
  if (stack.length === 0) return { cut: shown.length, closers: "" };
  // an opener with nothing after it yet waits; the others are closed in reverse order
  const last = stack.at(-1)!;
  if (shown.slice(last.at + last.mark.length).trim() === "") {
    stack.pop();
    const rest = closeOpen(shown.slice(0, last.at), false);
    return rest;
  }
  return { cut: shown.length, closers: stack.map((s) => s.mark).reverse().join("") };
}

/** The typed keys written in a text, in order, once each (the chips a streamed answer draws before its refs are known). */
export function writtenKeys(text: string): string[] {
  return [...new Set(text.match(KEY_TEXT) ?? [])];
}

// ── The chips of a streamed answer ───────────────────────────────────────────────────────────────────

/**
 * A key written in an answer: `loading` while the answer streams (the API has not checked its refs yet), then a `chip`
 * when it is one of the answer's checked refs (`allowed`), else `plain` text (a link code dropped, a key nothing read).
 */
export type KeyState = "loading" | "chip" | "plain";

export function keyState(key: string, allowed: ReadonlySet<string> | null): KeyState {
  if (allowed === null) return "loading";
  return allowed.has(key) ? "chip" : "plain";
}

/**
 * The shape a loading chip holds, so the filled chip takes its place without moving the line: its `title` (known
 * already, from the catalogue or the thread's tools) under the shimmer; a fixed `slot` while a title is still to come
 * from the catalogue; its `key` alone when it has no title to come (a feedback no tool labelled, a run).
 */
export type LoadingShape = "title" | "slot" | "key";

export function loadingShape(title: string | null, titled: boolean): LoadingShape {
  if (title !== null && title !== "") return "title";
  return titled ? "slot" : "key";
}
