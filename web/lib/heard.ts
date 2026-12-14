/**
 * What René hears of the PO's own actions elsewhere (rev 2 layer 2, L7.2, ADR-115): `GET /activity/stream?thread=`
 * sends `event: after` for a change made on a page, a card decided on the Flux panel, a story drafted, sent or deleted
 * from the Stories page (`api/app/activity/heard.py`). The server records each one in the fact's own transaction; the
 * web never reports them. The open chat writes René's « after » line from it, by code (no model call), in the PO's
 * locale (`lib/i18n/heard-fr.ts`, `heard-en.ts`). The thread's checkpoint never stores them: a reload reads them again
 * from the feed (`AfterEntry`). The chat draws each once (René logic 2, `chat-view.ts` `splitHeard`): a click on a card
 * of the thread is René's reaction in the thread, at its time; anything else goes to « Pendant ce temps » at the top.
 * René's next turn reads the same events as notes.
 *
 * One run event among them (rev 2 layer 4b, plan LB.5): an analysis, or a guided step, that made a bug S1 is heard by
 * whoever ran it, with its alarms (« Attention : FB-n signale un bug bloquant ; REQ-m passe en S1. », `lib/bug-lines.ts`).
 */

import type { ChangeOperation } from "./changes";
import type { HeardDetail, Priority } from "./organise-lines";
import type { WriteKind } from "./refresh";

export const HEARD_TYPES = [
  "run.finished", // its S1 alarms only
  "change.applied",
  "change.undone",
  "proposal.decided",
  "story.drafted",
  "story.rejected", // before migration 0038: still read, its old line
  "story.set_aside",
  "story.taken_back",
  "story.pushed",
  "story.push_failed",
  "story.edited",
  "story.deleted",
  "story.restored",
] as const;
export type HeardType = (typeof HEARD_TYPES)[number];
/** A bug request a run made S1, and the report that tipped it, by key (« REQ-34 », « FB-29 »). */
export type S1Alarm = { request: string; feedback: string };

/** A story edit's changed parts, as the API codes them (`api/app/stories/written_by.py` `StoryField`). */
export const EDITED_PARTS = ["title", "description", "criteria", "points"] as const;
export type EditedPart = (typeof EDITED_PARTS)[number];

/** The card outcomes the stream tells (an applied card is told by its change, a done one by the page's change). */
export type HeardDecision = "rejected" | "stale";

export type Heard = {
  /** The event's id (`activity_event.id`). */
  id: number;
  type: HeardType;
  /** The keys it names: a story's first (« US-7 », then its request), a change's targets. */
  refs: readonly string[];
  operation: ChangeOperation | null;
  status: HeardDecision | null;
  /** A change René proposed and the PO accepted. */
  proposed: boolean;
  /** A sent story's work item (« CAD-12 »). */
  planeRef: string | null;
  /** A story event tells a story or a bug's sheet (rev 2 layer 4b: `refs` then starts with its request). */
  kind: "story" | "bug";
  /** The priority a bug's sheet was sent with (« urgent »), as Plane names it. */
  priority: string | null;
  /**
   * A change's keys, counts, choice and priority codes (rev 2 layer 4b), for its « C'est fait : … » line
   * (`lib/organise-lines.ts`); null when the event kept none (one logged before), the generic line then says it.
   */
  detail: HeardDetail | null;
  /** The card a change or a decision answered (René's proposal): the chat does not repeat what that card says. */
  proposalId?: number;
  /** A run's end (`run.finished`): the bug requests it made S1; absent on every other event. */
  alarms?: readonly S1Alarm[];
  /** A story edit (`story.edited`): the parts the PO changed (« Noté : vous avez changé le titre de US-32. »). */
  fields?: readonly EditedPart[];
  /** A story drafted again (`story.drafted`, the PO's « Régénérer »): « J'ai réécrit US-32… ». */
  again?: boolean;
  at: string;
};

/** The words René's « after » lines are written with, one locale's. */
export type HeardWords = {
  /** The « Pendant ce temps » block's title, at the top of the thread (René logic 2). */
  during: string;
  region: string;
  dismiss: string;
  line: (heard: Heard) => string;
};

/** The keys as a line lists them: « REQ-34 », « REQ-34 et REQ-35 », « REQ-34, REQ-35 et TH-3 ». */
export function keyList(refs: readonly string[], and: string): string {
  if (refs.length <= 1) return refs[0] ?? "";
  return `${refs.slice(0, -1).join(", ")} ${and} ${refs[refs.length - 1]}`;
}

const isType = (v: unknown): v is HeardType => HEARD_TYPES.includes(v as HeardType);
const text = (v: unknown): string | null => (typeof v === "string" && v !== "" ? v : null);

/** An `after` event's data → what was heard; anything malformed → null. */
export function parseHeard(data: string): Heard | null {
  try {
    return heardOf(JSON.parse(data));
  } catch {
    return null;
  }
}

/**
 * A `changed` event (the page's stream, owner 2026-12-14: a change no « after » line carries: René's or a run's
 * writes, another person's) → what it refreshes (`lib/refresh.ts`): a story's row, or the change's operation (one
 * this web does not know yet refreshes every view); anything malformed → null.
 */
export function changedKind(data: string): WriteKind | null {
  try {
    const raw = JSON.parse(data) as Record<string, unknown>;
    if (typeof raw !== "object" || raw === null || typeof raw.type !== "string") return null;
    if (raw.type.startsWith("story.")) return "story";
    if (raw.type !== "change.applied" && raw.type !== "change.undone") return null;
    return typeof raw.operation === "string" ? (raw.operation as WriteKind) : "proposal";
  } catch {
    return null;
  }
}

/**
 * A line kept in the conversation: the thread's read (`GET /assistant/threads/{id}`, `api/app/assistant/after_lines.py`)
 * lays each one after the turn it happened in or after (`turn`, 0: before the first message).
 */
export type AfterEntry = { kind: "after"; turn: number; heard: Heard };

/** A thread entry of kind `after`, as the API sends it → the line; anything malformed → null (the line is dropped). */
export function afterEntryOf(raw: unknown): AfterEntry | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { turn, heard } = raw as Record<string, unknown>;
  const told = heardOf(heard);
  return typeof turn === "number" && told !== null ? { kind: "after", turn, heard: told } : null;
}

/** The stream's `Heard` (snake case, as `api/app/activity/heard.py` sends it) → the web's; malformed → null. */
export function heardOf(raw: unknown): Heard | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { id, type, refs, operation, status, proposed, plane_ref, kind, priority, detail, proposal_id, alarms, fields, again, at } =
    raw as Record<string, unknown>;
  if (typeof id !== "number" || !isType(type) || !Array.isArray(refs)) return null;
  const raised = alarmsOf(alarms);
  const parts = Array.isArray(fields) ? fields.filter((f): f is EditedPart => (EDITED_PARTS as readonly unknown[]).includes(f)) : [];
  if (type === "run.finished" && raised.length === 0) return null; // a run's end is heard for its alarms only
  return {
    id,
    type,
    refs: refs.filter((r): r is string => typeof r === "string"),
    operation: text(operation) as ChangeOperation | null,
    status: status === "rejected" || status === "stale" ? status : null,
    proposed: proposed === true,
    planeRef: text(plane_ref),
    kind: kind === "bug" ? "bug" : "story",
    priority: text(priority),
    detail: detailOf(detail),
    ...(typeof proposal_id === "number" && Number.isInteger(proposal_id) ? { proposalId: proposal_id } : {}),
    ...(raised.length > 0 ? { alarms: raised } : {}),
    ...(parts.length > 0 ? { fields: parts } : {}),
    ...(again === true ? { again: true } : {}),
    at: typeof at === "string" ? at : "",
  };
}

/** The alarms a run's end carries, each kept only when both its keys are text. */
function alarmsOf(raw: unknown): S1Alarm[] {
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((a) => {
    if (typeof a !== "object" || a === null) return [];
    const { request, feedback } = a as Record<string, unknown>;
    return typeof request === "string" && typeof feedback === "string" ? [{ request, feedback }] : [];
  });
}

const count = (v: unknown): number | undefined => (typeof v === "number" && Number.isFinite(v) ? v : undefined);
const key = (v: unknown): string | undefined => text(v) ?? undefined;
const priorityOf = (v: unknown): Priority | undefined =>
  typeof v === "object" && v !== null && !Array.isArray(v) ? (v as Priority) : undefined;

/** The feed's detail of a change (`told_detail`), each field kept only when it has its type; nothing → null. */
function detailOf(raw: unknown): HeardDetail | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const d = raw as Record<string, unknown>;
  const fields: HeardDetail = {
    subject: key(d.subject),
    source: key(d.source),
    destination: key(d.destination),
    need_feedback: key(d.need_feedback),
    needs: count(d.needs),
    total: count(d.total),
    requests: count(d.requests),
    members: Array.isArray(d.members) ? d.members.filter((m): m is string => typeof m === "string") : undefined,
    choice: d.choice === "later" || d.choice === "excluded" ? d.choice : undefined,
    feedback: key(d.feedback),
    priority_before: priorityOf(d.priority_before),
    priority_after: priorityOf(d.priority_after),
  };
  const kept = Object.fromEntries(Object.entries(fields).filter(([, v]) => v !== undefined)) as HeardDetail;
  return Object.keys(kept).length > 0 ? kept : null;
}
