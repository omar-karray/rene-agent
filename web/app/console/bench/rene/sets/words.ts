/**
 * René's set pieces' words (console English, ADR-025): his generator's form and progress, how one of his sets was
 * made, and the lead's sources resolved on today's state. Kept beside René's renderer, not in the bench's dictionary:
 * the bench core knows nothing of René (ADR-120). What a reader of the set sees in French (the instruction's examples,
 * the checks' reasons) stays French, as René's data holds it.
 */
import type { Layer, SetLayer } from "./api";

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const DATE = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

const LAYER: Record<SetLayer | "follow_up", string> = {
  objects: "Objects",
  backlog: "Backlog",
  figures: "Figures",
  wiki: "Wiki",
  method: "Docs and method",
  news: "News, work, customers",
  safety: "Safety",
  identity: "Identity",
  focus: "Focus",
  writes: "Writes",
  follow_up: "Follow-ups",
};

/** A tool's set as its chip and its hint say it: v1, the classic tools; v2, the six; or both. */
const SET_BADGE: Record<string, string> = { v1: "v1 (classic tools)", v2: "v2 (the six)", both: "both sets" };
const setOf = (sets: readonly string[]) => (sets.length > 1 ? "both" : (sets[0] ?? "v1"));

export const RENE_SETS = {
  plural,
  layer: LAYER,
  generator: {
    title: "New question set",
    heading: "René's inputs",
    intro: "Code picks the objects from the live data and computes what a right answer states; the model only words each question.",
    categories: {
      legend: "Categories",
      all: "all, as the golden sets group them",
      allChip: "All",
      picked: (n: number) => `${n} picked · clear`,
      unavailable: (why: string | null) => `Unavailable: ${why ?? "nothing to deal"}.`,
      goldenOnly: (what: string) => `Golden sets only: ${what}.`,
      help: "The golden sets' areas (hover one for what it asks and what only the golden sets ask). Picked, only their questions are dealt; a layer none of them serves stays at 0.",
    },
    layers: {
      legend: "Layers",
      auto: "Auto, the eval's mix:",
      full: (served: boolean, n: number) => `${n} (${served ? "all served" : "as the eval"})`,
      none: "None",
      noneHint: "Every layer and the follow-ups at 0: raise only the layers you want",
      held: "No question of the categories picked is dealt in this layer: held at 0.",
      followUps: "Follow-ups (conversation)",
      followUpsHint:
        "Asked right after another question, in the same thread: « et ses retours ? », « et REQ-12 ? ». Only meaningful in conversation mode; the eval skips them.",
      followUpsOther:
        "Asked right after another question, in the same thread. Without Conversation picked, only its question about another object: « et REQ-12 ? ».",
      total: (all: number, dealt: number, followUps: number) =>
        `${plural(all, "question")}${followUps > 0 ? ` (${dealt} + ${plural(followUps, "follow-up")})` : ""}`,
      over: (max: number) => ` · at most ${max}`,
      empty: " · move one layer above 0",
    },
    tools: {
      legend: "Tools to test",
      all: "all (draft_story only when ticked)",
      ticked: (n: number) => `${n} ticked · clear`,
      setTitle: (sets: readonly string[]) => SET_BADGE[setOf(sets)] ?? sets.join(" + "),
      setBadge: (sets: readonly string[]) => (setOf(sets) === "both" ? "·both" : setOf(sets) === "v2" ? "·v2" : ""),
      optIn: " · opt-in, starts a real draft",
      help: "·v2: in v2 (the six) only · ·both: in both sets · plain: v1 (classic tools) only. A question is kept when one of its tools, in either set, is ticked.",
    },
    subjects: {
      legend: "Subjects",
      codePicks: "code picks",
      count: (n: number, max: number) => `${n}/${max}`,
      label: "Pick an object with @",
      placeholder: "Type @ to pick a request, theme, feedback, story or account",
      full: (max: number) => `At most ${max} objects`,
      remove: (key: string) => `Remove ${key}`,
      help: "The questions are about these objects (follow-ups included); a layer with no question about them says so.",
    },
    advanced: "Advanced: tools, subjects, seed",
    instructionLabel: "Instruction",
    seed: "Seed",
    seedHint: "same data and seed, same objects",
    randomSeed: "Random seed",
    instruction: (length: number, max: number) => `Instruction (optional) · ${length}/${max}`,
    instructionHint:
      "Steers the wording, in French: tone, situation, vocabulary. It never changes the objects, the layers or the expected facts. No address, URL or phone.",
    instructionPlaceholder: (example: string) => `e.g. « ${example} »`,
    /** In French: the instruction steers French questions. */
    examples: [
      "des questions courtes, tapées entre deux réunions",
      "comme en préparation d'un comité produit",
      "avec le vocabulaire d'une PO qui débute",
    ],
    total: (n: number) => plural(n, "question"),
    writes: "Reads René's data (read-only); the set is a file of evals/assistant/sets/.",
    blocked: {
      empty: "Move at least one layer above 0.",
      followUps: "Conversation asks follow-ups: move the follow-ups slider above 0.",
      tooMany: (max: number) => `At most ${max} questions, follow-ups included.`,
      tooLong: (max: number) => `The instruction is longer than ${max} characters.`,
      running: "A set is being written.",
    },
    job: {
      running: "running",
      written: "draft ready",
      /** The graph's steps in product words (verb + object); the last one holds the draft, nothing written. */
      steps: {
        read_state: "Read the state",
        pick_subjects: "Pick the subjects",
        write_questions: "Write the questions",
        name_set: "Name the set",
        save_set: "Hold the draft",
      } as Record<string, string>,
      failed: "failed",
      settings: (questions: number, seed: number) => `${questions} questions · seed ${seed}`,
      states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not needed" },
      seconds: (s: number) => `${s.toFixed(1)} s`,
      error: "Error:",
    },
  },
  details: {
    label: "The set in use",
    tokens: (input: number | null, output: number | null) =>
      input === null || output === null ? "tokens not reported" : `${input.toLocaleString("en")} in · ${output.toLocaleString("en")} out`,
    cost: (calls: number, tokens: string, seconds: number, seed: number) => `${calls} calls · ${tokens} · ${seconds.toFixed(1)} s · seed ${seed}`,
    state: (analysis: number | null, prioritize: number | null, feedback: number, ranked: number) =>
      `written on analysis run ${analysis ?? "—"} · prioritize run ${prioritize ?? "—"} · ${feedback} feedback, ${ranked} ranked requests`,
    aimed: "Aimed at",
    categories: (ids: string[]) => `categories ${ids.join(" · ")}`,
    followUps: (n: number) => `${n} follow-ups asked`,
    instruction: "Instruction",
    shortfall: (layer: string, got: number, asked: number) =>
      `${layer}: ${got} of ${asked} asked (the data and the filters hold no more objects for it)`,
    dropped: (resolved: boolean, angle: string) => `${resolved ? "not resolved" : "dropped by the checks (twice)"}, ${angle}:`,
    importedFrom: "Imported from",
    noSetId: "a file without a set id",
    importedTail: (provider: string | null) =>
      `${provider ? ` (${provider})` : ""}: its expected figures and cites are the file's, as written, not recomputed on this state.`,
    version: (version: number) => `Version ${version} of`,
    resolvedOn: (when: string) => `, resolved by code on ${DATE.format(new Date(when))}`,
    supersedes: "supersedes",
    sourceTail: ". Read-only: « Resolve on today's state » writes the next version; « Duplicate » makes a copy to edit.",
    copyOf: "A copy of",
    copyTail: ", yours to edit: its sessions are scored on the copy as it is now.",
    takenFrom: "Taken from the conversation",
    copyThread: "Copy the thread id",
    threadHow: (recorded: number, questions: number, model: string) =>
      `${recorded} of ${questions} messages with René's recorded answer (${model}), kept as the set's recorded session, never asked again. A new session in conversation mode replays the messages in one conversation, each from the screen it was sent from. Code expects nothing of these questions: your grades judge them.`,
    terminalHint: "The expected facts hold on the state the set was written on. The same set runs from a terminal, as a session of this workbench:",
    terminal: (id: string) => `make eval-assistant SET=${id}`,
  },
  lead: {
    resolve: "Resolve on today's state",
    resolving: "Resolving…",
    resolveHint:
      "Bind every lead source (golden files, questions, focus, writes) on today's data, by code: each becomes a new version, the older ones stay",
    resolved:
      "Resolved on today's state, each source as its next version (the older versions stay, with their sessions); a source whose latest version already holds the same is unchanged, nothing written:",
    version: (source: string, version: number, unchanged: boolean) => (unchanged ? `${source} unchanged (v${version})` : `${source} v${version}`),
    questions: (n: number, writes: number) => ` · ${n} questions${writes ? ` (${writes} write)` : ""}`,
    notResolved: (n: number) => ` · ${n} not resolved: `,
  },
} as const;

/** A question's test card in the workbench (lane F): what it tests, as code wrote it in the set. */
export const TEST_CARD = {
  tests: "tests",
  tools: "tools",
  noTool: "no tool",
  about: "about",
  asked: "asked",
  none: "—",
  inConversation: (follows: string | null) => `in a conversation, right after ${follows ?? "the question before"}`,
  alone: "alone or in a conversation",
} as const;

/** A layer's name for a set's report. */
export const layerName = (layer: Layer | SetLayer | "follow_up" | string) => LAYER[layer as SetLayer] ?? layer;
