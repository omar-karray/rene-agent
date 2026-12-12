// A proposal card's line (ADR-112, plan L2.7): what René proposes, in the PO's words and by key, from the API's diff
// (`ChangeDetail`), for every operation a card shows with no form of its own (a rename, a new request and a priority
// have theirs). The history's lines (`changeLine`) say what happened; these say what would happen. Beside them, the
// card's pure rules: which answers it offers, and the PO's own words for a need checked as the API checks them.
import type { ChangeDetail, ChangeOperation, Decision, Named, NeedAside, NeedKind } from "./changes";
import type { CardAnswer } from "./guided";

/** A button pressed on a card, with what the PO wrote: a title (Modifier), or the need's own words (LN.4). */
export type CardPress =
  | { button: "apply" | "later" | "excluded" | "reread" | "reject" }
  | { button: "edit"; title: string }
  | { button: "edit_need"; statement?: string; kind?: NeedKind; need?: number };

/**
 * The decision a press sends on the proposal's own route (`POST /proposals/{id}/decision`): « Plus tard » and « Sans
 * suite » apply it with the PO's choice; null for what only the guided analysis answers (Réanalyser, the need's words).
 */
export function decisionOf(press: CardPress): Decision | null {
  switch (press.button) {
    case "apply":
    case "reject":
      return { action: press.button };
    case "edit":
      return { action: "edit", title: press.title };
    case "later":
    case "excluded":
      return { action: "apply", choice: press.button };
    default:
      return null;
  }
}

/**
 * The answer a press gives a guided card (the analysis's, the cleanup's). « Ignorer » is gone from the analysis's card;
 * the cleanup's offers it (rev 2 layer 4b), so it is passed on as the others.
 */
export function answerOf(press: CardPress): CardAnswer | null {
  switch (press.button) {
    case "edit":
      return { action: "edit", title: press.title };
    case "edit_need":
      return {
        action: "edit_need",
        ...(press.statement ? { statement: press.statement } : {}),
        ...(press.kind ? { kind: press.kind } : {}),
        ...(press.need !== undefined ? { need: press.need } : {}),
      };
    default:
      return { action: press.button };
  }
}

/** A card's answers: Valider / Appliquer, Modifier, Plus tard, Sans suite, Réanalyser, Ignorer. */
export type CardButton = "apply" | "edit" | "later" | "excluded" | "reread" | "reject";

/**
 * The answers a card offers (rev 2 layer 4a, the owner's decisions 1 and 4). In the guided analysis: Valider · Modifier
 * · Plus tard · Sans suite · Réanalyser (Modifier: a new request's title, or the need's own words, LN.4); « Ignorer »
 * goes. A card that takes a need out of its request: « Plus tard » and « Sans suite », the PO's choice at the click (the
 * model only proposes « out »), and Ignorer to leave it where it is. Any other card René writes: Appliquer, Modifier
 * where there is a title to write, Ignorer.
 */
export function cardButtons(operation: ChangeOperation, guided: boolean): CardButton[] {
  if (guided) return ["apply", "edit", "later", "excluded", "reread"];
  // A need taken out of its request, or a request deleted (LT 5b): its needs' fate is the PO's choice at the click.
  if (operation === "release" || operation === "delete") return ["later", "excluded", "reject"];
  return operation === "rename" || operation === "create" ? ["apply", "edit", "reject"] : ["apply", "reject"];
}

/** The answers that say « not like this », behind « Autres choix » when a card has more than three answers. */
export type MenuButton = "later" | "excluded" | "reread";
const MENU_BUTTONS: ReadonlySet<CardButton> = new Set<MenuButton>(["later", "excluded", "reread"]);
const inMenu = (b: CardButton): b is MenuButton => MENU_BUTTONS.has(b);

/**
 * How a card shows its answers (the owner's pick A, 2026-12-11): three at most. A card with more (the guided card:
 * Valider · Modifier · Plus tard · Sans suite · Réanalyser) keeps its « yes » answers visible (Valider, and Modifier,
 * the PO's yes in their own words) and puts the « not like this » ones behind « Autres choix », each with its line. A
 * card with three answers or fewer shows them all, no menu.
 */
export function cardLayout(buttons: readonly CardButton[]): { visible: CardButton[]; menu: MenuButton[] } {
  if (buttons.length <= 3) return { visible: [...buttons], menu: [] };
  return { visible: buttons.filter((b) => !inMenu(b)), menu: buttons.filter(inMenu) };
}

/**
 * A decision the API refused (422) that the card says calmly, by the detail's prefix: `choice` (« Plus tard » / « Sans
 * suite » where none is taken, or none where one is needed, `choice:`), `need` (« Modifier le besoin »'s words or need
 * refused, `need:`). Null for any other error: the card shows it as one.
 */
export type CardRefusal = "choice" | "need";
export function cardRefusal(status: number, detail: string): CardRefusal | null {
  if (status !== 422) return null;
  if (detail.startsWith("choice:")) return "choice";
  if (detail.startsWith("need:")) return "need";
  return null;
}

/** A need's sentence, as the API bounds it (`analysis/reading/schema.py`, STATEMENT_MIN / STATEMENT_MAX). */
export const STATEMENT = { min: 3, max: 200 } as const;
export type StatementProblem = "short" | "too_long" | "unchanged";

/** A sentence as the API stores it: trimmed, its runs of blanks collapsed. */
const clean = (text: string) => text.split(/\s+/).filter(Boolean).join(" ");

/**
 * What « Modifier le besoin » sends (LN.4): the PO's sentence when it differs from the one shown, the kind when they
 * picked one; or why not (too short, too long, nothing changed), checked before sending as the API checks it.
 */
export function needEdit(
  text: string,
  shown: string,
  kind: NeedKind | null,
): { statement?: string; kind?: NeedKind } | StatementProblem {
  const typed = clean(text);
  if (typed.length < STATEMENT.min) return "short";
  if (typed.length > STATEMENT.max) return "too_long";
  const edit = { ...(typed !== clean(shown) ? { statement: typed } : {}), ...(kind ? { kind } : {}) };
  return Object.keys(edit).length > 0 ? edit : "unchanged";
}

/** The words of the lines (`t.changes.proposal.lines`): each takes the keys and counts code gave. */
export type ProposalLineWords = {
  place: (need: string, from: string | null, to: string) => string;
  release: (need: string, from: string | null, choice: NeedAside | null) => string;
  merge: (absorbed: string, into: string, needs: number) => string;
  move: (request: string, from: string | null, to: string) => string;
  /** LT 5b: the card asks the needs' fate, the PO answers it with its buttons. */
  delete: (request: string, needs: number) => string;
  exclude: (feedback: string) => string;
  include: (feedback: string) => string;
  /** §4.1 B: its label, and the requests it takes by key (their count when the diff lacks them). */
  create_theme: (label: string, members: string | null, requests: number) => string;
  merge_theme: (absorbed: string, into: string) => string;
  delete_theme: (theme: string) => string;
  edit_need: (need: string) => string;
  split_need: (need: string) => string;
  merge_needs: (feedback: string) => string;
  add_need: (feedback: string) => string;
  delete_need: (need: string) => string;
  bug_status: (request: string) => string;
  bug_severity: (request: string) => string;
  reclassify: (request: string) => string;
  /** The keys a line lists: « REQ-34 et REQ-35 ». */
  and: string;
};

/** « REQ-34 », « REQ-34 et REQ-35 », « REQ-34, REQ-35 et REQ-36 ». */
function keysListed(keys: readonly string[], and: string): string {
  if (keys.length <= 1) return keys[0] ?? "";
  return `${keys.slice(0, -1).join(", ")} ${and} ${keys[keys.length - 1]}`;
}

/**
 * « Ignorer » said as its result where it could be taken for « Sans suite »: on a need taken out of its request it
 * leaves the need there (« Laisser dans REQ-258 »). Null elsewhere: the card says « Ignorer ».
 */
export function keepInLabel(
  operation: ChangeOperation,
  detail: ChangeDetail,
  keepIn: (request: string) => string,
): string | null {
  return operation === "release" && detail.source ? keepIn(detail.source.key) : null;
}

/** « REQ-12 « SSO SAML » »: an object by its key and its title as shown. */
export function named(value: Named | null | undefined): string | null {
  return value ? `${value.key} « ${value.title} »` : null;
}

/** The card's line for `operation`; null when the diff lacks what the line needs (the card then shows before → after). */
export function proposalLine(operation: ChangeOperation, detail: ChangeDetail, w: ProposalLineWords): string | null {
  const subject = named(detail.subject);
  const source = named(detail.source);
  const destination = named(detail.destination);
  const need = detail.need?.feedback_key ?? detail.feedback ?? null;
  const feedback = detail.feedback ?? detail.need?.feedback_key ?? null;
  switch (operation) {
    case "place":
      return need && destination ? w.place(need, source, destination) : null;
    case "release":
      return need ? w.release(need, source, detail.choice ?? null) : null;
    case "merge":
      return subject && destination ? w.merge(subject, destination, detail.needs ?? 0) : null;
    case "move":
      return subject && destination ? w.move(subject, source, destination) : null;
    case "delete":
      return detail.subject ? w.delete(detail.subject.key, detail.needs ?? 0) : null;
    case "exclude":
      return feedback ? w.exclude(feedback) : null;
    case "include":
      return feedback ? w.include(feedback) : null;
    case "create_theme":
      return detail.subject
        ? w.create_theme(detail.subject.title, detail.members?.length ? keysListed(detail.members, w.and) : null, detail.requests ?? 0)
        : null;
    case "merge_theme":
      return detail.subject && detail.destination
        ? w.merge_theme(detail.subject.key, detail.destination.key)
        : null;
    case "delete_theme":
      return subject ? w.delete_theme(subject) : null; // « TH-x « … » »: its key and its label
    case "edit_need":
      return need ? w.edit_need(need) : null;
    case "split_need":
      return need ? w.split_need(need) : null;
    case "merge_needs":
      return feedback ? w.merge_needs(feedback) : null;
    case "add_need":
      return feedback ? w.add_need(feedback) : null;
    case "delete_need":
      return need ? w.delete_need(need) : null;
    case "bug_status":
      return subject ? w.bug_status(subject) : null;
    case "bug_severity":
      return subject ? w.bug_severity(subject) : null;
    case "reclassify":
      return subject ? w.reclassify(subject) : null;
    default:
      return null;
  }
}

/**
 * What a card that replaced another does, to name it on the « remplacée » one: its line by key, or its title (a new
 * request: « Nouvelle demande « … » »), or the operation's name.
 */
export function replacementLine(
  view: { operation: ChangeOperation; detail: ChangeDetail },
  lines: ProposalLineWords,
  titles: Partial<Record<ChangeOperation, string>>,
): string {
  const line = proposalLine(view.operation, view.detail, lines);
  if (line) return line;
  const title = titles[view.operation] ?? view.operation;
  return view.detail.subject ? `${title} « ${view.detail.subject.title} »` : title;
}

/** The operations whose card also shows the value that changes (`before` → `after`): a need's sentence or kind, a
 * split's or a merge's new sentences, a bug's status, severity or kind. */
const VALUE_OPERATIONS: ReadonlySet<ChangeOperation> = new Set<ChangeOperation>([
  "edit_need",
  "split_need",
  "merge_needs",
  "add_need",
  "bug_status",
  "bug_severity",
  "reclassify",
]);

/** The value a card shows changing, or null: none for the other operations, nor when nothing differs. */
export function proposalValues(
  operation: ChangeOperation,
  detail: ChangeDetail,
): { before: string | null; after: string } | null {
  if (!VALUE_OPERATIONS.has(operation) || !detail.after || detail.after === detail.before) return null;
  return { before: detail.before && detail.before !== "None" ? detail.before : null, after: detail.after };
}
