/**
 * A session's name as the « New session » dialog shows it before launch, mirroring api/app/bench/naming.py: the model's
 * slug and four hex digits, a typed name normalised the same way, repeated passes `name`, `name-2`… The API stays the
 * judge (it normalises again and refuses a name taken); this only lets the PO see the name before it is sent. Pure.
 */

export const NAME_CHARS = 60;
const SLUG_CHARS = 50;
const FALLBACK = "model";

/** Lowercase, every run of characters outside `a-z 0-9 .` one `-`, no `-` or `.` at either end. */
const normal = (text: string) => text.toLowerCase().replace(/[^a-z0-9.]+/g, "-").replace(/^[-.]+|[-.]+$/g, "");

/** The model's part of a name: `google/gemma-4-26b-a4b` → `gemma-4-26b-a4b`. */
export function slug(model: string): string {
  const last = model.split("/").pop() ?? "";
  const cut = normal(last).slice(0, SLUG_CHARS).replace(/^[-.]+|[-.]+$/g, "");
  return cut || FALLBACK;
}

/** Four random hex digits (`random` in [0, 1), as `Math.random`). */
export const hex = (random: () => number = Math.random) => Math.floor(random() * 0x10000).toString(16).padStart(4, "0");

/** A new name: the model's slug and four hex digits. */
export const newName = (model: string, digits: string) => `${slug(model)}-${digits}`;

/** A typed name in the bench's form, or why the API will refuse it. */
export function normalised(name: string): { name: string } | { refused: "empty" | "long" } {
  const found = normal(name);
  if (!found) return { refused: "empty" };
  if (found.length > NAME_CHARS) return { refused: "long" };
  return { name: found };
}

/** The names of a launch's passes: `base`, then `base-2`, `base-3`… */
export const passes = (base: string, repeat: number) => [base, ...Array.from({ length: Math.max(repeat - 1, 0) }, (_, i) => `${base}-${i + 2}`)];
