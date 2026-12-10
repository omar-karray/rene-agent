/**
 * One colour per model, by provider, never by rank (globals.css `--model-1`, `--model-2`, `--model-other`): the first
 * self-hosted model is always the first colour and the first cloud model the second, whatever the selection holds,
 * so a model keeps its colour from one pass to the next. A comparison's two sides take the same tokens.
 */
import type { ModelRef, Side, SideKey } from "./types";

export type ModelColor = "model-1" | "model-2" | "model-other";

/** The CSS value of a token, for a chart's fill or a swatch. */
export const COLOR: Record<ModelColor, string> = {
  "model-1": "var(--model-1)",
  "model-2": "var(--model-2)",
  "model-other": "var(--model-other)",
};

/** Each model's token; any model past the first local and the first cloud one is grey, told apart by its name. */
export function modelColors(models: readonly Pick<ModelRef, "key" | "provider">[]): Map<string, ModelColor> {
  const colors = new Map<string, ModelColor>();
  let local = false;
  let cloud = false;
  for (const m of models) {
    if (m.provider === "local" && !local) {
      colors.set(m.key, "model-1");
      local = true;
    } else if (m.provider !== "local" && !cloud) {
      colors.set(m.key, "model-2");
      cloud = true;
    } else {
      colors.set(m.key, "model-other");
    }
  }
  return colors;
}

/** Each side's token: the self-hosted model's `--model-1`, the cloud's `--model-2`; two sides on one provider (two
 * sessions of one model, before and after a prompt) take the two tokens in order, A then B. */
export function sideColors(sides: readonly Pick<Side, "provider">[]): Record<SideKey, ModelColor> {
  const of = (s: Pick<Side, "provider"> | undefined): ModelColor => (s?.provider === "local" ? "model-1" : "model-2");
  const a = of(sides[0]);
  const b = of(sides[1]);
  return a === b ? { a: "model-1", b: "model-2" } : { a, b };
}
