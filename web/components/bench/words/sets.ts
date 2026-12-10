/**
 * The question sets' card's words (the card on top of the workbench, `components/bench/sets/`): the set picker, its
 * title, « Set ▾ » and « New set ▾ », the import, a conversation taken as a set, the questions' editor, and the lines
 * that say what the last import or conversation made. English, the console's (ADR-025); what the system under test
 * writes in a set stays as written.
 */
const DATE = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

export const sets = {
  label: "Question sets",
  close: "Close",
  cancel: "Cancel",
  date: (iso: string) => DATE.format(new Date(iso)),
  /** The card's header. */
  card: {
    fold: "Fold the generator",
    unfold: "Unfold the generator: write a new set, see how this one was made",
    foldTitle: "Fold the generator",
    unfoldTitle: "Write a new set, see how this one was made",
    picker: "Question set",
    option: (
      name: string,
      questions: number,
      marks: { imported?: boolean; thread?: boolean; source?: string | null; version?: number | null; superseded?: boolean; copy?: boolean },
    ) =>
      [
        `${name} · ${questions} questions`,
        marks.imported ? "imported" : null,
        marks.thread ? "conversation" : null,
        marks.source ? `${marks.source} v${marks.version}` : null,
        marks.superseded ? "superseded" : null,
        marks.copy ? "copy" : null,
      ]
        .filter(Boolean)
        .join(" · "),
    imported: "imported",
    importedHint: (from: string | null) => `Imported${from ? ` from ${from}` : ""}: its expected facts are the file's, as written`,
    conversation: "conversation",
    conversationHint: (thread: string) => `Taken from the conversation ${thread}: its recorded session holds the answers given there`,
    empty: "No question set yet: generate or import one.",
    newSet: "New set",
    generate: "Generate set",
    importSet: "Import set",
    fromThread: "From a conversation",
  },
  /** The set's title, edited in place. */
  title: {
    generated: "written by the generator",
    locked: "the lead's set: read-only",
    placeholder: "No title: its id names it",
    label: "Question set title",
    readOnly: "The lead's set: read-only here so its sessions stay comparable; « Duplicate » makes a copy you can edit",
    hint: "Edit the title; Enter or leaving the field saves it",
  },
  /** « Set ▾ ». */
  menu: {
    trigger: "Set",
    copied: (what: string) => `${what} copied`,
    duplicating: "Duplicating…",
    copyId: "Copy set id",
    copyTitle: "Copy title",
    idWhat: "Set id",
    titleWhat: "Title",
    duplicate: "Duplicate",
    duplicateHint: "A copy of this set, yours to edit: reword a question, correct what it expects, add or remove questions",
    edit: "Edit questions",
    olderHint: "Earlier versions of the lead's sets, kept with their sessions",
    olderShown: (n: number) => `Older versions shown (${n})`,
    showOlder: (n: number) => `Show older versions (${n})`,
  },
  importing: {
    title: "Import a question set",
    description: (kb: number) =>
      `Paste a set file's YAML or pick a .yaml / .yml file (at most ${kb} KB): a set as the workbench serves it, or one of evals/assistant/sets/. It becomes a new set with its own id: no set is overwritten. Its expected figures and cites are kept as the file wrote them, not recomputed on today's data. A golden set imports as an ordinary, editable one: golden sets stay the lead's.`,
    tooLarge: (name: string, kb: number) => `${name} is over ${kb} KB: not read.`,
    choose: "Choose file",
    orPaste: "or paste below",
    size: (used: number, kb: number) => `${used.toFixed(1)} / ${kb} KB`,
    yaml: "Question set YAML",
    placeholder: "set: qs-…\ntitle: …\nsettings: …\nquestions:\n- id: q01\n  …",
    refused: "Not imported:",
    submit: "Import set",
  },
  thread: {
    title: "A set from a conversation",
    description: (name: string) =>
      `Paste the id of one of ${name}'s threads, as the chat's header shows it. Its messages, in order, become the set's questions, each with the screen it was sent from; ${name}'s answers there are kept as the set's recorded session, on the thread's model, never asked again. A new session in conversation mode replays the questions in one conversation. Code reads the thread: no model is called.`,
    label: "Chat thread id",
    placeholder: "chat-30bd8410804d4e71a76ea42210b81965",
    shape: "A thread id reads chat- then 32 hex digits.",
    refused: (error: string) => `Not taken: ${error}`,
    submit: "Make set",
  },
  edit: {
    title: (name: string) => `Edit the questions of ${name}`,
    description:
      "A question's words become literal once edited. Expected figures one per line as label = value, cites as type ids | label (a module by its name alone). A question with no tool named is scored on its figures and cites only. Its sessions are scored on the set as it is now.",
    follows: (id: string) => `follows ${id}`,
    save: "Save",
    remove: (id: string) => `Remove ${id}`,
    question: (id: string) => `${id}: the question`,
    figures: (id: string) => `${id}: expected figures`,
    cites: (id: string) => `${id}: expected cites`,
    figuresPlaceholder: "figures: label = value",
    citesPlaceholder: "cites: type ids | label",
    newQuestion: "A new question",
    followsLabel: "follows",
    alone: "nothing: asked alone",
    add: "Add question",
  },
  /** What the last import or conversation made, said above the workbench while its set is in use. */
  status: {
    importedAs: "Imported as",
    from: "from",
    imported: (questions: number) => `: ${questions} questions, expected facts as the file wrote them.`,
    takenFrom: "Taken from",
    thread: (questions: number, session: string, name: string) =>
      `: ${questions} messages, ${name}'s answers kept as the recorded session ${session}. A new session in conversation mode replays them.`,
  },
} as const;
