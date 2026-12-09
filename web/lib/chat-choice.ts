/**
 * The PO's own model for René's chat (ADR-062, TC.14), as this browser keeps it: pure functions only (no React, no
 * fetch, no runtime import), so `api/tests/test_chat_choice.py` runs them under Node, without a browser.
 *
 * A choice is a provider and one of its models. Stored since TC.14 as JSON (`{"provider":"mistral","model":
 * "mistral-small-2603"}`); before, as the bare provider (`local`, `mistral`), which still reads: the provider with no
 * model, i.e. the console's model of it when the console chose that provider, else its default (as the API resolves
 * it). A menu item names a choice as `provider:model`.
 */
import type { ChatModel } from "./health";

export type ChatChoice = { provider: ChatModel; model: string | null };

const PROVIDERS: readonly string[] = ["local", "mistral"];

const isProvider = (value: unknown): value is ChatModel => typeof value === "string" && PROVIDERS.includes(value);

function choice(provider: unknown, model: unknown): ChatChoice | null {
  if (!isProvider(provider)) return null;
  return { provider, model: typeof model === "string" && model !== "" ? model : null };
}

/** What `localStorage` holds, read: the JSON form, the older bare provider, or no choice (anything else). */
export function parseChoice(stored: string | null): ChatChoice | null {
  if (stored === null) return null;
  if (isProvider(stored)) return { provider: stored, model: null }; // before TC.14
  try {
    const value: unknown = JSON.parse(stored);
    if (typeof value !== "object" || value === null) return null;
    const { provider, model } = value as Record<string, unknown>;
    return choice(provider, model);
  } catch {
    return null; // not JSON: a value this app never wrote
  }
}

/** What `localStorage` keeps. */
export function serializeChoice(value: ChatChoice): string {
  return JSON.stringify({ provider: value.provider, model: value.model });
}

/** A menu item's value: `mistral:mistral-small-2603` (a provider has no colon; a model may, `gemma:2b`). */
export function choiceValue(provider: ChatModel, model: string): string {
  return `${provider}:${model}`;
}

/** A menu item's value, read back; null for anything else (the « default » item). */
export function parseChoiceValue(value: string): ChatChoice | null {
  const cut = value.indexOf(":");
  return cut === -1 ? null : choice(value.slice(0, cut), value.slice(cut + 1));
}
