/**
 * What René says once a change of the backlog is done (rev 2 layer 4b; conversation map §4.1 C and §2.2 D): « C'est
 * fait : REQ-35 est fusionnée dans REQ-34, qui regroupe maintenant 4 besoins. » One line per operation, written by code
 * from the change's keys and counts, worded through `OrganiseWords` (`lib/i18n/organise-fr.ts`, `organise-en.ts`).
 *
 * Two readers say the same words: a card applied in the chat (`proposal-card.tsx`'s footer, from the proposal's diff,
 * `factsOfProposal`) and a change made on a page while the chat is open (René's « after » line, L7, from the activity
 * feed's keys-only detail, `factsOfHeard`). The feed carries no title (rule 11): a line that would name one says the
 * keys only. `node --test` runs this file as is: its imports are types.
 */
import type { ChangeDetail, ChangeOperation, NeedAside, ProposalView } from "./changes";
import type { SprintPin } from "./plan";
import type { ImpactLevel, Moscow } from "./product";

/** A priority as codes (`Override` without the PO's note): what « passe en {après} » says. */
export type Priority = {
  impact_level?: ImpactLevel | null;
  effort_points?: number | null;
  moscow?: Moscow | null;
  sprint?: SprintPin | null;
};

/** What a done line needs of a change, from a card's diff or from the feed. Titles only from a card. */
export type ChangeFacts = {
  operation: ChangeOperation;
  /** The request or theme it is about (merge: the one absorbed). */
  subject: string | null;
  subjectTitle: string | null;
  /** move: the theme it left; place: the request the need left. */
  source: string | null;
  /** merge: the one kept; move: the theme; place: the request. */
  destination: string | null;
  destinationTitle: string | null;
  /** place: the feedback the need was read in, and its words (a card's only). */
  needFeedback: string | null;
  needStatement: string | null;
  /** merge: the needs moved; delete: the needs set aside; create: the needs it holds. */
  needs: number | null;
  /** merge: the needs the kept request holds now; merge_theme: its requests. */
  total: number | null;
  /** create_theme: the requests it holds (a count, and their keys when known). */
  requests: number | null;
  members: readonly string[] | null;
  /** delete: « plus tard » or « sans suite ». */
  choice: NeedAside | null;
  /** rename: the title applied. */
  title: string | null;
  /** rename: the PO wrote their own title (« Modifier »). */
  edited: boolean;
  priorityBefore: Priority | null;
  priorityAfter: Priority | null;
};

/** Every done line, per language. Each takes code's keys and counts. */
export type OrganiseWords = {
  /** « Ignorer », on any card (§4.1 C, §2.2 D). */
  ignored: string;
  renamed: (key: string, title: string, theme: boolean, edited: boolean) => string;
  merged: (absorbed: string, into: string, total: number | null) => string;
  moved: (request: string, theme: string, title: string | null) => string;
  deleted: (request: string, needs: number, choice: NeedAside | null) => string;
  placed: (feedback: string, statement: string | null, to: string, from: string | null) => string;
  created: (request: string, needs: number) => string;
  themeCreated: (theme: string, title: string | null, members: string | null, requests: number | null) => string;
  themesMerged: (absorbed: string, into: string, total: number | null) => string;
  themeDeleted: (theme: string) => string;
  /** A priority: into the next sprint, out of it, its pin removed, a new priority, the code's own again. */
  pinnedIn: (request: string) => string;
  pinnedOut: (request: string) => string;
  unpinned: (request: string) => string;
  prioritized: (request: string, after: string) => string;
  cleared: (request: string) => string;
  /** A priority in words: « Must · Impact élevé · 5 points ». */
  priority: (p: Priority) => string;
  /** « Annuler »: what comes back. */
  undoneMerge: (absorbed: string, needs: number | null) => string;
  undonePriority: (request: string, before: string | null) => string;
  /** The keys a line lists: « REQ-34 et REQ-35 ». */
  and: string;
};

const EMPTY: Omit<ChangeFacts, "operation"> = {
  subject: null,
  subjectTitle: null,
  source: null,
  destination: null,
  destinationTitle: null,
  needFeedback: null,
  needStatement: null,
  needs: null,
  total: null,
  requests: null,
  members: null,
  choice: null,
  title: null,
  edited: false,
  priorityBefore: null,
  priorityAfter: null,
};

/** The keys as a line lists them: « REQ-34 », « REQ-34 et REQ-35 », « REQ-34, REQ-35 et REQ-36 ». */
function listed(keys: readonly string[], and: string): string {
  if (keys.length <= 1) return keys[0] ?? "";
  return `${keys.slice(0, -1).join(", ")} ${and} ${keys[keys.length - 1]}`;
}

/** A card applied: its diff (titles included), the title applied, whether the PO wrote it. */
export function factsOfProposal(view: Pick<ProposalView, "operation" | "detail" | "applied" | "after" | "target">): ChangeFacts {
  const d: ChangeDetail = view.detail;
  const subject = view.operation === "create" ? (view.applied ?? d.subject?.key ?? null) : (d.subject?.key ?? null);
  const rename = view.operation === "rename";
  return {
    ...EMPTY,
    operation: view.operation,
    subject: rename ? view.target.key : subject,
    subjectTitle: d.subject?.title ?? null,
    source: d.source?.key ?? null,
    destination: d.destination?.key ?? null,
    destinationTitle: d.destination?.title ?? null,
    needFeedback: d.need?.feedback_key ?? null,
    needStatement: d.need?.statement ?? null,
    needs: d.needs,
    total: d.total ?? null,
    requests: d.requests ?? null,
    members: d.members ?? null,
    choice: d.choice ?? null,
    title: rename ? view.applied : null,
    edited: rename && view.applied !== null && view.applied !== view.after,
    priorityBefore: d.override_before ?? null,
    priorityAfter: d.override_after ?? null,
  };
}

/** The feed's keys-only detail of a change (`api/app/changes/service.py` `told_detail`); malformed fields dropped. */
export type HeardDetail = {
  subject?: string;
  source?: string;
  destination?: string;
  need_feedback?: string;
  needs?: number;
  total?: number;
  requests?: number;
  members?: string[];
  choice?: NeedAside;
  feedback?: string;
  priority_before?: Priority;
  priority_after?: Priority;
};

/** A change heard from the feed: keys and counts, no title. */
export function factsOfHeard(operation: ChangeOperation, d: HeardDetail): ChangeFacts {
  return {
    ...EMPTY,
    operation,
    subject: d.subject ?? null,
    source: d.source ?? null,
    destination: d.destination ?? null,
    needFeedback: d.need_feedback ?? null,
    needs: d.needs ?? null,
    total: d.total ?? null,
    requests: d.requests ?? null,
    members: d.members ?? null,
    choice: d.choice ?? null,
    priorityBefore: d.priority_before ?? null,
    priorityAfter: d.priority_after ?? null,
  };
}

const emptyPriority = (p: Priority | null) =>
  p === null || (p.impact_level == null && p.effort_points == null && p.moscow == null && p.sprint == null);

function priorityLine(f: ChangeFacts, w: OrganiseWords): string | null {
  const key = f.subject;
  if (key === null || f.priorityAfter === null) return null;
  const before = f.priorityBefore ?? {};
  const after = f.priorityAfter;
  if (after.sprint === "in" && before.sprint !== "in") return w.pinnedIn(key);
  if (after.sprint === "out" && before.sprint !== "out") return w.pinnedOut(key);
  if (before.sprint != null && after.sprint == null) return w.unpinned(key);
  return emptyPriority(after) ? w.cleared(key) : w.prioritized(key, w.priority(after));
}

/** The done line of an applied change; null when the change has no line of its own here (the generic one says it). */
export function organiseLine(f: ChangeFacts, w: OrganiseWords): string | null {
  const s = f.subject;
  switch (f.operation) {
    case "rename":
      return s && f.title ? w.renamed(s, f.title, s.startsWith("TH-"), f.edited) : null;
    case "merge":
      return s && f.destination ? w.merged(s, f.destination, f.total) : null;
    case "move":
      return s && f.destination ? w.moved(s, f.destination, f.destinationTitle) : null;
    case "delete":
      return s ? w.deleted(s, f.needs ?? 0, f.choice) : null;
    case "place":
      return f.needFeedback && f.destination ? w.placed(f.needFeedback, f.needStatement, f.destination, f.source) : null;
    case "create":
      return s ? w.created(s, f.needs ?? 0) : null;
    case "create_theme":
      return s ? w.themeCreated(s, f.subjectTitle, f.members?.length ? listed(f.members, w.and) : null, f.requests) : null;
    case "merge_theme":
      return s && f.destination ? w.themesMerged(s, f.destination, f.total) : null;
    case "delete_theme":
      return s ? w.themeDeleted(s) : null;
    case "reprioritize":
      return priorityLine(f, w);
    default:
      return null;
  }
}

/** The line of a change undone (« Annuler »), what comes back; null when it has none of its own. */
export function undoneLine(f: ChangeFacts, w: OrganiseWords): string | null {
  if (f.operation === "merge" && f.subject) return w.undoneMerge(f.subject, f.needs);
  if (f.operation === "reprioritize" && f.subject && f.priorityBefore !== null)
    return w.undonePriority(f.subject, emptyPriority(f.priorityBefore) ? null : w.priority(f.priorityBefore));
  return null;
}
