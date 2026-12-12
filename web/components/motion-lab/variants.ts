import port from "./variants.json" with { type: "json" };

/*
 * René's final motion set as the designer generated it (brand/motion/port/variants.json, 2026-12-12, copied unchanged):
 * eleven variants with stable ids, the two marks' markup, and the clean stop. The lab reads them from here only; the
 * owner's pick is named by these ids, and the second round ports the chosen ones into `ReneMark` / `ReneHero`.
 */

export type Shape = "eight" | "four";

export type Variant = {
  id: VariantId;
  moment: string;
  label_fr: string;
  label_en: string;
  /** The class (or classes) the variant puts on the mark's <svg>. */
  class: string;
  svg: Shape;
  loop: boolean;
  duration_ms: number;
  period_ms?: number;
  recommended: boolean;
  use: string;
  reduced: string;
};

export const VARIANT_IDS = [
  "thinking-g",
  "waiting-b",
  "small-fs45",
  "small-fs90",
  "waiting-small-wave",
  "intro-unfold",
  "intro-turn",
  "intro-draw",
  "intro-relay",
  "extra-sent",
  "extra-hover",
] as const;

export type VariantId = (typeof VARIANT_IDS)[number];

const isVariantId = (id: string): id is VariantId => (VARIANT_IDS as readonly string[]).includes(id);

/** The port's variants, checked against the ids the lab knows: a renamed or missing id fails at load, not on screen. */
export const VARIANTS: readonly Variant[] = port.variants.map((v) => {
  if (!isVariantId(v.id)) throw new Error(`variants.json: unknown id ${v.id}`);
  if (v.svg !== "eight" && v.svg !== "four") throw new Error(`variants.json: ${v.id} has no mark ${v.svg}`);
  return { ...v, id: v.id, svg: v.svg };
});

export function variant(id: VariantId): Variant {
  const found = VARIANTS.find((v) => v.id === id);
  if (!found) throw new Error(`variants.json has no ${id}`);
  return found;
}

/** The label without its moment (« Intro · Relay arrival » → « Relay arrival »), for a switcher's button. */
export function shortLabel(v: Variant): string {
  const at = v.label_en.indexOf(" · ");
  return at < 0 ? v.label_en : v.label_en.slice(at + 3);
}

/** The port's markup of each mark, `{class}` where the variant's class goes. */
export const MARKUP: Readonly<Record<Shape, string>> = port.marks;

export type PetalSpec = {
  className: string;
  /** Its base, the point it scales about, as the markup writes it (`32.000px 24.200px`). */
  origin: string;
  /** 0…7 clockwise from the top (0…3 from the top-right on the four). */
  i: number;
  /** Its index in its group, clockwise. */
  k: number;
  d: string;
};

export type MarkSpec = { viewBox: string; wrapClass: string; petals: readonly PetalSpec[] };

const VIEW_BOX = /viewBox="([^"]+)"/;
const WRAP = /<g class="([^"]+)">/;
const PETAL = /<path class="([^"]+)" pathLength="1" style="transform-origin:([^;]+);--i:(\d+);--k:(\d+)" d="([^"]+)"\/>/g;

/**
 * The port's generated markup read into its parts, so React draws exactly it (the test renders it back and compares).
 * It reads the designer's generated file, never free text.
 */
export function readMark(markup: string): MarkSpec {
  const viewBox = VIEW_BOX.exec(markup)?.[1];
  const wrapClass = WRAP.exec(markup)?.[1];
  if (!viewBox || !wrapClass) throw new Error("variants.json: a mark without its viewBox or its wrapper");
  const petals = [...markup.matchAll(PETAL)].map(([, className, origin, i, k, d]) => ({
    className,
    origin,
    i: Number(i),
    k: Number(k),
    d,
  }));
  return { viewBox, wrapClass, petals };
}

export const MARKS: Readonly<Record<Shape, MarkSpec>> = { eight: readMark(MARKUP.eight), four: readMark(MARKUP.four) };
