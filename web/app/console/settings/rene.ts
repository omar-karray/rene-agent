import type { HostWords } from "@/components/kit/console/words";
import { BRAND } from "@/lib/brand";

/*
 * René's words for the console kit's pages (ADR-121): whom each scope of a catalog model serves, what the chat does
 * with a model whose window is unknown, and René's graphs as Settings → Assignments names them. The kit
 * (`components/kit/console/`) words everything else.
 */

export const RENE_HOST_WORDS: HostWords = {
  scopes: {
    product: `product: ${BRAND.name}'s graphs and the lab`,
    lab: "lab: the generators and the bench only",
  },
  // the chat's menu offers a product model once its verification passed (rev 3, `assistant/models.py`)
  scopeHelp: `product: ${BRAND.name} uses it and the PO can pick it in the chat, once verified; lab: the bench only`,
  // the chat's fallback when neither the catalog nor `CONTEXT_WINDOW` says (`assistant/memory/budget.py`)
  unknownWindow: `Window unknown: ${BRAND.name} assumes 8,192 and may refuse every turn. Set it or test the provider.`,
};

/** Each graph whose model is chosen in Assignments, in plain words; one the API adds later shows its id. */
export const RENE_GRAPHS: Record<string, { name: string; does: string }> = {
  analyze: { name: "Analysis", does: "Reads each feedback, groups the themes and writes the feature requests." },
  prioritize: { name: "Prioritization", does: "Assesses the impact of each request; code scores and ranks it." },
  stories: { name: "Stories", does: "Drafts a user story with its acceptance criteria, then estimates it." },
  assistant: {
    name: "Chat",
    does: `${BRAND.name}'s answers in the app: the default, which the PO's own choice overrides.`,
  },
  seedgen: {
    name: "Dataset generator",
    does: "Writes the fictional feedback: the console's batches and Flux's « Recevoir un retour client ». Mistral only.",
  },
  questiongen: {
    name: "Question generator",
    does: `Words the question sets that bench ${BRAND.name}'s chat (code picks the facts). Mistral only.`,
  },
};
