/**
 * The model chip's words in English: the twin of `model-menu-fr.ts`, walked by `lib/model-menu.test.ts`.
 */

import { BRAND } from "../brand.ts";
import type { ModelMenuWords } from "../model-menu.ts";

export const MODEL_MENU_EN: ModelMenuWords = {
  chipLabel: (name) => `Model: ${name}. Change model`,
  unknown: "Model",
  menuTitle: "Chat model",
  byDefault: "Default",
  byDefaultLine: (label) => `Chosen in the console: ${label}`,
  places: { self: "Self-hosted: nothing leaves the machine", cloud: "Cloud: personal data masked" },
  locked: "Locked until the data is pseudonymized",
  noKey: "No API key on the server",
  down: (host, problem) => `${host}: ${problem}`,
  loading: "Loading the models…",
  listFailed: "The model list does not answer right now.",
  busy: "An answer is running: you can change the model once it is done.",
  hint: `This choice applies only to your conversations with ${BRAND.name}, in this browser. Analysis, prioritization and stories each follow the model chosen for them in the console.`,
  errors: {
    down: (host, problem) => `${host}: ${problem}. Choose another model for the next answer.`,
    fallback: (label) => `Your model is no longer offered: ${BRAND.name} answers with ${label}.`,
    failed: "The model list does not answer right now.",
  },
};
