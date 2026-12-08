/**
 * The workbench's two chats, as this browser keeps them and as their headers name them (lane D): pure functions only
 * (type imports, no runtime import), so `api/tests/test_bench_chats.py` runs them under Node, without a browser.
 *
 * Each chat holds a model choice or none: « No model » sits a chat out of the session, the launches ask only the
 * other. A choice is a provider and one of its models (null: the model the API configures for it), named in the header
 * by where its provider runs and the real model, both read from `GET /health/llm` (« Mac mini · gemma-4-26b-a4b-qat »:
 * the label is `LOCAL_LLM_LABEL`, TC.21).
 *
 * A chat also picks its tool set (ADR-073): v1, the classic tools, or v2, the six, or null for the API's global
 * setting (`ASSISTANT_TOOLS`, the product chat's), so a session compares one model on both sets (« gemma · v1 » vs
 * « gemma · v2.2 », by the revision its runs record, ADR-084). Changing the model keeps the tool set, and the reverse.
 * A choice this browser kept before the sets were renamed (`classic`, `six`) is read as v1, v2 (`toolSetOf`).
 *
 * In conversation, a question is found in a chat by its turn: `turnIn` picks it from the question's turns, and
 * `lineOfTurn` finds the turn's first line among the thread's lines as drawn (René's thread draws one element per
 * line, a turn's consecutive tool calls grouped in one).
 */
import type { ChatModel } from "@/lib/health";

export const SLOT_NAMES = ["a", "b"] as const;
export type ChatSlotName = (typeof SLOT_NAMES)[number];

/** René's two tool sets (`api/app/assistant/tools/sets/`): v1, the classic tools; v2, the six. */
export const TOOL_SETS = ["v1", "v2"] as const;
export type ToolSetName = (typeof TOOL_SETS)[number];
/** What each set holds, for its menu item's hint. */
export const TOOL_SET_HINT: Record<ToolSetName, string> = { v1: "the classic named tools", v2: "the six general tools" };
/** The sets' names before ADR-084, still read (a choice this browser kept, a run row): never written again. */
const TOOL_SET_ALIASES: Record<string, ToolSetName> = { classic: "v1", six: "v2" };

/** The model a chat asks on: a provider and one of its models (null: the configured one), and its tool set (null: the
 * API's global setting). */
export type ModelChoice = { provider: ChatModel; model: string | null; tools: ToolSetName | null };
/** Each chat's choice; null: « No model », the chat sits the session out. */
export type ChatChoices = Record<ChatSlotName, ModelChoice | null>;

/** A provider as `GET /health/llm` lists it: where it runs, its configured model and the ones that may be chosen. */
export type ListedProvider = {
  provider: string;
  /** « Mac mini », « Mistral » (TC.21); absent from an older API. */
  label?: string;
  model: string | null;
  /** The product's models. */
  models?: string[];
  /** The lab's extra models (TC.30): the workbench may ask on them too, the product never. */
  lab_models?: string[];
  refusal?: string | null;
};

export const PROVIDERS: readonly ChatModel[] = ["local", "mistral"];
/** A provider's name until the API says where it runs (an older API, or before `GET /health/llm` answers). */
const FALLBACK_LABEL: Record<ChatModel, string> = { local: "Self-hosted", mistral: "Mistral" };
export const CHATS_KEY = "po-copilot.console.bench-chats.v2";
export const DEFAULT_CHATS: ChatChoices = { a: { provider: "local", model: null, tools: null }, b: null };

const isProvider = (value: unknown): value is ChatModel => typeof value === "string" && (PROVIDERS as string[]).includes(value);
/** A tool set's name, an old one read as today's (`six` → `v2`); null for anything else. */
export function toolSetOf(value: unknown): ToolSetName | null {
  if (typeof value !== "string") return null;
  const name = TOOL_SET_ALIASES[value] ?? value;
  return (TOOL_SETS as readonly string[]).includes(name) ? (name as ToolSetName) : null;
}

function choiceOf(value: unknown): ModelChoice | null {
  if (typeof value !== "object" || value === null) return null;
  const { provider, model, tools } = value as Record<string, unknown>;
  if (!isProvider(provider)) return null;
  return { provider, model: typeof model === "string" && model !== "" ? model : null, tools: toolSetOf(tools) };
}

/** What the key holds, read: each chat's choice or null; anything unreadable falls back to the default. */
export function parseChats(raw: string | null): ChatChoices {
  if (!raw) return DEFAULT_CHATS;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_CHATS;
    const { a, b } = value as Record<string, unknown>;
    return { a: choiceOf(a), b: choiceOf(b) };
  } catch {
    return DEFAULT_CHATS;
  }
}

/** The model a choice runs on: its own, else its provider's configured one; null while the API does not say. */
export function modelName(choice: ModelChoice, providers: readonly ListedProvider[]): string | null {
  return choice.model ?? providers.find((p) => p.provider === choice.provider)?.model ?? null;
}

/** Where a provider runs, as the API names it (« Mac mini », `LOCAL_LLM_LABEL`); a neutral name until it does. */
export function providerLabel(provider: ChatModel, providers: readonly ListedProvider[]): string {
  return providers.find((p) => p.provider === provider)?.label || FALLBACK_LABEL[provider];
}

/** « Mac mini · google/gemma-4-26b-a4b-qat »; the provider alone while its model is unknown. */
export function modelLabel(choice: ModelChoice, providers: readonly ListedProvider[]): string {
  const name = modelName(choice, providers);
  const where = providerLabel(choice.provider, providers);
  return name ? `${where} · ${name}` : where;
}

/** « Mac mini · google/gemma-4-26b-a4b-qat · v2 »: the model and the tool set the chat names; the model alone on the
 * global setting. */
export function chatLabel(choice: ModelChoice, providers: readonly ListedProvider[]): string {
  const model = modelLabel(choice, providers);
  return choice.tools ? `${model} · ${choice.tools}` : model;
}

/** A tool-set menu item's value: "" for the global setting. */
export function toolsValue(choice: ModelChoice | null): string {
  return choice?.tools ?? "";
}

/** The chat's choice with the tool set picked in its menu ("" : the global setting); its model kept. */
export function withTools(choice: ModelChoice, value: string): ModelChoice {
  return { ...choice, tools: toolSetOf(value) };
}

/** The chat's choice with the model picked in its menu; its tool set kept. Null: « No model ». */
export function withModel(current: ModelChoice | null, picked: ModelChoice | null): ModelChoice | null {
  return picked === null ? null : { ...picked, tools: current?.tools ?? null };
}

/** What a chat's menu offers: per provider its configured model (null), then its other models, the lab's last (the
 * workbench is the lab, TC.30); the current choice always among them, even when the API no longer lists it. */
export function modelOptions(providers: readonly ListedProvider[], current: ModelChoice | null): ModelChoice[] {
  const options: ModelChoice[] = PROVIDERS.flatMap((provider) => {
    const listed = providers.find((p) => p.provider === provider);
    const others = [...(listed?.models ?? []), ...(listed?.lab_models ?? [])].filter((m) => m !== listed?.model);
    return [{ provider, model: null, tools: null }, ...others.map((model) => ({ provider, model, tools: null }))];
  });
  const known = current === null || options.some((o) => optionValue(o) === optionValue(current));
  return known ? options : [...options, current];
}

/** A menu item's value: "" for « No model », else `provider:model` (`provider:` for the configured one). */
export function optionValue(choice: ModelChoice | null): string {
  return choice === null ? "" : `${choice.provider}:${choice.model ?? ""}`;
}

/** A menu item's value, read back; null for « No model » or anything else. */
export function parseOptionValue(value: string): ModelChoice | null {
  const cut = value.indexOf(":");
  return cut === -1 ? null : choiceOf({ provider: value.slice(0, cut), model: value.slice(cut + 1) });
}

/** The chats that take part: the ones with a model. */
export function activeSlots(chats: ChatChoices): ChatSlotName[] {
  return SLOT_NAMES.filter((slot) => chats[slot] !== null);
}

/** The chats a session may ask: on a set taken from a real conversation (TC.31), the chat that shows its recording is
 * never asked again, whatever its menu holds (null: every chat may be asked). */
export function askable(chats: ChatChoices, recorded: ChatSlotName | null): ChatChoices {
  return recorded === null ? chats : { ...chats, [recorded]: null };
}

/** The chats « Launch all » asks, each with its model (the API's `chats`). */
export function chosen(chats: ChatChoices): Partial<Record<ChatSlotName, ModelChoice>> {
  const asked: Partial<Record<ChatSlotName, ModelChoice>> = {};
  for (const slot of SLOT_NAMES) {
    const choice = chats[slot];
    if (choice !== null) asked[slot] = choice;
  }
  return asked;
}

/** A new session's label: « Mac mini · gemma vs Mistral · mistral-medium-2604 », each chat's tool set after its
 * model when it names one, one chat alone named alone; null with no chat (the API then dates it). */
export function sessionLabel(chats: ChatChoices, providers: readonly ListedProvider[]): string | null {
  const names = activeSlots(chats).map((slot) => chatLabel(chats[slot] as ModelChoice, providers));
  return names.length ? names.join(" vs ") : null;
}

/** Where a question was asked in a conversation (the API's `turns`, oldest first). */
export type TurnPlace = { thread_id: string; turn: number };

/** The question's latest turn in the thread `threadId`; null when it was not asked there. */
export function turnIn(turns: readonly TurnPlace[], threadId: string | null): number | null {
  const found = turns.filter((t) => threadId !== null && t.thread_id === threadId);
  return found.length ? found[found.length - 1].turn : null;
}

/** A line of René's thread as it is drawn (lib/chat-view.ts `segments`): a turn's grouped tool calls, or one entry. */
export type ThreadLine = { kind: "tools" } | { kind: "entry"; entry: { kind: string; turn: number } };

/**
 * The index of the turn's first line (the PO's message) among the thread's lines as drawn; null when not there. Lines,
 * not entries: a turn's consecutive tool calls are one line, so counting entries lands further down the thread for
 * each turn that chained tools.
 */
export function lineOfTurn(lines: readonly ThreadLine[], turn: number): number | null {
  const index = lines.findIndex((l) => l.kind === "entry" && l.entry.kind === "user" && l.entry.turn === turn);
  return index === -1 ? null : index;
}
