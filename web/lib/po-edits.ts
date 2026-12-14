/**
 * The PO's own edits in the side panel (R5, owner 2026-12-12: « only in the panel's title and a few chosen places where
 * the change belongs, never in the cards or the rows »): a need reworded, added, deleted, split, merged, released; a
 * feedback taken out of the analysis and back; a request's kind; a theme merged, deleted or created; a bug's severity
 * and status. Every one goes through `POST /changes/preview` then `POST /changes` (`api/app/changes/ops/`, one typed
 * body per operation): this module writes the bodies, says why one cannot be sent yet (checked as the API checks it),
 * and words the line a preview, a history entry and the « C'est fait » line show, from the change's keys and texts.
 *
 * Pure: `node --test` reads it as is (its imports are types, or name their file whole). The words are
 * `lib/i18n/po-edits-fr.ts` and `po-edits-en.ts`, walked by `po-edits.test.ts`.
 */
import type {
  BugStatus,
  ChangeDetail,
  ChangeOperation,
  ChangeView,
  Named,
  NeedAside,
  NeedKind,
  OperationArgs,
  Severity,
} from "./changes";
import { STATEMENT } from "./proposal-line.ts";

/** The operations the PO runs from a panel besides the v1 page operations (merge, move, delete, place) and rename. */
export type PanelOperation =
  | "edit_need"
  | "add_need"
  | "delete_need"
  | "split_need"
  | "merge_needs"
  | "release"
  | "exclude"
  | "include"
  | "reclassify"
  | "merge_theme"
  | "delete_theme"
  | "create_theme"
  | "bug_severity"
  | "bug_status";

export const PANEL_OPERATIONS = [
  "edit_need",
  "add_need",
  "delete_need",
  "split_need",
  "merge_needs",
  "release",
  "exclude",
  "include",
  "reclassify",
  "merge_theme",
  "delete_theme",
  "create_theme",
  "bug_severity",
  "bug_status",
] as const satisfies readonly PanelOperation[];

export function isPanelOperation(operation: ChangeOperation): operation is PanelOperation {
  return (PANEL_OPERATIONS as readonly string[]).includes(operation);
}

/** The ones that remove something (a need, a theme): their confirm button says so in the destructive tone. */
export const DESTRUCTIVE: ReadonlySet<ChangeOperation> = new Set<ChangeOperation>(["delete_need", "delete_theme", "delete"]);

/** A need's quotes, as the API bounds them (`analysis/reading/schema.py` MAX_QUOTES). */
export const MAX_QUOTES = 3;
/** A theme's label (`domain/changes.MAX_CHARS`) and summary (`create_theme`'s body), a bug note (`ops/_bodies.Note`). */
export const MAX_LABEL = 200;
export const MAX_SUMMARY = 400;
export const MAX_NOTE = 1000;

/** Why a body cannot be sent yet, checked before sending as the API checks it. */
export type EditProblem =
  | "short"
  | "too_long"
  | "unchanged"
  | "no_quote"
  | "too_many_quotes"
  | "empty"
  | "no_request"
  | "no_reason";

/** A text as the API stores it: trimmed, its runs of blanks collapsed. */
export function cleanText(text: string): string {
  return text.split(/\s+/).filter(Boolean).join(" ");
}

/** A need's sentence: too short, too long, or fine (null). */
export function statementProblem(text: string): "short" | "too_long" | null {
  const typed = cleanText(text);
  if (typed.length < STATEMENT.min) return "short";
  if (typed.length > STATEMENT.max) return "too_long";
  return null;
}

/** The customer's words, one quote per line (blank lines dropped, repeats once): what a need rests on. */
export function quotesOf(text: string): string[] {
  return [...new Set(text.split("\n").map(cleanText).filter(Boolean))];
}

/** At least one quote, at most three. Whether each copies the customer's words is the API's check (`not_verbatim`). */
export function quotesProblem(quotes: readonly string[]): "no_quote" | "too_many_quotes" | null {
  if (quotes.length === 0) return "no_quote";
  if (quotes.length > MAX_QUOTES) return "too_many_quotes";
  return null;
}

type Need = { id: number; statement: string };

/** « Reformuler » a need: the PO's sentence when it differs from the one shown. */
export function editNeedBody(need: Need, text: string): OperationArgs | EditProblem {
  const problem = statementProblem(text);
  if (problem) return problem;
  const statement = cleanText(text);
  if (statement === cleanText(need.statement)) return "unchanged";
  return { operation: "edit_need", need: need.id, statement };
}

/** « Ajouter un besoin » René missed: the PO's sentence, its kind, the customer's words it rests on. */
export function addNeedBody(feedback: number, kind: NeedKind, text: string, quotesText: string): OperationArgs | EditProblem {
  const problem = statementProblem(text);
  if (problem) return problem;
  const quotes = quotesOf(quotesText);
  const missing = quotesProblem(quotes);
  if (missing) return missing;
  return { operation: "add_need", feedback, kind, statement: cleanText(text), quotes };
}

/** One part of a split as the PO typed it: a sentence and its quotes, one per line. */
export type PartDraft = { statement: string; quotes: string };

export function partProblem(part: PartDraft): EditProblem | null {
  return statementProblem(part.statement) ?? quotesProblem(quotesOf(part.quotes));
}

/** « Scinder en deux »: the first part stays on the need (its key), the second becomes a new need. */
export function splitNeedBody(need: Need, first: PartDraft, second: PartDraft): OperationArgs | EditProblem {
  const problem = partProblem(first) ?? partProblem(second);
  if (problem) return problem;
  const part = (p: PartDraft) => ({ statement: cleanText(p.statement), quotes: quotesOf(p.quotes) });
  return { operation: "split_need", need: need.id, parts: [part(first), part(second)] };
}

/** « Fusionner avec… » two needs of one feedback: `into` keeps its key and place, under the PO's one sentence. */
export function mergeNeedsBody(into: Need, absorbed: number | null, text: string): OperationArgs | EditProblem | null {
  if (absorbed === null) return null;
  const problem = statementProblem(text);
  if (problem) return problem;
  return { operation: "merge_needs", absorbed, into: into.id, statement: cleanText(text) };
}

/** « Sortir de REQ-n »: never a default, the PO picks « Plus tard » or « Sans suite » (null: not chosen yet). */
export function releaseBody(need: number, choice: NeedAside | null): OperationArgs | null {
  return choice === null ? null : { operation: "release", need, choice };
}

/** The feedback out of the analysis when it is in, back in when it is out. */
export function analysisBody(feedback: number, out: boolean): OperationArgs {
  return out ? { operation: "include", feedback } : { operation: "exclude", feedback };
}

/** A request's kind, switched: a feature becomes a bug, a bug a feature. */
export function otherKind(kind: NeedKind): NeedKind {
  return kind === "bug" ? "feature" : "bug";
}

export function reclassifyBody(request: number, kind: NeedKind): OperationArgs {
  return { operation: "reclassify", request, kind: otherKind(kind) };
}

/** « Fusionner dans… » a theme: which one is kept is the PO's choice (this one unless they say otherwise). */
export function mergeThemeBody(theme: number, other: number | null, keep: "this" | "other"): OperationArgs | null {
  if (other === null) return null;
  return keep === "this"
    ? { operation: "merge_theme", absorbed: other, into: theme }
    : { operation: "merge_theme", absorbed: theme, into: other };
}

/** A new theme from the requests the PO names: never empty, a label within the column, at most a sentence. */
export function createThemeBody(label: string, requests: readonly number[], summary: string): OperationArgs | EditProblem {
  const name = cleanText(label);
  if (!name) return "empty";
  if (name.length > MAX_LABEL) return "too_long";
  if (requests.length === 0) return "no_request";
  const said = cleanText(summary);
  if (said.length > MAX_SUMMARY) return "too_long";
  return {
    operation: "create_theme",
    label: name,
    requests: [...requests].sort((a, b) => a - b),
    ...(said ? { summary: said } : {}),
  };
}

/** The PO's severity over code's (null: code's stands again, its note goes with it), with an optional note. */
export function bugSeverityBody(request: number, severity: Severity | null, note: string): OperationArgs | EditProblem {
  const said = cleanText(note);
  if (said.length > MAX_NOTE) return "too_long";
  return {
    operation: "bug_severity",
    request,
    severity,
    ...(severity !== null && said ? { note: said } : {}),
  };
}

/** « À trier » · « À corriger » · « Ne sera pas corrigé », the last with the PO's reason (the API requires it). */
export function bugStatusBody(request: number, status: BugStatus, note: string): OperationArgs | EditProblem {
  const said = cleanText(note);
  if (status === "wont_fix" && !said) return "no_reason";
  if (said.length > MAX_NOTE) return "too_long";
  return { operation: "bug_status", request, status, ...(said ? { note: said } : {}) };
}

/** A body ready to preview, or null (a problem, or something still to choose). */
export function ready(body: OperationArgs | EditProblem | null): OperationArgs | null {
  return body !== null && typeof body === "object" ? body : null;
}

/**
 * Whether the feedback is out of the analysis now, from its change log (newest first): the latest « Hors analyse » or
 * « Remis dans l'analyse », undos included, says it; only those operations set it. null: the log never said.
 */
export function feedbackOut(entries: readonly ChangeView[]): boolean | null {
  const latest = entries.find((e) => e.operation === "exclude" || e.operation === "include");
  return latest ? latest.detail.after === "out" : null;
}

/** Several objects' logs as one (a feedback's and its needs'): each entry once, newest first. */
export function mergeEntries(logs: readonly (readonly ChangeView[])[]): ChangeView[] {
  const byId = new Map<number, ChangeView>();
  for (const log of logs) for (const entry of log) byId.set(entry.id, entry);
  return [...byId.values()].sort((a, b) => b.id - a.id);
}

/** A need's key in the change log (`BES-7`, api/app/domain/keys.py): what its history is asked by. */
export function needKey(id: number): string {
  return `BES-${id}`;
}

/** Every line, per language: each takes the keys and the texts the change carries. */
export type EditLineWords = {
  /** A request or a theme as a line names it: « REQ-12 « Export CSV » ». */
  named: (key: string, title: string) => string;
  kinds: Record<NeedKind, string>;
  statuses: Record<BugStatus, string>;
  /** « celle du calcul »: code's severity stands. */
  codeSeverity: string;
  reworded: (feedback: string, statement: string) => string;
  rekinded: (feedback: string, before: string, after: string) => string;
  added: (feedback: string, statement: string) => string;
  deleted: (feedback: string, statement: string) => string;
  split: (feedback: string, first: string, second: string) => string;
  merged: (feedback: string, absorbed: string, statement: string) => string;
  released: (feedback: string, from: string | null, choice: NeedAside | null) => string;
  /** An undone release: the need back in its request (or open again). */
  returned: (feedback: string, to: string | null) => string;
  out: (feedback: string) => string;
  in: (feedback: string) => string;
  reclassified: (request: string, before: string, after: string) => string;
  themesMerged: (absorbed: string, into: string, requests: number, total: number | null) => string;
  themeDeleted: (theme: string) => string;
  themeCreated: (theme: string, members: string) => string;
  severity: (request: string, after: string, before: string) => string;
  status: (request: string, after: string) => string;
  /** The PO's note or reason, after the line. */
  note: (note: string) => string;
  and: string;
};

function named(value: Named | null | undefined, w: EditLineWords): string | null {
  return value ? w.named(value.key, value.title) : null;
}

const KINDS: readonly string[] = ["feature", "bug"];

function listed(keys: readonly string[], and: string): string {
  if (keys.length <= 1) return keys[0] ?? "";
  return `${keys.slice(0, -1).join(", ")} ${and} ${keys[keys.length - 1]}`;
}

const word = <K extends string>(table: Record<K, string>, value: string): string =>
  value in table ? table[value as K] : value;

/** A panel operation's line, from what the API kept of it (a preview's or an entry's detail); null: nothing to say. */
export function editLine(operation: ChangeOperation, d: ChangeDetail, w: EditLineWords): string | null {
  const fb = d.feedback ?? d.need?.feedback_key ?? null;
  const line = ((): string | null => {
    switch (operation) {
      case "edit_need":
        if (!fb) return null;
        return KINDS.includes(d.before) && KINDS.includes(d.after)
          ? w.rekinded(fb, word(w.kinds, d.before), word(w.kinds, d.after))
          : w.reworded(fb, d.after);
      case "add_need":
        return fb ? w.added(fb, d.after) : null;
      case "delete_need":
        return fb ? w.deleted(fb, d.before) : null;
      case "split_need":
        return fb && d.other ? w.split(fb, d.after, d.other.statement) : null;
      case "merge_needs":
        return fb && d.other ? w.merged(fb, d.other.statement, d.after) : null;
      case "release":
        if (!fb) return null;
        return d.destination || (d.before === "" && d.after !== "")
          ? w.returned(fb, d.destination?.key ?? (d.after || null))
          : w.released(fb, d.source?.key ?? (d.before || null), d.choice ?? null);
      case "exclude":
      case "include":
        return fb ? (d.after === "out" ? w.out(fb) : w.in(fb)) : null;
      case "reclassify": {
        const subject = named(d.subject, w);
        return subject ? w.reclassified(subject, word(w.kinds, d.before), word(w.kinds, d.after)) : null;
      }
      case "merge_theme": {
        const subject = named(d.subject, w);
        const into = named(d.destination, w);
        return subject && into ? w.themesMerged(subject, into, d.requests ?? 0, d.total ?? null) : null;
      }
      case "delete_theme": {
        const subject = named(d.subject, w);
        return subject ? w.themeDeleted(subject) : null;
      }
      case "create_theme": {
        const subject = named(d.subject, w);
        return subject ? w.themeCreated(subject, listed(d.members ?? [], w.and)) : null;
      }
      case "bug_severity": {
        if (!d.subject) return null;
        const severity = (value: string) => (value === "code" ? w.codeSeverity : value);
        return w.severity(d.subject.key, severity(d.after), severity(d.before));
      }
      case "bug_status":
        return d.subject ? w.status(d.subject.key, word(w.statuses, d.after)) : null;
      default:
        return null;
    }
  })();
  return line && d.note ? `${line}${w.note(d.note)}` : line;
}

/** The panel's edit words, per language (`t.changes.po`): the dialogs, the need's controls, the lines. */
export type PoEditWords = {
  lines: EditLineWords;
  /** A dialog's title, naming the object's key; what it does and keeps; its confirm button. */
  titles: Record<PanelOperation, (key: string) => string>;
  hints: Record<PanelOperation, string>;
  confirm: Record<PanelOperation, string>;
  problems: {
    short: (min: number) => string;
    too_long: (max: number) => string;
    unchanged: string;
    no_quote: string;
    too_many_quotes: (max: number) => string;
    empty: string;
    no_request: string;
    no_reason: string;
  };
  need: {
    /** « Besoin n° 2 de FB-901 »: how the controls name the need they act on. */
    name: (n: number, feedback: string) => string;
    reword: string;
    rewordLabel: (need: string) => string;
    more: (need: string) => string;
    keys: string;
    save: string;
    saving: string;
    cancel: string;
  };
  /**
   * The marked edit (kit `MarkedEdit`, `MarkedText`; ADR-127 rule 5): what a screen reader says around the PO's words
   * and the struck ones, who wrote what (from code's word counts, `agent` the assistant's name), and the PO's word count
   * under the field.
   */
  marked: {
    added: string;
    end: string;
    removed: string;
    describe: (counts: { agent: number; person: number; deleted: number }, agent: string) => string;
    yourWords: (n: number) => string;
  };
  /** The panel title's field (a request's title, a theme's name): one line. */
  title: { keys: string };
  menu: {
    split: string;
    merge: string;
    release: (request: string) => string;
    delete: string;
    exclude: string;
    include: string;
    mergeTheme: string;
    deleteTheme: string;
  };
  add: {
    button: string;
    kind: string;
    statement: string;
    quotes: string;
    quotesHint: string;
    fromSelection: string;
  };
  split: { first: (n: number) => string; second: string; statement: string; quotes: string };
  merge: { other: string; statement: string };
  release: { later: string; laterHint: string; excluded: string; excludedHint: string };
  kind: { change: string; changeLabel: (request: string) => string };
  theme: { more: (theme: string) => string; other: string; keep: string; keepThis: (key: string) => string };
  create: {
    button: string;
    label: string;
    requests: string;
    search: string;
    none: string;
    chosen: (n: number) => string;
    outside: string;
    summary: string;
  };
  bug: {
    change: string;
    severityLabel: (request: string) => string;
    statusLabel: (request: string) => string;
    severity: string;
    code: (severity: string) => string;
    note: string;
    reason: string;
    status: string;
  };
  done: { line: (text: string) => string; undo: string; undoing: string; undone: string; dismiss: string };
};
