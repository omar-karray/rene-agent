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

export const RENE_SETS = {
  plural,
  layer: LAYER,
  generator: {
    title: "Generate a set",
    fold: "Fold the generator",
    unfold: "Unfold the generator: write a new set from René's live data",
    intro:
      "Code picks the objects from René's live data and computes what a right answer states; the model only words each question.",
    writesWith: "writes with",
    loading: "Loading the generator's options…",
    categories: {
      legend: "Categories",
      all: "all, as the golden sets group them",
      allChip: "All",
      picked: (n: number) => `${n} picked · clear`,
      unavailable: (why: string | null) => `Unavailable: ${why ?? "nothing to deal"}.`,
      goldenOnly: (what: string) => `Golden sets only: ${what}.`,
      help: "The golden sets' areas (hover one for what it asks). Picked, only their questions are dealt; a layer none of them serves stays at 0.",
    },
    layers: {
      legend: "Layers",
      auto: "Auto, the eval's mix:",
      full: (served: boolean, n: number) => `${n} (${served ? "all served" : "as the eval"})`,
      none: "None",
      noneHint: "Every layer and the follow-ups at 0: raise only the layers you want",
      held: "No question of the categories picked is dealt in this layer: held at 0.",
      followUps: "Follow-ups (conversation)",
      followUpsHint: "Asked right after another question, in the same thread: « et ses retours ? », « et REQ-12 ? ».",
      followUpsOther: "Asked right after another question, in the same thread. Without Conversation picked, only about another object: « et REQ-12 ? ».",
      total: (all: number, dealt: number, followUps: number) =>
        `${plural(all, "question")}${followUps > 0 ? ` (${dealt} + ${plural(followUps, "follow-up")})` : ""}`,
      over: (max: number) => ` · at most ${max}`,
      empty: " · move one layer above 0",
    },
    tools: {
      legend: "Tools to test",
      all: "all (the opt-in ones only when ticked)",
      ticked: (n: number) => `${n} ticked · clear`,
      sets: (sets: string[]) => sets.join(" + "),
      optIn: " · opt-in, starts a real draft",
      help: "The tool sets that bind each tool follow its name. A question is kept when one of its tools, in either set, is ticked.",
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
    submit: (n: number) => `Write ${plural(n, "question")}`,
    writes: "Reads René's data (read-only); writes evals/assistant/sets/<set>.yaml.",
    blocked: {
      empty: "Move at least one layer above 0.",
      followUps: "Conversation asks follow-ups: move the follow-ups slider above 0.",
      tooMany: (max: number) => `At most ${max} questions, follow-ups included.`,
      tooLong: (max: number) => `The instruction is longer than ${max} characters.`,
      running: "A set is being written.",
    },
    job: {
      running: "running",
      written: "written",
      failed: "failed",
      settings: (questions: number, seed: number) => `${plural(questions, "question")} · seed ${seed}`,
      states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not needed" },
      seconds: (s: number) => `${s.toFixed(1)} s`,
      error: "Error:",
    },
  },
  details: {
    label: (id: string) => `How ${id} was made`,
    loading: "Loading…",
    tokens: (input: number | null, output: number | null) =>
      input === null || output === null ? "tokens not reported" : `${input.toLocaleString("en")} in · ${output.toLocaleString("en")} out`,
    cost: (calls: number, tokens: string, seconds: number, seed: number) =>
      `${plural(calls, "call")} · ${tokens} · ${seconds.toFixed(1)} s · seed ${seed}`,
    state: (analysis: number | null, prioritize: number | null, feedback: number, ranked: number) =>
      `written on analysis run ${analysis ?? "—"} · prioritize run ${prioritize ?? "—"} · ${feedback} feedback, ${ranked} ranked requests`,
    aimed: "Aimed at",
    categories: (ids: string[]) => `categories ${ids.join(" · ")}`,
    followUps: (n: number) => `${plural(n, "follow-up")} asked`,
    instruction: "Instruction",
    shortfall: (layer: string, got: number, asked: number) =>
      `${layer}: ${got} of ${asked} asked (the data and the filters hold no more objects for it)`,
    dropped: (resolved: boolean, angle: string) => `${resolved ? "not resolved" : "dropped by the checks (twice)"}, ${angle}:`,
    imported: (from: string | null, provider: string | null) =>
      `Imported from ${from ?? "a file without a set id"}${provider ? ` (${provider})` : ""}: its expected figures and cites are the file's, as written, not recomputed on this state.`,
    source: (version: number, path: string, when: string, supersedes: string | null) =>
      `Version ${version} of ${path}, resolved by code on ${DATE.format(new Date(when))}${supersedes ? ` (supersedes ${supersedes})` : ""}. Read-only: « Resolve on today's state » writes the next version; « Duplicate » makes a copy to edit.`,
    copy: (of: string) => `A copy of ${of}, yours to edit: its sessions are scored on the copy as it is now.`,
    copyThread: "Copy the thread id",
    thread: (thread: string, title: string | null) => `Taken from the conversation ${thread}${title ? ` « ${title} »` : ""}.`,
    threadHow: (questions: number, model: string) =>
      `${plural(questions, "message")}: René's own answers (${model}) are its recorded session; a new session replays the messages in one conversation. Code expects nothing of them: your grades judge them.`,
    terminal: (id: string) => `make eval-assistant SET=${id}`,
    terminalHint: "The expected facts hold on the state the set was written on. The same set runs from a terminal, as sessions of this bench:",
  },
  lead: {
    resolve: "Resolve on today's state",
    resolving: "Resolving…",
    resolveHint:
      "Every lead source (the golden files, the eval's questions, focus scripts, write scenarios) bound on the live data by code, no model call, each written as its next version",
    resolved:
      "Resolved on today's state, each source as its next version (the older versions stay, with their sessions); a source whose latest version already holds the same is unchanged:",
    version: (source: string, version: number, unchanged: boolean) => (unchanged ? `${source} unchanged (v${version})` : `${source} v${version}`),
    questions: (n: number, writes: number) => ` · ${plural(n, "question")}${writes ? ` (${writes} write)` : ""}`,
    notResolved: (n: number) => ` · ${n} not resolved:`,
  },
} as const;

/** A layer's name for a set's report. */
export const layerName = (layer: Layer | SetLayer | "follow_up") => LAYER[layer];
