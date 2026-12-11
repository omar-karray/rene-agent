/**
 * « Results », the comparison (TC.34 part 8, ADR-120; owner, 2026-12-11: « up to 4 sessions in comparison »): two to
 * four sides side by side, as the console reads them. The shapes of `GET /console/bench/results/compare`
 * (api/app/bench/versus.py) and the pure helpers of the view: every number is the API's (code counted it from the
 * stored answers); here only colours, slots, wording, ordering and the rows the charts, the tables and the side panel
 * draw. A side is a model over the selection, or one session (its name, its description): no decks since a session is
 * one model. A side sits in a slot, A (the baseline) to D, and keeps it: a session removed never shifts the others.
 * What each side's answers did on the way (René: the tools, code's gates) is the target's (`target`), drawn by its
 * renderer. No network, no DOM: `node --test` runs lib/bench-versus.test.ts.
 */

import type { GradeStats, ModelColor, NotAnswered, TargetFigures } from "./bench-results";

/** A side's slot: A, the baseline, then B, C, D. */
export type SideKey = "a" | "b" | "c" | "d";
export const SIDE_KEYS: readonly SideKey[] = ["a", "b", "c", "d"];
export const MAX_SIDES = 4;
/** One value per side present: a slot left out is no side. */
export type Sided<T> = Partial<Record<SideKey, T>>;
export type VersusVerdict = "pass" | "partial" | "fail";
/** A side: a model over the selection, or one session. `label`: the model, or the session's name. */
export type Side = {
  key: SideKey;
  label: string;
  description: string | null;
  models: string[];
  provider: string | null;
  variants: string[];
  sessions: number[];
};
export type SideTally = {
  passed: number;
  partial: number;
  failed: number;
  not_answered: number;
  judged: number;
  pass_rate: number | null;
  grades?: GradeStats;
};
/** One side's answer to a question: code's verdict and the PO's grade, side by side, never merged. */
export type Cell = {
  session_id: number;
  set_id: string;
  question_id: string;
  answer_id: number;
  model: string;
  verdict: VersusVerdict | null;
  not_answered: NotAnswered | null;
  reasons: string[];
  grade?: number | null;
  comment?: string | null;
};
export type VersusQuestion = { key: string; label: string; text: string; group: string; change: string | null } & Sided<Cell | null>;
export type Group = { name: string; questions: VersusQuestion[]; changed: string[] } & Sided<SideTally>;
export type Diff = { passed: number; partial: number; failed: number; not_answered: number };
export type Versus = {
  mode: "pass" | "sessions";
  line: string;
  sides: Side[];
  group_by: "area" | "layer";
  totals: Sided<SideTally>;
  /** B against A, as the API counts it (its two-side readers). */
  diff?: Diff;
  /** Each side but A against A, as the API counts it. */
  diffs?: Sided<Diff>;
  groups: Group[];
  /** The questions whose verdicts differ among the sides that judged them, drops against A first: the API's list,
   * the one rule for any number of sides. */
  changed: VersusQuestion[];
  /** Each side's target figures (René: his tools, the intent's routes, code's gates). */
  target: Sided<TargetFigures>;
};

/** The sides present, in slot order: A, the baseline, first. */
export function keysOf(v: Pick<Versus, "sides">): SideKey[] {
  const present = new Set(v.sides.map((s) => s.key));
  return SIDE_KEYS.filter((k) => present.has(k));
}

/** The sides that answered something: model against model, a selection of one model still gets a second, empty side
 * from the API (« no second model »): it is no side to draw. */
export function answeredKeys(v: Pick<Versus, "sides">): SideKey[] {
  const live = new Set(v.sides.filter((s) => s.sessions.length > 0).map((s) => s.key));
  return keysOf(v).filter((k) => live.has(k));
}

/** The keys a sided record holds, in slot order (a side absent is no key; a side not asked is a null cell). */
function present(x: object): SideKey[] {
  return SIDE_KEYS.filter((k) => k in x);
}

// ── Colour: by provider model against model, by slot for sessions ───────────────────────────────────────────────

/** A side's token: by provider model against model (`--model-1`, `--model-2`), by slot for sessions (`--slot-a` to
 * `--slot-d`, shared with the workbench's chats A to D). */
export type SlotColor = "slot-a" | "slot-b" | "slot-c" | "slot-d";
export type SideColor = ModelColor | SlotColor;

/** Model against model: the self-hosted model's `--model-1`, the cloud's `--model-2` (as `modelColors` gives them);
 * two sides on one provider take the two tokens in order, A then B. */
export function sideColors(sides: readonly Pick<Side, "provider">[]): Record<"a" | "b", ModelColor> {
  const of = (s: Pick<Side, "provider"> | undefined): ModelColor => (s?.provider === "local" ? "model-1" : "model-2");
  const a = of(sides[0]);
  const b = of(sides[1]);
  return a === b ? { a: "model-1", b: "model-2" } : { a, b };
}

const SLOT_COLOR: Record<SideKey, SlotColor> = { a: "slot-a", b: "slot-b", c: "slot-c", d: "slot-d" };

/** Sessions: each slot's own token (blue, magenta, violet, orange; validated together in both modes, never a status
 * hue), so a session removed never repaints the others. */
export function slotColors(keys: readonly SideKey[]): Sided<SideColor> {
  return Object.fromEntries(keys.map((k) => [k, SLOT_COLOR[k]]));
}

/** The colours a comparison draws with: by provider for two models, by slot for sessions. */
export function colorsOf(v: Pick<Versus, "mode" | "sides">): Sided<SideColor> {
  const keys = keysOf(v);
  if (v.mode === "pass" && keys.length === 2) {
    const two = sideColors(v.sides);
    return { [keys[0]]: two.a, [keys[1]]: two.b };
  }
  return slotColors(keys);
}

// ── The slots: two to four sessions ─────────────────────────────────────────────────────────────────────────────

/** The sessions picked, one per slot; a slot emptied stays empty until a new session takes it. */
export type Slots = Sided<number>;

export function filled(slots: Slots): SideKey[] {
  return SIDE_KEYS.filter((k) => slots[k] !== undefined);
}

/** A session takes the first free slot; a fifth is refused; a session already in stays where it is. */
export function addToSlots(slots: Slots, id: number): { slots: Slots; refused: boolean } {
  if (Object.values(slots).includes(id)) return { slots, refused: false };
  const free = SIDE_KEYS.find((k) => slots[k] === undefined);
  if (!free) return { slots, refused: true };
  return { slots: { ...slots, [free]: id }, refused: false };
}

export function removeFromSlots(slots: Slots, key: SideKey): Slots {
  const next = { ...slots };
  delete next[key];
  return next;
}

// ── Wording ─────────────────────────────────────────────────────────────────────────────────────────────────────

const MINUS = "−";
const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `${MINUS}${-n}` : "0");

/** « +5 pass, −3 fail »: one side against another, the counts that moved; « no difference » when none did. */
export function diffLine(diff: Diff): string {
  const parts = (
    [
      ["passed", "pass"],
      ["partial", "partial"],
      ["failed", "fail"],
      ["not_answered", "not answered"],
    ] as const
  )
    .filter(([k]) => diff[k] !== 0)
    .map(([k, word]) => `${signed(diff[k])} ${word}`);
  return parts.length ? parts.join(", ") : "no difference";
}

/** « 8 pass · 2 partial · 1 fail · 1 not answered »: one side's tally. */
export function tallyLine(t: SideTally): string {
  const parts = [`${t.passed} pass`, `${t.partial} partial`, `${t.failed} fail`];
  if (t.not_answered) parts.push(`${t.not_answered} not answered`);
  return parts.join(" · ");
}

/** « 83% »; « — » when nothing was judged. */
export function rate(t: SideTally | null | undefined): string {
  return !t || t.pass_rate === null ? "—" : `${Math.round(t.pass_rate * 100)}%`;
}

const minus = (x: SideTally, base: SideTally): Diff => ({
  passed: x.passed - base.passed,
  partial: x.partial - base.partial,
  failed: x.failed - base.failed,
  not_answered: x.not_answered - base.not_answered,
});

/** The difference of two tallies in a group, B minus A, as `diffLine` says it. */
export function groupDiff(g: Group): string {
  return g.a && g.b ? diffLine(minus(g.b, g.a)) : "no difference";
}

/** Each side but A against A over the whole comparison: the API's counts (`diffs`; `diff` for B from an older
 * answer), in words. A side the API gave no difference for reads « — ». */
export function againstA(v: Pick<Versus, "sides" | "diff" | "diffs">): { side: SideKey; line: string }[] {
  const [, ...rest] = keysOf(v);
  return rest.map((side, i) => {
    const d = v.diffs?.[side] ?? (i === 0 && !v.diffs ? v.diff : undefined);
    return { side, line: d ? diffLine(d) : "—" };
  });
}

/** Each side but the baseline (the first present) against it, in a group (the API counts no group's difference: the
 * tallies' own subtraction): « +2 pass, −1 fail »; « — » where one judged nothing. */
export function againstBase(tallies: Sided<SideTally>, keys: readonly SideKey[]): { side: SideKey; line: string }[] {
  const [base, ...rest] = keys;
  const b = base ? tallies[base] : undefined;
  return rest.map((side) => {
    const t = tallies[side];
    // a side that judged nothing here (another set's session) is no difference: a dash
    return { side, line: b && t && b.judged + b.not_answered > 0 && t.judged + t.not_answered > 0 ? diffLine(minus(t, b)) : "—" };
  });
}

// ── The chart's rows, the table view ────────────────────────────────────────────────────────────────────────────

export type ChartRow = {
  name: string;
  /** Pass rate in percent, one decimal, per side; null: that side judged nothing in the group (an en dash, no bar). */
  values: Sided<number | null>;
  group: Group;
};

const percent = (t: SideTally | undefined) => (!t || t.pass_rate === null ? null : Math.round(t.pass_rate * 1000) / 10);

export function chartRows(v: Versus): ChartRow[] {
  const keys = keysOf(v);
  return v.groups.map((g) => ({ name: g.name, values: Object.fromEntries(keys.map((k) => [k, percent(g[k])])), group: g }));
}

/** The table view's rows: per group, each side's tally, rate and difference to the baseline; how many questions moved. */
export type TableRow = { name: string; cells: { side: SideKey; tally: string; rate: string; against: string | null }[]; changed: number };

export function tableRows(v: Versus): TableRow[] {
  const keys = keysOf(v);
  return v.groups.map((g) => {
    const against = new Map(againstBase(g, keys).map((x) => [x.side, x.line]));
    return {
      name: g.name,
      cells: keys.map((side) => {
        const t = g[side];
        // a side that met none of the group's questions (a session on another set) reads « — », not « 0 pass »
        const met = !!t && t.judged + t.not_answered > 0;
        return { side, tally: met ? tallyLine(t) : "—", rate: rate(t), against: against.get(side) ?? null };
      }),
      changed: g.changed.length,
    };
  });
}

/** The sides that were asked this question (a session on another set was not: a null cell). */
export function askedKeys(q: VersusQuestion, keys: readonly SideKey[]): SideKey[] {
  return keys.filter((k) => q[k]);
}

/** The questions of a group whose verdicts moved: the API's (`changed`, the keys of its questions). */
export function changedIn(g: Group): VersusQuestion[] {
  const keys = new Set(g.changed);
  return g.questions.filter((q) => keys.has(q.key));
}

/** A question's verdicts, side by side with their letters: sides are not a before and an after, so the view writes
 * « A pass / B partial », never an arrow. A side with no verdict reads « — ». */
export function sideVerdicts(q: VersusQuestion, keys: readonly SideKey[] = present(q)): { side: SideKey; verdict: VersusVerdict | null }[] {
  return keys.map((side) => ({ side, verdict: q[side]?.verdict ?? null }));
}

/** The same in words, for a title or a screen reader: « A pass / B partial ». */
export function verdictsLine(q: VersusQuestion, keys?: readonly SideKey[]): string {
  return sideVerdicts(q, keys)
    .map(({ side, verdict }) => `${side.toUpperCase()} ${verdict ?? "—"}`)
    .join(" / ");
}

// ── What the comparison asks ────────────────────────────────────────────────────────────────────────────────────

/** Model against model reads the selection at the top of Results; sessions compares two to four sessions. */
export type VersusMode = "models" | "runs";
/** What the comparison asks the API: the top selection's sessions (null: the default pass), or two to four sessions
 * (`sides`), packed in slot order, A first, with the slots they sit in (`keys`): the answer's a, b, c, d go back to them. */
export type VersusArgs = { sessions: number[] | null } | { sides: number[]; keys: SideKey[] };

/** The query for a mode: model against model follows `given` (the top selection); sessions asks once two are
 * picked, and nothing (null) before, so it never shows the other mode's answer in its place. */
export function versusArgs(mode: VersusMode, given: number[] | null, slots: Slots | null): VersusArgs | null {
  if (mode === "models") return { sessions: given?.length ? given : null };
  const keys = slots ? filled(slots) : [];
  if (!slots || keys.length < 2) return null;
  return { sides: keys.map((k) => slots[k] as number), keys };
}

/** The API's sides, packed (a, b, c, d in the order sent), moved to the slots they were picked in: A, C, D when B was
 * removed. `diff` (B against A) becomes the second slot's entry of `diffs`. */
export function rekey(v: Versus, keys: readonly SideKey[]): Versus {
  const to: Record<string, SideKey> = Object.fromEntries(SIDE_KEYS.slice(0, keys.length).map((k, i) => [k, keys[i]]));
  const isKey = (k: string) => (SIDE_KEYS as readonly string[]).includes(k);
  const moveIn = <T extends object>(x: T): T => {
    const out: Record<string, unknown> = {};
    for (const [k, val] of Object.entries(x)) out[isKey(k) ? (to[k] ?? k) : k] = val;
    return out as T;
  };
  const diffs = v.diffs ?? (v.diff ? { b: v.diff } : undefined);
  return {
    ...v,
    diff: undefined, // read through diffs, by slot
    sides: v.sides.map((s) => ({ ...s, key: to[s.key] ?? s.key })),
    totals: moveIn(v.totals),
    diffs: diffs && moveIn(diffs),
    groups: v.groups.map((g) => ({ ...moveIn(g), questions: g.questions.map(moveIn) })),
    changed: v.changed.map(moveIn),
    target: moveIn(v.target),
  };
}

/** « 138 », « #138 »: a side as the API reads it, a session id; null when the words are not one (a deck, `138:a`, is
 * no side since a session is one model). */
export function parseSide(text: string): number | null {
  const m = /^\s*#?(\d+)\s*$/.exec(text);
  return m ? Number(m[1]) : null;
}

/** The sessions a group's questions sit in: what the side panel reads (their answers, their traces). */
export function sessionsOf(g: Group): number[] {
  const ids = new Set<number>();
  for (const q of g.questions) for (const k of SIDE_KEYS) {
    const c = q[k];
    if (c) ids.add(c.session_id);
  }
  return [...ids].sort((x, y) => x - y);
}
