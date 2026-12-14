/**
 * Typed client for copilot-api. Same origin: Traefik routes /api to the API.
 * `request()` is shared with the developer console (app/console/_lib/api.ts); `api` holds the product endpoints.
 */
import type {
  ChangeVia,
  ChangeView,
  Decision,
  Fate,
  OperationArgs,
  Preview,
  ProposalView,
  TargetType,
} from "./changes";
import { parseAccount, type Account } from "./account";
import { leaveOnUnauthorized } from "./auth";
import type { FeedbackRoutes } from "./analysis-steps";
import type { CardAnswer, GuidedStart, GuidedView, StageAnswer } from "./guided";
import { formatKey } from "./keys";
import { parseHealth, type HealthReport, type LlmHealth, type StorageBackend, type StorageHealth } from "./health";
import type { PlanView, PreviewRequest, PreviewView, RationaleView } from "./plan";
import {
  previewQuery,
  writeBody,
  type After,
  type GeneratorModel,
  type SampleOptions,
  type SamplePreview,
  type SampleSettings,
  type SampleView,
  type WriteDraft,
} from "./sample";
import { parseSnapshot, type LiveWorkSnapshot, type WorkKind } from "./live-work";
import type { SheetAction, SheetDeletion, SheetEdit, SheetListItem, SheetOutcome, SheetView } from "./bugs";
import type {
  BatchReport,
  BatchRequest,
  BugTriage,
  EvidencePage,
  CustomerRequest,
  FeedbackDetail,
  FeedbackItem,
  InsightsSummary,
  RequestDetail,
  RunStatus,
  StoryAction,
  StoryDeletion,
  StoryListItem,
  StoryOutcome,
  StoryStatus,
  StoryView,
  Theme,
  UserStory,
} from "./product";

/** A non-2xx answer (status set) or an unreadable body. Network failures stay the fetch TypeError. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type RequestOptions = RequestInit & {
  /**
   * Non-2xx statuses whose JSON body is an answer, not a failure. `/health` answers 503 with the full report when
   * the system is down: that report is what the page must show.
   */
  dataStatuses?: readonly number[];
};

export async function request<T>(path: string, { dataStatuses = [], ...init }: RequestOptions = {}): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...init });
  // the session ended (René's sign-in, ADR-122): its « expired » view, with the way back to this page
  if (typeof window !== "undefined") leaveOnUnauthorized(response.status, window.location, (href) => window.location.assign(href));
  const body: unknown = await response.json().catch(() => undefined);
  const isData = response.ok || dataStatuses.includes(response.status);
  // A 503 without JSON is Traefik saying the API is gone, not the API's own report.
  if (isData && body !== undefined) return body as T;
  throw new ApiError(response.status, errorDetail(body) ?? `HTTP ${response.status}${isData ? " (invalid JSON)" : ""}`);
}

/** The API's `detail`: a string, or FastAPI's list of validation errors (`[{loc, msg}]`) joined in one line. */
function errorDetail(body: unknown): string | null {
  if (typeof body !== "object" || body === null || !("detail" in body)) return null;
  const { detail } = body;
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;
  const lines = detail.map((d: { loc?: unknown[]; msg?: unknown }) =>
    [Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "", typeof d.msg === "string" ? d.msg : ""]
      .filter(Boolean)
      .join(": "),
  );
  return lines.filter(Boolean).join("; ") || null;
}

/** A JSON request body with its content type. */
export function jsonBody(method: "POST" | "PATCH" | "PUT", body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

/** What a feedback list shows: a theme's members, or the ids an evidence list cites. */
export type FeedbackFilter = { theme: number } | { ids: readonly number[] };
const MAX_IDS = 50; // the API's bound

function feedbackQuery(filter: FeedbackFilter): string {
  const params = new URLSearchParams();
  if ("theme" in filter) params.set("theme", String(filter.theme));
  else filter.ids.slice(0, MAX_IDS).forEach((id) => params.append("ids", String(id)));
  return params.toString();
}

export const api = {
  /** The signed-in person as the gate names them (`local` without one) and their sign-out link. */
  me: async (): Promise<Account> => parseAccount(await request<unknown>("/me")),
  /** Overall status and one row per dependency; 200 or 503 with the same body. */
  health: async (): Promise<HealthReport> => parseHealth(await request<unknown>("/health", { dataStatuses: [503] })),
  /** Every provider's health and whether it can be chosen, and the defaults. */
  llmHealth: () => request<LlmHealth>("/health/llm"),
  /** The run work log now (R7, ADR-126): the objects worked on, the last 30 s of results; one kind or object. */
  liveWork: async (kind?: WorkKind, id?: number): Promise<LiveWorkSnapshot> => {
    const query = new URLSearchParams();
    if (kind !== undefined) query.set("kind", kind);
    if (id !== undefined) query.set("id", String(id));
    const search = query.size > 0 ? `?${query}` : "";
    return parseSnapshot(await request<unknown>(`/live/work${search}`));
  },
  /** Both storage backends and the active one. */
  storageHealth: () => request<StorageHealth>("/health/storage"),
  /** Switches the storage backend at runtime (demo fallback). */
  setStorage: (backend: StorageBackend) =>
    request<{ active: StorageBackend }>("/storage/active", jsonBody("PUT", { backend })),

  /** Every theme, largest first, with its counts, its requests (one per kind at most) and up to three quotes. */
  themes: () => request<Theme[]>("/themes"),
  /** The requests, both kinds (a `bug` one goes to triage, never to a story). */
  requests: () => request<CustomerRequest[]>("/requests"),
  /** One theme as the list shows it, for its own page; 404 when unknown. */
  theme: (id: number) => request<Theme>(`/themes/${id}`),
  /** One request with its theme, backlog match, rank (under `lens`) or severity, and stories; 404 when unknown. */
  requestDetail: (id: number, lens: string | null) =>
    request<RequestDetail>(`/requests/${id}${lens ? `?${new URLSearchParams({ lens })}` : ""}`),
  /** One page of a request's evidence, newest first, each row with its stored quote, and the total. */
  requestEvidence: (id: number, offset: number, limit: number) =>
    request<EvidencePage>(`/requests/${id}/evidence?${new URLSearchParams({ offset: String(offset), limit: String(limit) })}`),
  /** Every bug request with its severity (S1–S3) and the facts behind it, most severe first. */
  triage: () => request<BugTriage[]>("/triage"),
  /** The counts above the theme cards and « À regarder », in the API's order. */
  insightsSummary: () => request<InsightsSummary>("/insights/summary"),
  /** One feedback, whole, with its account, themes, request and source. */
  feedback: (id: number) => request<FeedbackDetail>(`/feedback/${id}`),
  /** A theme's members or the cited ids (at most 50), newest first. */
  feedbackList: (filter: FeedbackFilter) => request<FeedbackItem[]>(`/feedback?${feedbackQuery(filter)}`),

  /**
   * The plan now (TV.1): the horizon, the capacity, the features in plan order with the cut line, the bug lane, what
   * is not ranked. Rebuilt by code from the stored judgments under a lens (none: a plain count); no model call.
   * `horizonSprints`: a trial horizon (never saved), for the capacity meter of a what-if.
   */
  plan: (lens: string | null, horizonSprints: number | null = null) => {
    const params = new URLSearchParams(lens ? { lens } : {});
    if (horizonSprints !== null) params.set("horizon_sprints", String(horizonSprints));
    return request<PlanView>(`/prioritize${params.size > 0 ? `?${params}` : ""}`);
  },
  /** What a what-if would move (Impact, Effort, MoSCoW of up to ten requests, a trial horizon): code, never saved. */
  previewPlan: (body: PreviewRequest) => request<PreviewView>("/prioritize/preview", jsonBody("POST", body)),
  /** René's explanation of one request's place, written now (one model call). */
  explain: (requestId: number) =>
    request<RationaleView>(`/prioritize/explain/${requestId}`, { method: "POST" }),
  /** Starts a prioritize run (model calls): 202 with its id, 409 while it or an analysis runs. */
  runPrioritize: () => request<{ run_id: number }>("/prioritize/run", { method: "POST" }),
  /** The last prioritize run and whether it still runs: follow it at `/runs/{run_id}/trace`. */
  prioritizeStatus: () => request<RunStatus>("/prioritize/run"),

  /**
   * Drafts, critiques (INVEST) and estimates a story, then pauses for the PO's review: synchronous, 3 to 7 model
   * calls (about a minute). Nothing is written to Plane.
   */
  draftStory: (requestId: number) =>
    request<StoryOutcome>("/stories/draft", jsonBody("POST", { request_id: requestId })),
  /** The stories, newest first, optionally of one status; `waiting` says which wait for the PO. */
  stories: (status?: StoryStatus) =>
    request<StoryListItem[]>(status ? `/stories?status=${status}` : "/stories"),
  story: (storyId: number) => request<StoryView>(`/stories/${storyId}`),
  /** The PO's decision; `story` (the edits) comes with `approve` only. Approve is the only path to Plane. */
  /** The PO's answer at the review; `approve` may carry their last words and points (ADR-127: the PO's points). */
  resumeStory: (storyId: number, action: StoryAction, edits: { story?: UserStory; points?: number } = {}) =>
    request<StoryOutcome>(`/stories/${storyId}/resume`, jsonBody("POST", { action, ...edits })),
  /**
   * René's card on a story, applied by the PO (rev 2 layer 4b, ADR-114): `edit` saves the words and waits at the review
   * again, nothing sent; 409 when the story no longer waits. The delete is soft, `restore` undoes it.
   */
  editStory: (storyId: number, edits: { story?: UserStory; points?: number }) =>
    request<StoryOutcome>(`/stories/${storyId}/resume`, jsonBody("POST", { action: "edit", ...edits })),
  deleteStory: (storyId: number) => request<StoryDeletion>(`/stories/${storyId}`, { method: "DELETE" }),
  restoreStory: (storyId: number) => request<StoryDeletion>(`/stories/${storyId}/restore`, { method: "POST" }),
  /** « Réessayer l'envoi »: the failed push of an approved story, from the node that failed; 409 when none to retry. */
  pushStory: (storyId: number) => request<StoryOutcome>(`/stories/${storyId}/push`, { method: "POST" }),
  /** Drafts the top N of the plan in the background, one review each: 202 with its run id; 409 while a run is open. */
  startBatch: (body: BatchRequest) => request<{ run_id: number }>("/stories/batch", jsonBody("POST", body)),
  /** One batch's report, items in plan order (drafted, skipped with its reason, failed). */
  batch: (runId: number) => request<BatchReport>(`/stories/batch/${runId}`),
  /** The latest batch's report; 404 while there has been none. */
  latestBatch: () => request<BatchReport>("/stories/batch"),

  /** The PO's own title for a request or a theme (ADR-063): the `rename` operation through `POST /changes`, like
   *  every change; applied at once, logged, undoable. 422: title refused. */
  rename: (type: TargetType, id: number, title: string) =>
    request<ChangeView>(
      "/changes",
      jsonBody("POST", { operation: "rename", target: formatKey(type, id), title } satisfies OperationArgs),
    ),
  /** A target's change log (`REQ-34`, `TH-12`), newest first. */
  changes: (target: string) => request<ChangeView[]>(`/changes?${new URLSearchParams({ target })}`),
  /** What a merge, a move, « Pas une demande » or a placement would do now, or why it cannot; nothing is written. */
  previewChange: (args: OperationArgs) => request<Preview>("/changes/preview", jsonBody("POST", args)),
  /** The PO confirms it: applied at once, logged, undoable. 409 `{reason}` when it no longer applies. */
  /** `threadId`: made from a card of that conversation (ADR-127): logged in its thread, told there once. */
  applyChange: (args: OperationArgs, threadId?: string) =>
    request<ChangeView>(threadId ? `/changes?${new URLSearchParams({ thread_id: threadId })}` : "/changes", jsonBody("POST", args)),
  /** What became of a request that no longer exists (`REQ-34`); 404 when the log says nothing of it. */
  changeFate: (target: string) => request<Fate>(`/changes/fate?${new URLSearchParams({ target })}`),
  /** « Annuler »: the entry's inverse, by code; 409 with the reason when it cannot be undone now. */
  undoChange: (entryId: number, via: ChangeVia = "screen") =>
    request<ChangeView>(`/changes/${entryId}/undo`, jsonBody("POST", { via })),
  /** A change René proposed in the chat. */
  proposal: (id: number) => request<ProposalView>(`/proposals/${id}`),
  /**
   * The PO's decision on it: `title` with `edit` only; `choice` (« Plus tard » / « Sans suite ») with `apply` only, on a
   * card that takes a need out of its request. A second decision answers the first.
   */
  decideProposal: (id: number, decision: Decision) =>
    request<ProposalView>(`/proposals/${id}/decision`, jsonBody("POST", decision)),

  /** « Analyser avec René » (P7): the session as the Flux panel shows it; no model call. */
  guided: () => request<GuidedView>("/analysis/guided"),
  /** Code's route for each need of one feedback, wherever it is now (the panel's routes card; no model call). */
  feedbackRoutes: (feedbackId: number) => request<FeedbackRoutes>(`/analysis/routes/${feedbackId}`),
  /**
   * A new session, run to its first proposal (synchronous: a few model calls): over the new feedback (`scope` `new`, the
   * default) or the partial ones (`partial`), or over the `named` feedback only, in that order (`again`: read again,
   * though analysed already); `first`, a feedback id, is read before the others. A session that waits is answered as it
   * is. 409 while another analysis runs or a step is running.
   */
  startGuided: (start: GuidedStart = {}) =>
    request<GuidedView>(
      "/analysis/guided/start",
      Object.keys(start).length === 0 ? { method: "POST" } : jsonBody("POST", start),
    ),
  /**
   * The PO's answer to the proposal on screen (`title` with `edit` only; `statement` / `kind` / `need` with `edit_need`
   * only), then on to the next. An answer to another proposal moves nothing. 422: the title (`{problem}: …`), the need's
   * words (`need: …`) or a choice (`choice: …`) refused; 409: a step is running.
   */
  decideGuided: (proposalId: number, answer: CardAnswer | { action: "skip" | "stop" }) =>
    request<GuidedView>("/analysis/guided/decision", jsonBody("POST", { proposal_id: proposalId, ...answer })),
  /** « Reprendre »: a paused session goes on where it stopped. */
  /** The PO's answer to a step's card of the two-step analysis (ADR-127), from the feedback's panel. */
  answerStage: (answer: StageAnswer) => request<GuidedView>("/analysis/guided/decision", jsonBody("POST", answer)),
  resumeGuided: () => request<GuidedView>("/analysis/guided/resume", { method: "POST" }),

  /** « Recevoir un retour client » (ADR-109): the flow, one at a time for the whole API; no model call. */
  sample: () => request<SampleView>("/flux/sample"),
  /** The modal's options: the models offered (verified for JSON), today's default, a first draw, « Écrire »'s lists. */
  sampleOptions: () => request<SampleOptions>("/flux/sample/options"),
  /** « Tirer à nouveau »: other settings, drawn by code. */
  drawSample: () => request<SampleSettings>("/flux/sample/draw"),
  /** « Ce qui est envoyé au modèle »: the planned item and the prompt as the call sends it; no model call. 422, 503. */
  previewSample: (settings: SampleSettings, model: GeneratorModel) =>
    request<SamplePreview>(`/flux/sample/preview?${previewQuery(settings, model)}`),
  /** « Générer » (« Régénérer » from the review): the generator writes it on the chosen model. 409 busy, 503 no model. */
  startSample: (settings: SampleSettings, model: GeneratorModel) =>
    request<SampleView>(
      "/flux/sample",
      jsonBody("POST", { settings, provider: model.provider, model: model.model }),
    ),
  /** « Écrire »: the tester's own feedback goes to the same review; no model. 409 busy, 422 refused. */
  writeSample: (draft: WriteDraft) => request<SampleView>("/flux/sample/write", jsonBody("POST", writeBody(draft))),
  /** « Valider et envoyer »: the text, then the delivery, the read and, with `analyse`, the analysis. 409, 422. */
  sendSample: (text: string, after: After) =>
    request<SampleView>("/flux/sample/send", jsonBody("POST", { text, after })),
  /** « Annuler »: nothing is sent. */
  cancelSample: () => request<SampleView>("/flux/sample", { method: "DELETE" }),

  /** A bug sheet (rev 2 layer 4b): the sheet as stored, code's facts, and what is sent or would be. */
  bugSheet: (sheetId: number) => request<SheetView>(`/bugs/sheets/${sheetId}`),
  /** Every live bug sheet, newest first (the Stories list shows them beside the stories). */
  bugSheets: () => request<SheetListItem[]>("/bugs/sheets"),
  /** The PO's decision; `sheet` (the edits) comes with `approve` and `edit`. Approve is the only path to Plane. */
  resumeBugSheet: (sheetId: number, action: SheetAction, sheet?: SheetEdit) =>
    request<SheetOutcome>(`/bugs/sheets/${sheetId}/resume`, jsonBody("POST", sheet ? { action, sheet } : { action })),
  /** « Réessayer l'envoi »: the failed send of an approved sheet; 409 when none to retry. */
  retryBugSheetSend: (sheetId: number) => request<SheetOutcome>(`/bugs/sheets/${sheetId}/send`, { method: "POST" }),
  /** « Supprimer »: a draft or a set-aside (rejected) sheet only (a soft delete); « Annuler » brings it back. */
  deleteBugSheet: (sheetId: number) => request<SheetDeletion>(`/bugs/sheets/${sheetId}`, { method: "DELETE" }),
  restoreBugSheet: (sheetId: number) =>
    request<SheetDeletion>(`/bugs/sheets/${sheetId}/restore`, { method: "POST" }),
};
