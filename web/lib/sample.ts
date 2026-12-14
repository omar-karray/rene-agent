/**
 * « Recevoir un retour client » (ADR-109, `api/app/seedgen/sample.py`): one fictional customer feedback to test the
 * assistant with, written by the generator (« Générer ») or by the tester (« Écrire »), reviewed in a modal,
 * delivered to its channel, read by ingest, then left unread or sent into the analysis pipeline (« Après l'envoi »).
 *
 * Types of `/flux/sample*` and the pure rules the Flux page follows; the calls are in `api.ts`, the hooks and screens
 * in `app/(produit)/flux/sample-*.tsx`. Types only from elsewhere: `node --test` runs this file as is.
 */

import type { Channel, FeedbackKind, Segment } from "./product";

/** `review`: the item waits for its owner; `delivering`, `ingesting`: on its way; `done`: found (`feedback_key`). */
export type SampleStep = "idle" | "generating" | "review" | "delivering" | "ingesting" | "done" | "error";
/** What went wrong: the generator, its checks (dropped twice), the delivery, the ingest. */
export type SampleError = "generation" | "dropped" | "delivery" | "ingest";
/** `generator`: a model wrote it; `tester`: the person did, no model. */
export type SampleOrigin = "generator" | "tester";
/** « Après l'envoi »: `analyse` starts the analysis pipeline once the feedback is found; `unread` starts nothing. */
export type After = "analyse" | "unread";

/** The feedback as the review shows it: the text its owner may edit, and what was chosen for it. */
export type SampleItem = {
  id: string;
  channel: Channel;
  subject: string | null;
  text: string;
  /** "" for a tester's feedback sent with no account. */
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
  origin: SampleOrigin;
  /** The model that wrote it (the generator's, never the assistant's); both "" for a tester's feedback. */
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
  /** From the send on: what follows the delivery. */
  after: After | null;
  /** `done` with `analyse`: the analysis run to follow (`GET /runs/{id}/trace`). */
  analysis_run_id: number | null;
  /** `done` with `analyse`: why the analysis did not start (English). */
  analysis_refused: string | null;
};

// ── « Générer »: the settings, the model, the preview ──────────────────────────────────────────────

/** The settings code draws for one item; each one the tester may change (`sample_preview.SampleSettings`). */
export type SampleSettings = {
  channel: Channel;
  kind: FeedbackKind;
  /** A focus module (its id); null: drawn among all of them. */
  module: string | null;
  new_company: boolean;
  injection: boolean;
  /** The tester's free instruction to the generator; null: none. */
  instruction: string | null;
  seed: number;
};

/** A model the generator may write with: verified for JSON in the console's catalog (ADR-121). */
export type GeneratorModel = {
  provider: string;
  /** Where it runs, as the UIs name it; never a host or a key. */
  label: string;
  model: string;
  /** Nothing leaves the machine: no masking; else the canon guard on every message. */
  self_hosted: boolean;
};

export type AccountOption = {
  id: string;
  name: string;
  segment: Segment;
  contacts: { name: string; role: string }[];
};

export type SampleOptions = {
  /** Empty: no model can write (« Écrire » still works). */
  models: GeneratorModel[];
  default: GeneratorModel | null;
  /** A first draw, so the modal opens on settings. */
  draw: SampleSettings;
  channels: Channel[];
  kinds: FeedbackKind[];
  modules: { id: string; name: string }[];
  accounts: AccountOption[];
  /** What a Plane comment may sit under (« Écrire »). */
  backlog: { id: string; title: string; module: string }[];
  max_text: number;
  max_instruction: number;
};

/** The item code plans from the settings, before any model call. */
export type PlannedItem = {
  channel: Channel;
  kind: FeedbackKind;
  module: string;
  module_name: string;
  /** A canon account's name; null: a new company, named by the model. */
  company: string | null;
  segment: Segment;
  seats: number;
  plan: string;
  /** A canon contact; null: invented by the model. */
  author: string | null;
  role: string | null;
  comment_on: string | null;
  injection: boolean;
  words: [number, number];
};

/** One model call as it is sent: its prompt file, the version, the messages after the client's masking. */
export type PromptCall = {
  step: "invent_companies" | "draft";
  prompt: string;
  version: string;
  /** Empty: written from the first call's answer, unknown before it (a new company's draft). */
  messages: { role: "system" | "user"; text: string }[];
};

export type SamplePreview = {
  settings: SampleSettings;
  item: PlannedItem;
  provider: string;
  model: string;
  /** A cloud provider: every message went through the canon guard. */
  masked: boolean;
  calls: PromptCall[];
};

/** `GET /flux/sample/preview`'s query: the settings and the chosen model, flat (null values left out). */
export function previewQuery(settings: SampleSettings, model: GeneratorModel): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(settings)) {
    if (value !== null && value !== "") params.set(key, String(value));
  }
  params.set("provider", model.provider);
  params.set("model", model.model);
  return params.toString();
}

/** Two models are the same choice. */
export function sameModel(a: GeneratorModel | null, b: GeneratorModel | null): boolean {
  return a !== null && b !== null && a.provider === b.provider && a.model === b.model;
}

// ── « Écrire »: the tester's own feedback ────────────────────────────────────────────────────────────

/** What the tester types and chooses (`sample_written.WriteBody`). */
export type WriteDraft = {
  channel: Channel;
  kind: FeedbackKind;
  /** null: a customer with no account. */
  account_id: string | null;
  author: string | null;
  subject: string;
  /** BL-…: a Plane comment's work item. */
  comment_on: string | null;
  text: string;
};

/** The channels whose feedback has a subject (an e-mail, an Intake ticket). */
export function hasSubject(channel: Channel): boolean {
  return channel === "email" || channel === "intake";
}

/** What « Écrire » still lacks before it can be read back, in the API's terms; empty: ready. */
export function writeMissing(draft: WriteDraft, maxText: number): ("author" | "subject" | "comment_on" | "text")[] {
  const missing: ("author" | "subject" | "comment_on" | "text")[] = [];
  if (draft.account_id !== null && !draft.author) missing.push("author");
  if (hasSubject(draft.channel) && !draft.subject.trim()) missing.push("subject");
  if (draft.channel === "comment" && !draft.comment_on) missing.push("comment_on");
  if (!canSend(draft.text, maxText)) missing.push("text");
  return missing;
}

/** The body `POST /flux/sample/write` takes: only the fields the channel and the account carry. */
export function writeBody(draft: WriteDraft) {
  return {
    channel: draft.channel,
    kind: draft.kind,
    account_id: draft.account_id,
    author: draft.account_id === null ? null : draft.author,
    subject: hasSubject(draft.channel) ? draft.subject.trim() : null,
    comment_on: draft.channel === "comment" ? draft.comment_on : null,
    text: draft.text,
  };
}

// ── The flow ─────────────────────────────────────────────────────────────────────────────────────────

export const SAMPLE_KEY = ["flux-sample"] as const;
export const SAMPLE_OPTIONS_KEY = ["flux-sample", "options"] as const;
/** The API's bound on the text (`sample.MAX_TEXT`). */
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
 * The server's part of the modal: this person's flow, from its writing to its read (or a failure). Its end (`done`)
 * stays in the modal only for the tab that followed it there (`useSampleFlow`); a reload after the end shows nothing.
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

/** The text can be sent: not blank, within the API's bound. */
export function canSend(text: string, max = MAX_TEXT): boolean {
  return text.trim().length > 0 && text.length <= max;
}

/** « Après l'envoi », kept per browser: anything but `analyse` reads as the default, « Laisser non lu ». */
export function parseAfter(raw: string | null): After {
  return raw === JSON.stringify("analyse") ? "analyse" : "unread";
}

export type StageState = "done" | "current" | "waiting" | "failed";
export type StageId = "prepare" | "deliver" | "read" | "analyse";
export type Stage = { id: StageId; state: StageState };

/**
 * The lines the modal lists once the feedback is sent: it was written, it travels to its channel, ingest reads it,
 * and, with « Lancer l'analyse », the analysis starts (failed: it was refused, the feedback stays unread).
 */
export function stages(view: SampleView): Stage[] {
  const analyse = view.after === "analyse";
  const ids: StageId[] = analyse ? ["prepare", "deliver", "read", "analyse"] : ["prepare", "deliver", "read"];
  const at: Record<SampleStep, number> = {
    idle: 0,
    generating: 0,
    review: 1,
    delivering: 1,
    ingesting: 2,
    done: ids.length,
    error: view.error === "ingest" ? 2 : view.error === "delivery" ? 1 : 0,
  };
  const current = at[view.step];
  const refused = view.step === "done" && analyse && view.analysis_run_id === null;
  return ids.map((id, i) => {
    if (id === "analyse" && refused) return { id, state: "failed" };
    const state: StageState =
      i < current ? "done" : i > current ? "waiting" : view.step === "error" ? "failed" : "current";
    return { id, state };
  });
}
