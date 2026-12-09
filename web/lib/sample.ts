/**
 * « Recevoir un retour client » (ADR-109, `api/app/seedgen/sample.py`): one fictional customer feedback, written by
 * the generator, reviewed by the PO in a modal, delivered to its channel, read by ingest, then analysed with René.
 *
 * Types of `GET /flux/sample` and the pure rules the Flux page follows; the calls are in `api.ts`, the hooks and
 * screens in `app/(produit)/flux/sample-*.tsx`. Types only from elsewhere: `node --test` runs this file as is.
 */

import type { GuidedView } from "./guided";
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

/** The modal's part of the flow: the generator writing, the review, or a failure of the generator. */
export function inModal(view: SampleView): boolean {
  if (!view.yours) return false;
  if (view.step === "generating" || view.step === "review") return true;
  return view.step === "error" && (view.error === "generation" || view.error === "dropped");
}

/** The right pane's part: the delivery and the read, or their failure. */
export function inPane(view: SampleView): boolean {
  if (!view.yours) return false;
  if (view.step === "delivering" || view.step === "ingesting") return true;
  return view.step === "error" && (view.error === "delivery" || view.error === "ingest");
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
export type Stage = { id: "prepare" | "deliver" | "read"; state: StageState };

/** The three lines the right pane lists: René prepares it, it arrives by its channel, René reads it. */
export function stages(view: SampleView): Stage[] {
  const at: Record<SampleStep, number> = {
    idle: 0,
    generating: 0,
    review: 1,
    delivering: 1,
    ingesting: 2,
    done: 3,
    error: view.error === "ingest" ? 2 : view.error === "delivery" ? 1 : 0,
  };
  const current = at[view.step];
  const ids: Stage["id"][] = ["prepare", "deliver", "read"];
  return ids.map((id, i) => ({
    id,
    state: i < current ? "done" : i > current ? "waiting" : view.step === "error" ? "failed" : "current",
  }));
}

/**
 * What the header's button does: take up, in René's chat, the guided session that waits on the server (« Reprendre
 * l'analyse »: a new session cannot start while one waits, so a new feedback would not be read first), or receive a
 * new feedback.
 */
export function headerAction(guided: GuidedView | undefined): "resume" | "receive" {
  return guided?.status === "waiting" || guided?.status === "paused" ? "resume" : "receive";
}

/** The feedback the guided analysis starts on (its key): the flow's, once it is found and this tab followed it there. */
export function handOff(view: SampleView | undefined, followed: boolean): string | null {
  if (!followed || !view?.yours || view.step !== "done") return null;
  return view.feedback_key;
}

/** What René's chat is sent to analyse: the skill's command, on the new feedback first when there is one. */
export function analyseCommand(feedbackKey?: string): string {
  return feedbackKey ? `/analyser ${feedbackKey}` : "/analyser";
}
