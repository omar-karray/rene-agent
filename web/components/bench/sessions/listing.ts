/**
 * The Sessions page's small rules, pure and tested: a model as `provider:model`, the models a filter offers, the one
 * a launch preselects, the sessions picked for Results, code's tally as words, and a launch's body from the dialog.
 */
import type { BenchMode, ModelOption, NewSessions, SessionRow, Tally } from "../api";

/** A model as the bench writes it everywhere: `provider:model`. */
export const modelLabel = (m: { provider: string; model: string }) => `${m.provider}:${m.model}`;

/** `provider:model` read back (the provider never holds a colon; a model may). */
export function parseModel(label: string): { provider: string; model: string } | null {
  const at = label.indexOf(":");
  return at > 0 ? { provider: label.slice(0, at), model: label.slice(at + 1) } : null;
}

/** The models a filter offers: those the bench offers now and those the sessions listed ran on, each once, sorted. */
export function modelChoices(options: ModelOption[], rows: SessionRow[]): string[] {
  return [...new Set([...options.map(modelLabel), ...rows.map(modelLabel)])].sort();
}

/** The model a new session starts on: the default that can answer, else the first that can, else none. */
export function defaultModel(options: ModelOption[]): string | null {
  const open = options.filter((m) => !m.refused);
  const found = open.find((m) => m.default) ?? open[0];
  return found ? modelLabel(found) : null;
}

/** Results with these sessions selected (the Results page reads `?sessions=`). */
export const resultsHref = (ids: readonly number[]) => `/console/bench/results?sessions=${[...ids].sort((a, b) => a - b).join(",")}`;

/** The ids with `id` added, or taken out when it was there. */
export const toggledId = (ids: readonly number[], id: number) => (ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id]);

export type TallyPart = "passed" | "partial" | "failed" | "unchecked" | "unscored" | "notAnswered";

/** Code's tally as the parts above 0, in reading order; not answered summed over its kinds. */
export function tallyParts(t: Tally): [TallyPart, number][] {
  const notAnswered = Object.values(t.not_answered ?? {}).reduce((a, b) => a + (b ?? 0), 0);
  const parts: [TallyPart, number][] = [
    ["passed", t.passed ?? 0],
    ["partial", t.partial ?? 0],
    ["failed", t.failed ?? 0],
    ["unchecked", t.unchecked ?? 0],
    ["unscored", t.unscored ?? 0],
    ["notAnswered", notAnswered],
  ];
  return parts.filter(([, n]) => n > 0);
}

/** Which of a set's questions a launch asks. */
export type Pick = { kind: "all" } | { kind: "first"; n: number } | { kind: "some"; ids: string[] };

/** What the « New session » dialog holds before launch. */
export type Draft = {
  setId: string;
  /** `provider:model`. */
  model: string;
  mode: BenchMode;
  pick: Pick;
  repeat: number;
  writes: boolean;
  name: string;
  description: string;
};

export const MAX_REPEAT = 10; // api/app/bench/routes/asking.py
export const DESCRIPTION_CHARS = 2000; // api/app/bench/model.py

/** The launch's body, or why it cannot go yet. */
export function launchBody(d: Draft): { body: NewSessions } | { blocked: "set" | "model" | "questions" } {
  const chosen = parseModel(d.model);
  if (!d.setId) return { blocked: "set" };
  if (!chosen) return { blocked: "model" };
  if (d.pick.kind === "some" && d.pick.ids.length === 0) return { blocked: "questions" };
  return {
    body: {
      set_id: d.setId,
      provider: chosen.provider,
      model: chosen.model,
      mode: d.mode,
      questions: d.pick.kind === "some" ? d.pick.ids : null,
      limit: d.pick.kind === "first" ? d.pick.n : null,
      writes: d.writes,
      repeat: Math.min(Math.max(Math.trunc(d.repeat) || 1, 1), MAX_REPEAT),
      name: d.name.trim() || null,
      description: d.description.trim() || null,
    },
  };
}
