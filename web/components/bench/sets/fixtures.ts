/** Fake sets for the Sets page's render checks: the shapes `/console/question-sets/*` serves, no network. */
import type { QuestionSet, SetSummary } from "./api";

export function summary(more: Partial<SetSummary> = {}): SetSummary {
  return {
    set: "qs-20261207-090000-ABCD",
    title: "Themes and requests",
    created_at: "2026-12-07T09:00:00Z",
    model: "mistral-medium-2604",
    instruction: null,
    questions: 12,
    threads: 0,
    layers: { objects: 8, figures: 4 },
    dropped: 0,
    read_only: false,
    imported: false,
    imported_from: null,
    thread: null,
    source: null,
    version: null,
    resolved_at: null,
    superseded: false,
    writes: 0,
    copy_of: null,
    ...more,
  };
}

export const SETS: SetSummary[] = [
  summary(),
  summary({ set: "qs-20261209-100000-GOLD", title: "Golden · ranking", read_only: true, source: "golden:ranking", version: 2 }),
  summary({ set: "qs-20261208-100000-OLDV", title: "Golden · ranking", read_only: true, source: "golden:ranking", version: 1, superseded: true }),
  summary({ set: "qs-20261208-110000-TALK", title: "A real talk", thread: "chat-" + "a".repeat(32), questions: 3 }),
  summary({ set: "qs-20261208-120000-COPY", title: null, copy_of: "qs-20261209-100000-GOLD", writes: 2 }),
];

export const ONE_SET: QuestionSet = {
  set: "qs-20261208-120000-COPY",
  title: null,
  title_edited: false,
  created_at: "2026-12-08T12:00:00Z",
  provider: "copy",
  model: "mistral-medium-2604",
  questions: [
    {
      id: "q01",
      layer: "objects",
      text: "Combien de retours au thème 72 ?",
      expected: { figures: [{ label: "retours du thème", value: "16" }], cites: [{ type: "theme", ids: [72], label: "Journal d'audit" }] },
      follows: null,
    },
    { id: "q02", layer: "objects", text: "Et ses comptes ?", expected: { figures: [], cites: [] }, follows: "q01" },
  ],
  copy_of: "qs-20261209-100000-GOLD",
};
