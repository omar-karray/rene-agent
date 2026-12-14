// The model chip and its menu (lib/model-menu.ts): the skill menu's sibling, in every state, French and English.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { LlmHealth, ProviderHealth } from "./health.ts";
import { MODEL_MENU_EN } from "./i18n/model-menu-en.ts";
import { MODEL_MENU_FR } from "./i18n/model-menu-fr.ts";
import { DEFAULT_VALUE, modelMenu, type ModelMenuNames } from "./model-menu.ts";

const FR_NAMES: ModelMenuNames = {
  hosts: { local: "Serveur maison", mistral: "Cloud" },
  chips: { local: "Local", mistral: "Mistral" },
  problems: { unreachable: "injoignable", misconfigured: "mal configuré", model_missing: "modèle absent" },
};
const EN_NAMES: ModelMenuNames = {
  ...FR_NAMES,
  problems: { unreachable: "unreachable", misconfigured: "misconfigured", model_missing: "model missing" },
};

const LOCAL: ProviderHealth = {
  provider: "local",
  status: "ok",
  label: "Atelier",
  model: "acme/lumen-4-26b-a4b-qat",
  models: ["acme/lumen-4-26b-a4b-qat", "acme/orbit-2-27b"],
  latency_ms: 700,
  detail: "",
  locked: false,
  refusal: null,
};
const CLOUD: ProviderHealth = {
  provider: "mistral",
  status: "ok",
  label: "Mistral",
  model: "mistral-medium-2604",
  models: ["mistral-medium-2604"],
  latency_ms: 900,
  detail: "",
  locked: false,
  refusal: null,
};

function health(local: Partial<ProviderHealth> = {}, cloud: Partial<ProviderHealth> = {}): LlmHealth {
  return {
    active: "local",
    default: "local",
    chat_default: "local",
    chat_default_model: "acme/lumen-4-26b-a4b-qat",
    providers: [
      { ...LOCAL, ...local },
      { ...CLOUD, ...cloud },
    ],
  };
}

const view = (input: Parameters<typeof modelMenu>[0], fr = true) =>
  modelMenu(input, fr ? MODEL_MENU_FR : MODEL_MENU_EN, fr ? FR_NAMES : EN_NAMES);

test("no choice: the chip names the console's model, « Par défaut » is checked, the models grouped by where they run", () => {
  const v = view({ health: health(), choice: null, running: false });
  assert.ok(v);
  assert.equal(v.label, "lumen-4 · Local");
  assert.deepEqual([v.name, v.where], ["lumen-4", "Local"]);
  assert.equal(v.ariaLabel, "Modèle : lumen-4 · Local. Changer de modèle");
  assert.equal(v.title, "acme/lumen-4-26b-a4b-qat");
  assert.equal(v.value, DEFAULT_VALUE);
  assert.deepEqual(v.byDefault, { line: "Choisi dans la console : lumen-4 · Atelier", current: true, disabled: false });
  assert.deepEqual(
    v.groups.map((g) => [g.heading, g.options.map((o) => [o.name, o.id, o.line, o.current, o.disabled])]),
    [
      [
        "Auto-hébergé",
        [
          ["lumen-4", "lumen-4-26b-a4b-qat", "Atelier", false, false],
          ["orbit-2", "orbit-2-27b", "Atelier", false, false],
        ],
      ],
      ["Cloud", [["mistral-medium", "mistral-medium-2604", "Mistral", false, false]]],
    ],
  );
  assert.equal(v.locked, null);
  assert.equal(v.errorLine, null);
  assert.equal(v.listLine, null);
});

test("a chosen model: its row is checked, the chip names it", () => {
  const v = view({ health: health(), choice: { provider: "local", model: "acme/orbit-2-27b" }, running: false });
  assert.ok(v);
  assert.equal(v.label, "orbit-2 · Local");
  assert.equal(v.value, "local:acme/orbit-2-27b");
  assert.equal(v.byDefault?.current, false);
  const checked = v.groups.flatMap((g) => g.options).filter((o) => o.current);
  assert.deepEqual(
    checked.map((o) => o.name),
    ["orbit-2"],
  );
});

test("a provider that cannot answer: its rows closed, with the health's words as the reason", () => {
  const down = view({ health: health({}, { status: "unreachable" }), choice: null, running: false });
  const cloud = down?.groups.find((g) => g.place === "cloud")?.options[0];
  assert.deepEqual([cloud?.line, cloud?.disabled, cloud?.closed], ["Mistral : injoignable", true, true]);
  const noKey = view({ health: health({}, { refusal: "no key" }), choice: null, running: false });
  assert.equal(noKey?.groups[1].options[0].line, "Aucune clé d'API sur le serveur");
  const locked = view({ health: health({}, { locked: true, refusal: "locked" }), choice: null, running: false }, false);
  assert.equal(locked?.groups[1].options[0].line, "Locked until the data is pseudonymized");
  // the self-hosted rows stay open
  assert.ok(down?.groups[0].options.every((o) => !o.disabled));
  assert.equal(down?.errorLine, null);
});

test("while a turn runs: every choice waits, with its reason on top", () => {
  const v = view({ health: health(), choice: null, running: true });
  assert.equal(v?.locked, "Une réponse est en cours : vous changerez de modèle une fois qu'elle sera finie.");
  assert.equal(v?.byDefault?.disabled, true);
  assert.ok(v?.groups.flatMap((g) => g.options).every((o) => o.disabled && !o.closed));
});

test("the calm line: the model that answers is down", () => {
  const v = view({ health: health({ status: "unreachable" }), choice: null, running: false });
  assert.equal(v?.errorLine, "Atelier : injoignable. Choisissez un autre modèle pour la prochaine réponse.");
  const en = view({ health: health({ status: "model_missing" }), choice: null, running: false }, false);
  assert.equal(en?.errorLine, "Atelier: model missing. Choose another model for the next answer.");
});

test("the calm line: the PO's choice no longer applies, and who answers instead", () => {
  const refused = view({ health: health({}, { refusal: "no key" }), choice: { provider: "mistral", model: null }, running: false });
  assert.equal(refused?.errorLine, "Votre modèle n'est plus proposé : René répond avec lumen-4 · Atelier.");
  assert.equal(refused?.value, DEFAULT_VALUE);
  const dropped = view({ health: health(), choice: { provider: "local", model: "acme/gone-1" }, running: false });
  assert.equal(dropped?.errorLine, "Votre modèle n'est plus proposé : René répond avec lumen-4 · Atelier.");
});

test("the list: nothing while loading, a quiet chip and its line when it does not answer", () => {
  assert.equal(view({ health: "loading", choice: null, running: false }), null);
  const v = view({ health: "failed", choice: null, running: false }, false);
  assert.equal(v?.label, "Model");
  assert.equal(v?.listLine, "The model list does not answer right now.");
  assert.equal(v?.errorLine, "The model list does not answer right now.");
  assert.deepEqual(v?.groups, []);
});

test("a provider the API does not send: its group is left out", () => {
  const only = { ...health(), providers: [LOCAL] };
  const v = view({ health: only, choice: null, running: false });
  assert.deepEqual(
    v?.groups.map((g) => g.place),
    ["self"],
  );
});

test("French and English say the same things", () => {
  assert.deepEqual(Object.keys(MODEL_MENU_EN).sort(), Object.keys(MODEL_MENU_FR).sort());
  assert.deepEqual(Object.keys(MODEL_MENU_EN.errors).sort(), Object.keys(MODEL_MENU_FR.errors).sort());
  assert.deepEqual(Object.keys(MODEL_MENU_EN.groups).sort(), Object.keys(MODEL_MENU_FR.groups).sort());
});
