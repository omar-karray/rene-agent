/**
 * The workbench's two chats, as this browser keeps them and as their headers name them (lane D): pure functions only
 * (type imports, no runtime import), so `api/tests/test_bench_chats.py` runs them under Node, without a browser.
 *
 * Each chat holds a model choice or none: « No model » sits a chat out of the session, the launches ask only the
 * other. A choice is a provider and one of its models (null: the model the API configures for it), named in the header
 * by its provider's place and the real model, read from `GET /health/llm` (« Mac mini · gemma-4-26b-a4b-qat »).
 *
 * A chat also picks its tool set (ADR-073): the classic tools or the six, or null for the API's global setting
 * (`ASSISTANT_TOOLS`, the product chat's), so a session compares one model on both sets (« gemma · classic » vs
 * « gemma · six »). Changing the model keeps the tool set, and the reverse.
 *
 * In conversation, a question is found in a chat by its turn: `turnIn` picks it from the question's turns, and
 * `lineOfTurn` finds the turn's first line among the thread's lines as drawn (René's thread draws one element per
 * line, a turn's consecutive tool calls grouped in one).
 */
import type { ChatModel } from "@/lib/health";

export const SLOT_NAMES = ["a", "b"] as const;
export type ChatSlotName = (typeof SLOT_NAMES)[number];

/** René's two tool sets (`api/app/graphs/assistant_toolsets.py`). */
export const TOOL_SETS = ["classic", "six"] as const;
export type ToolSetName = (typeof TOOL_SETS)[number];

/** The model a chat asks on: a provider and one of its models (null: the configured one), and its tool set (null: the
 * API's global setting). */
export type ModelChoice = { provider: ChatModel; model: string | null; tools: ToolSetName | null };
/** Each chat's choice; null: « No model », the chat sits the session out. */
export type ChatChoices = Record<ChatSlotName, ModelChoice | null>;

/** A provider as `GET /health/llm` lists it: its configured model and the ones that may be chosen. */
export type ListedProvider = { provider: string; model: string | null; models?: string[]; refusal?: string | null };

export const PROVIDERS: readonly ChatModel[] = ["local", "mistral"];
export const PROVIDER_LABEL: Record<ChatModel, string> = { local: "Mac mini", mistral: "Mistral" };
export const CHATS_KEY = "po-copilot.console.bench-chats.v2";
export const DEFAULT_CHATS: ChatChoices = { a: { provider: "local", model: null, tools: null }, b: null };

const isProvider = (value: unknown): value is ChatModel => typeof value === "string" && (PROVIDERS as string[]).includes(value);
const isToolSet = (value: unknown): value is ToolSetName => typeof value === "string" && (TOOL_SETS as readonly string[]).includes(value);

function choiceOf(value: unknown): ModelChoice | null {
  if (typeof value !== "object" || value === null) return null;
  const { provider, model, tools } = value as Record<string, unknown>;
  if (!isProvider(provider)) return null;
  return { provider, model: typeof model === "string" && model !== "" ? model : null, tools: isToolSet(tools) ? tools : null };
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

/** « Mac mini · google/gemma-4-26b-a4b-qat »; the provider alone while its model is unknown. */
export function modelLabel(choice: ModelChoice, providers: readonly ListedProvider[]): string {
  const name = modelName(choice, providers);
  return name ? `${PROVIDER_LABEL[choice.provider]} · ${name}` : PROVIDER_LABEL[choice.provider];
}

/** « Mac mini · google/gemma-4-26b-a4b-qat · six »: the model and the tool set the chat names; the model alone on the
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
  return { ...choice, tools: isToolSet(value) ? value : null };
}

/** The chat's choice with the model picked in its menu; its tool set kept. Null: « No model ». */
export function withModel(current: ModelChoice | null, picked: ModelChoice | null): ModelChoice | null {
  return picked === null ? null : { ...picked, tools: current?.tools ?? null };
}

/** What a chat's menu offers: per provider its configured model (null), then its other models; the current choice
 * always among them, even when the API no longer lists it. */
export function modelOptions(providers: readonly ListedProvider[], current: ModelChoice | null): ModelChoice[] {
  const options: ModelChoice[] = PROVIDERS.flatMap((provider) => {
    const listed = providers.find((p) => p.provider === provider);
    const others = (listed?.models ?? []).filter((m) => m !== listed?.model);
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
