/**
 * The model chip under René's composer and its menu (rev 2 layer 5), as pure rules: the skill menu's sibling. The chip
 * names the model that answers (violet: it writes); the menu lists what the PO can pick for this browser (`chat-model.ts`,
 * ADR-062, TC.14): « Par défaut » (the console's choice), then the models grouped by where they run, self-hosted or cloud,
 * each with its name, its id and its host. A provider that cannot answer now is closed with its reason, in the words of
 * the health data (`GET /api/health/llm`); while a turn runs every choice waits. One calm line under the composer when
 * the model that answers is down, when the PO's choice no longer applies, or when the list does not answer.
 *
 * No React, no DOM: `node --test` reads it as it is (lib/model-menu.test.ts walks every state in French and English).
 */
import { choiceValue, type ChatChoice } from "./chat-choice.ts";
import {
  allowedModels,
  chatModel,
  chatProvider,
  modelFamily,
  shortModel,
  usableChoice,
  type ChatModel,
  type LlmHealth,
  type ProviderHealth,
} from "./health.ts";

/** The menu's value for « the console's choice » (no choice kept by this browser). */
export const DEFAULT_VALUE = "default";

/** Where a provider runs: the menu's two groups. */
export type ModelPlace = "self" | "cloud";

const PLACE: Record<ChatModel, ModelPlace> = { local: "self", mistral: "cloud" };
const ORDER: readonly ChatModel[] = ["local", "mistral"];

type Problem = Exclude<ProviderHealth["status"], "ok">;

/** Words the dictionary already has (`ai.hosts`, `badge.providers`, `badge.problems`), passed in by the caller. */
export type ModelMenuNames = {
  /** Where a model runs, while the API gives no label: « Mac mini », « Mistral ». */
  hosts: Record<ChatModel, string>;
  /** The chip's provider word: « Local », « Mistral ». */
  chips: Record<ChatModel, string>;
  problems: Record<Problem, string>;
};

export type ModelMenuWords = {
  chipLabel: (name: string) => string;
  /** The chip while the list does not answer. */
  unknown: string;
  menuTitle: string;
  byDefault: string;
  byDefaultLine: (label: string) => string;
  groups: Record<ModelPlace, string>;
  /** Why a provider is closed: the cloud one until the data is pseudonymized, no key, or its health. */
  locked: string;
  noKey: string;
  down: (host: string, problem: string) => string;
  loading: string;
  listFailed: string;
  /** Why the choices wait: a turn runs. */
  busy: string;
  hint: string;
  errors: {
    down: (host: string, problem: string) => string;
    fallback: (label: string) => string;
    failed: string;
  };
};

export type ModelList = "loading" | "failed" | LlmHealth;

export type ModelMenuInput = { health: ModelList; choice: ChatChoice | null; running: boolean };

export type ModelOption = {
  value: string;
  /** « gemma-4 »: the family, as the chip says it. */
  name: string;
  /** « gemma-4-26b-a4b-qat »: the id without its organisation. */
  id: string;
  /** Where it runs, or why it cannot be chosen now. */
  line: string;
  current: boolean;
  disabled: boolean;
  /** True when `line` is a reason: the row is closed. */
  closed: boolean;
};

export type ModelGroup = { place: ModelPlace; heading: string; options: readonly ModelOption[] };

export type ModelMenuView = {
  label: string;
  /** The label's two parts: the model's name (« gemma-4 », kept when the composer is narrow) and where it runs. */
  name: string;
  where: string | null;
  ariaLabel: string;
  /** The full model id, for the chip's tooltip; null when unknown. */
  title: string | null;
  /** The menu's value: the item checked. */
  value: string;
  byDefault: { line: string; current: boolean; disabled: boolean } | null;
  groups: readonly ModelGroup[];
  /** The line that stands in for the list (loading, failed), or null. */
  listLine: string | null;
  /** Why the choices are closed now, or null. The chip itself always opens to read. */
  locked: string | null;
  hint: string;
  /** The calm line under the composer, or null. */
  errorLine: string | null;
};

function host(llm: LlmHealth, provider: ChatModel, n: ModelMenuNames): string {
  return llm.providers.find((p) => p.provider === provider)?.label || n.hosts[provider];
}

/** Why the chat cannot use a provider now, or null: locked, no key (ADR-058), or its health says it does not answer. */
export function providerReason(llm: LlmHealth, health: ProviderHealth, w: ModelMenuWords, n: ModelMenuNames): string | null {
  if (health.locked) return w.locked;
  if (health.refusal !== null) return w.noKey;
  return health.status === "ok" ? null : w.down(host(llm, health.provider, n), n.problems[health.status]);
}

/** Everything the model chip, its menu and its line show, from the providers' health and the PO's choice. */
export function modelMenu(input: ModelMenuInput, w: ModelMenuWords, n: ModelMenuNames): ModelMenuView | null {
  const { health, choice, running } = input;
  const locked = running ? w.busy : null;
  if (health === "loading") return null;
  if (health === "failed") {
    return {
      label: w.unknown,
      name: w.unknown,
      where: null,
      ariaLabel: w.chipLabel(w.unknown),
      title: null,
      value: DEFAULT_VALUE,
      byDefault: null,
      groups: [],
      listLine: w.listFailed,
      locked,
      hint: w.hint,
      errorLine: w.errors.failed,
    };
  }
  const llm = health;
  const active = chatProvider(llm, choice);
  const model = chatModel(llm, choice);
  const usable = usableChoice(llm, choice);
  const label = model ? `${modelFamily(model)} · ${n.chips[active]}` : n.chips[active];
  const value = usable && model ? choiceValue(usable.provider, model) : DEFAULT_VALUE;
  const groups: ModelGroup[] = [];
  for (const place of ["self", "cloud"] as const) {
    const options = ORDER.filter((p) => PLACE[p] === place).flatMap((provider) => {
      const h = llm.providers.find((p) => p.provider === provider);
      if (!h) return [];
      const reason = providerReason(llm, h, w, n);
      return allowedModels(h).map((m) => ({
        value: choiceValue(provider, m),
        name: modelFamily(m),
        id: shortModel(m),
        line: reason ?? host(llm, provider, n),
        current: choiceValue(provider, m) === value,
        disabled: locked !== null || reason !== null,
        closed: reason !== null,
      }));
    });
    if (options.length) groups.push({ place, heading: w.groups[place], options });
  }
  const consoleModel = llm.chat_default_model;
  const consoleLabel = consoleModel
    ? `${modelFamily(consoleModel)} · ${host(llm, llm.chat_default, n)}`
    : host(llm, llm.chat_default, n);
  return {
    label,
    name: model ? modelFamily(model) : n.chips[active],
    where: model ? n.chips[active] : null,
    ariaLabel: w.chipLabel(label),
    title: model,
    value,
    byDefault: { line: w.byDefaultLine(consoleLabel), current: value === DEFAULT_VALUE, disabled: locked !== null },
    groups,
    listLine: null,
    locked,
    hint: w.hint,
    errorLine: errorLine(llm, choice, active, model, w, n),
  };
}

/** The model that answers is down; else the PO's choice no longer applies (its provider refused, its model dropped). */
function errorLine(
  llm: LlmHealth,
  choice: ChatChoice | null,
  active: ChatModel,
  model: string | null,
  w: ModelMenuWords,
  n: ModelMenuNames,
): string | null {
  const health = llm.providers.find((p) => p.provider === active);
  if (health && health.status !== "ok") return w.errors.down(host(llm, active, n), n.problems[health.status]);
  if (choice === null) return null;
  const usable = usableChoice(llm, choice);
  const dropped = usable === null || (choice.model !== null && usable.model === null);
  if (!dropped) return null;
  const answering = model ? `${modelFamily(model)} · ${host(llm, active, n)}` : host(llm, active, n);
  return w.errors.fallback(answering);
}
