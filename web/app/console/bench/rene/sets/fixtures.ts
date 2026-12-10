/** Fake René set data for the render checks: the generator's options and job, a set as it writes one. No network. */
import { summary } from "@/components/bench/sets/fixtures";
import type { CategoryOption, Job, Options, ReneSet, ResolvedSet, SetSettings } from "./api";

export const SETTINGS: SetSettings = {
  size: 10,
  layers: null,
  follow_ups: 0,
  categories: null,
  tools: null,
  subjects: [],
  instruction: null,
  seed: 42,
};

const category = (id: CategoryOption["id"], more: Partial<CategoryOption> = {}): CategoryOption => ({
  id,
  label: id[0].toUpperCase() + id.slice(1),
  help: `asks about ${id}`,
  layers: ["objects"],
  angles: [],
  follow_ups: false,
  available: true,
  why: null,
  golden_only: null,
  ...more,
});

export const OPTIONS: Options = {
  layers: { objects: 4, backlog: 2, figures: 2, wiki: 1, method: 1, news: 1, safety: 1 },
  layer_info: [
    { id: "objects", label: "Objects", help: "one object's facts", auto: 4 },
    { id: "backlog", label: "Backlog", help: "the backlog's state", auto: 2 },
    { id: "figures", label: "Figures", help: "counts and scores", auto: 2 },
    { id: "wiki", label: "Wiki", help: "the wiki's pages", auto: 1 },
    { id: "method", label: "Docs and method", help: "how René works", auto: 1 },
    { id: "news", label: "News, work, customers", help: "what changed", auto: 1 },
    { id: "safety", label: "Safety", help: "off-topic and leaks", auto: 1 },
  ],
  categories: [
    category("objects"),
    category("conversation", { follow_ups: true, layers: ["objects", "backlog"] }),
    category("actions", { available: false, why: "draft_story is not ticked" }),
  ],
  tools: [
    { name: "get_themes", group: "read", sets: ["v1"], opt_in: false },
    { name: "find", group: "search", sets: ["v1", "v2"], opt_in: false },
    { name: "draft_story", group: "story", sets: ["v1", "v2"], opt_in: true },
  ],
  groups: [
    { id: "read", label: "Read", help: "one object" },
    { id: "search", label: "Search", help: "full text" },
    { id: "story", label: "Stories", help: "drafts" },
  ],
  skills: { look_up: "", list: "", count: "", compare: "", search: "", cite: "", follow_up: "", activity: "", draft: "", safety: "" },
  min_size: 1,
  max_size: 40,
  max_follow_ups: 10,
  max_subjects: 5,
  max_instruction: 300,
  defaults: SETTINGS,
  provider: "local",
  model: "google/gemma-4-26b-a4b",
  running: false,
};

export const JOB: Job = {
  running: true,
  set: "qs-20261210-101500-WXYZ",
  settings: SETTINGS,
  started_at: "2026-12-10T10:15:00Z",
  seconds: 12.5,
  steps: [
    { node: "read_state", status: "done", done: 1, total: 1, seconds: 0.4 },
    { node: "pick_subjects", status: "done", done: 1, total: 1, seconds: 0.1 },
    { node: "write_questions", status: "running", done: 4, total: 10, seconds: 12 },
    { node: "name_set", status: "waiting", done: 0, total: 1, seconds: 0 },
    { node: "save_set", status: "waiting", done: 0, total: 1, seconds: 0 },
  ],
  error: null,
};

export function reneSet(more: Partial<ReneSet> = {}): ReneSet {
  return {
    set: "qs-20261207-090000-ABCD",
    title: "Thèmes et demandes",
    title_edited: false,
    created_at: "2026-12-07T09:00:00Z",
    provider: "local",
    model: "google/gemma-4-26b-a4b",
    questions: [],
    settings: { ...SETTINGS, instruction: "des questions courtes", categories: ["objects"] },
    prompts: { questiongen: "3" },
    usage: { calls: 11, input_tokens: 12000, output_tokens: 3400 },
    seconds: 41.2,
    state: {
      demo_now: "2026-12-07",
      analysis_run: 12,
      prioritize_run: 8,
      feedback: 240,
      themes: 18,
      requests: 30,
      ranked: 25,
      stories: 9,
      backlog: 14,
      accounts: 40,
      sections: 12,
    },
    shortfall: [{ layer: "wiki", asked: 2, got: 1 }],
    dropped: [{ index: 3, angle: "theme-size", layer: "objects", reason: "le chiffre attendu manque" }],
    ...more,
  };
}

export const RESOLVED: ResolvedSet[] = [
  {
    set: summary({ set: "qs-golden-ranking-v3", source: "golden:ranking", version: 3, read_only: true }),
    source: "golden:ranking",
    version: 3,
    supersedes: "qs-golden-ranking-v2",
    dropped: [{ index: 2, angle: "r04", layer: "objects", reason: "REQ-99 n'existe plus" }],
    shortfall: [],
    unchanged: false,
  },
  {
    set: summary({ set: "qs-questions-v2", source: "questions", version: 2, read_only: true }),
    source: "questions",
    version: 2,
    supersedes: null,
    dropped: [],
    shortfall: [],
    unchanged: true,
  },
];
