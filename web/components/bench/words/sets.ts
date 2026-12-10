/** The Sets page's words (`/console/bench/sets`): the list, the import, a conversation taken as a set, the editor. */
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const DATE = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export const sets = {
  title: "Question sets",
  intro:
    "The questions a session asks. Write a set with the generator, import one from a file, or take a real conversation as a set: its turns become the questions and its own answers a recorded session. Golden sets are the lead's: read-only, copy one to edit it.",
  close: "Close",
  cancel: "Cancel",
  importSet: "Import set",
  fromThread: "From a conversation",
  fromThreadHint: "take a chat thread's turns as a set, and its answers as a recorded session",
  empty: "No question set yet: generate one, import one or take a conversation.",
  columns: ["Set", "Questions", "From", "Created", "Actions"],
  fold: (id: string) => `Hide how ${id} was made`,
  unfold: (id: string) => `Show how ${id} was made`,
  copyId: "Copy the set's id",
  questionCount: (questions: number, threads: number) =>
    threads > 0 && threads !== questions ? `${questions} · ${plural(threads, "thread")}` : `${questions}`,
  marks: {
    source: (key: string, version: number) => `${key} v${version}`,
    writes: (n: number) => plural(n, "write"),
    golden: "golden",
    imported: "imported",
    conversation: "conversation",
    copy: "copy",
    superseded: "superseded",
    generated: (model: string) => `generated · ${model}`,
    importedHint: (from: string | null) => (from ? `imported from ${from}` : "imported from a file"),
    conversationHint: (thread: string) => `taken from the conversation ${thread}`,
    copyHint: (of: string) => `a copy of ${of}`,
  },
  marksHint: {
    golden: "a lead-written set: read-only, copy it to edit",
    source: "the lead's source, resolved on a state",
    superseded: "a newer version of its source exists",
    writes: "questions that write: asked only when a session opts in",
  },
  date: (iso: string) => DATE.format(new Date(iso)),
  newSession: "New session",
  duplicate: "Duplicate",
  duplicating: "Copying…",
  duplicateHint: "an editable copy of this set, with a new id",
  editQuestions: "Edit",
  olderHint: "older versions of a lead source, kept so their sessions still read",
  showOlder: (n: number) => `Show ${plural(n, "older version")}`,
  olderShown: (n: number) => `Hide ${plural(n, "older version")}`,
  /** A set's title, edited in place in its row. */
  titleField: {
    locked: "read-only",
    placeholder: "a few words for this set",
    label: (id: string) => `Title of ${id}`,
    readOnly: "A golden set: its title is the lead's",
    hint: "Enter or leave the field to save; empty: named by its id",
  },
  importing: {
    title: "Import a set",
    description: (kb: number) =>
      `A set exported from another bench, as YAML (at most ${kb} KB). It gets a new id; its questions are checked as they come in.`,
    tooLarge: (name: string, kb: number) => `${name} is over ${kb} KB.`,
    choose: "Choose a file",
    orPaste: "or paste the YAML below",
    size: (used: number, kb: number) => `${used.toFixed(1)} / ${kb} KB`,
    yaml: "The set's YAML",
    placeholder: "set: …\nquestions:\n  - id: q01\n    text: …",
    refused: "The import was refused:",
    submit: "Import",
  },
  thread: {
    title: "A conversation as a set",
    description:
      "Paste a chat thread's id (René's header shows it). Its PO turns become the set's questions, in order, and its own answers a recorded session on the thread's model.",
    label: "Thread id",
    placeholder: "chat-…",
    shape: "A thread id reads chat- then 32 hex digits.",
    refused: (error: string) => `Refused: ${error}`,
    submit: "Make the set",
  },
  edit: {
    title: (name: string) => `Edit ${name}`,
    description:
      "Change a question's text and what a right answer states and cites; remove one, or add one at the end. Each change is saved at once.",
    follows: (id: string) => `follows ${id}`,
    save: "Save",
    remove: (id: string) => `Remove ${id}`,
    question: (id: string) => `Text of ${id}`,
    figures: (id: string) => `Figures ${id} states`,
    cites: (id: string) => `Objects ${id} cites`,
    figuresPlaceholder: "figures, one per line: label = value",
    citesPlaceholder: "cites, one per line: type ids | label",
    newQuestion: "A new question",
    followsLabel: "Follows",
    alone: "none (a thread of its own)",
    add: "Add",
  },
  /** What the last import or conversation made. */
  notice: {
    imported: (id: string, from: string | null, questions: number) =>
      `Imported as ${id}${from ? `, from ${from}` : ""}: ${plural(questions, "question")}.`,
    thread: (thread: string, questions: number) => `${thread} taken as a set of ${plural(questions, "question")}.`,
    openSession: (name: string) => `Open its recorded session ${name}`,
  },
} as const;
