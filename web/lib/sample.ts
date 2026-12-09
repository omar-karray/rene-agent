/**
 * « Recevoir un retour client » (ADR-109, `api/app/seedgen/sample.py`): one fictional customer feedback, written by
 * the generator, reviewed by the PO in a modal, delivered to its channel, read by ingest, then analysed with René.
 *
 * Types of `GET /flux/sample` and the pure rules the Flux page follows; the calls are in `api.ts`, the hooks and
 * screens in `app/(produit)/flux/sample-*.tsx`. Types only from elsewhere: `node --test` runs this file as is.
 */

import type { Channel, FeedbackKind } from "./product";

/** `review`: the item waits for the PO; `delivering`, `ingesting`: on its way; `done`: found (`feedback_key`). */
export type SampleStep = "idle" | "generating" | "review" | "delivering" | "ingesting" | "done" | "error";
/** What went wrong: the generator, its checks (dropped twice), the delivery, the ingest. */
export type SampleError = "generation" | "dropped" | "delivery" | "ingest";

/** The generated feedback as the modal shows it: the text the PO may edit, and what code chose. */
export type SampleItem = {
  id: string;
  channel: Channel;
  subject: string | null;
  text: string;
  company: string;
  new_company: boolean;
  author: string;
  role: string;
  kind: FeedbackKind;
  /** A Plane comment's work item, by its title. */
  comment_on: string | null;
  /** The instant it is dated: when it was written. */
  received_at: string;
  /** Carries an instruction addressed to an AI (a security test). */
  injection: boolean;
  /** The model that wrote it (its batch's): the modal's chip, the generator's, not René's. */
  provider: string;
  model: string;
};

export type SampleView = {
  step: SampleStep;
  /** The person asking started it: only they see the item, send or cancel it. */
  yours: boolean;
  item: SampleItem | null;
  feedback_id: number | null;
  feedback_key: string | null;
  error: SampleError | null;
  /** The technical line under the error (English). */
  detail: string | null;
  expires_at: string | null;
};

export const SAMPLE_KEY = ["flux-sample"] as const;
/** The API's bound on the PO's text (`sample.MAX_TEXT`). */
export const MAX_TEXT = 4000;
/** How often the page asks while something runs on the server. */
export const POLL_MS = 1000;

const RUNNING: readonly SampleStep[] = ["generating", "delivering", "ingesting"];

export function isRunning(step: SampleStep | undefined): boolean {
  return step !== undefined && RUNNING.includes(step);
}

/** TanStack Query's `refetchInterval`: every second while the server works, not otherwise. */
export function pollInterval(view: SampleView | undefined): number | false {
  return isRunning(view?.step) ? POLL_MS : false;
}

/**
 * The modal's part: the whole flow of this person's feedback, from its writing to its read (or a failure): the page
 * behind never changes, and once ingest has saved it the modal closes into René's chat.
 */
export function inModal(view: SampleView): boolean {
  return view.yours && view.step !== "idle" && view.step !== "done";
}

/** The feedback is on its way: sent, travelling to its channel, being read. */
export function delivering(view: SampleView): boolean {
  return view.step === "delivering" || view.step === "ingesting";
}

/** Someone else's flow is going on: the button waits (one at a time for the whole API). */
export function othersBusy(view: SampleView | undefined): boolean {
  if (!view || view.yours) return false;
  return isRunning(view.step) || view.step === "review";
}

/** The PO's text can be sent: not blank, within the API's bound. */
export function canSend(text: string): boolean {
  const trimmed = text.trim();
  return trimmed.length > 0 && text.length <= MAX_TEXT;
}

export type StageState = "done" | "current" | "waiting" | "failed";
export type Stage = { id: "prepare" | "deliver"; state: StageState };

/**
 * The two lines the modal lists: the generator agent writes it, it arrives by its channel (the delivery and ingest's
 * collection of it, one line: then the modal closes into René's chat).
 */
export function stages(view: SampleView): Stage[] {
  const at: Record<SampleStep, number> = {
    idle: 0,
    generating: 0,
    review: 1,
    delivering: 1,
    ingesting: 1,
    done: 2,
    error: view.error === "ingest" || view.error === "delivery" ? 1 : 0,
  };
  const current = at[view.step];
  const ids: Stage["id"][] = ["prepare", "deliver"];
  return ids.map((id, i) => ({
    id,
    state: i < current ? "done" : i > current ? "waiting" : view.step === "error" ? "failed" : "current",
  }));
}

/** The feedback the guided analysis starts on (its key): the flow's, once it is found and this tab followed it there. */
export function handOff(view: SampleView | undefined, followed: boolean): string | null {
  if (!followed || !view?.yours || view.step !== "done") return null;
  return view.feedback_key;
}

/**
 * What René's chat is sent once the new feedback is found: the skill's command on it. With no session, one starts on
 * it; while one runs, the feedback joins its queue (`analysis/guided/queue.py`, `arrivals`): nothing waits.
 */
export function analyseCommand(feedbackKey: string): string {
  return `/analyser ${feedbackKey}`;
}
