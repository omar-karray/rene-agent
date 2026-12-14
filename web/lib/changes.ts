/**
 * The PO's changes to the analysis (René v2 P3, ADR-063, ADR-065, `api/app/changes/routes.py`): her own title for a
 * request or a theme; merge, move, « Pas une demande » and place on a page (previewed, then confirmed); René's
 * proposals in the chat and in the guided analysis (P7: a new request René wrote, `create`); the change log, its
 * undo, and what became of a request that no longer exists.
 *
 * Keys: `["changes", target]` (a target's history), `["proposal", id]` (a chat card), `["change-preview", args]`,
 * `["fate", target]`. A rename, a decision or an undo changes a title every screen shows: `invalidateTitles` marks
 * those screens' queries stale; an operation changes what the analysis holds: `invalidateAnalysis`. Each change the
 * page applies goes into the live memory first (`lib/live-store.ts`), so the screens play it as it lands.
 */
import type { Priority } from "./organise-lines";
import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";
import { api } from "./api";
import { rememberChange } from "./live-store";
import type { OverrideInput } from "./plan";
import { mergeEntries } from "./po-edits";
import type { GeneratedBy, Resolution } from "./product";

/** What the PO renames on a page. */
export type TargetType = "request" | "theme";
/** What a change names first (rev 2): a request, a theme, a need (BES-7), a feedback (FB-382). */
export type ChangeTargetType = TargetType | "need" | "feedback";
/** The object a change names first, by its typed key (REQ-34, TH-12, BES-7, FB-382). */
export type TargetRef = { key: string; type: ChangeTargetType; id: number };
export type ChangeActor = "po" | "rene" | "pipeline";
export type ChangeVia = "chat" | "screen" | "run";
export type ChangeOperation =
  | "rename"
  | "merge"
  | "move"
  | "delete"
  | "place"
  | "reanalyse"
  | "reprioritize"
  /** A new request: René's in the guided analysis (P7), or the PO's from needs held anywhere (L2.3). */
  | "create"
  // Rev 2 (ADR-113 to ADR-119): a need out of its request, a feedback out of / back into the analysis,
  | "release"
  | "exclude"
  | "include"
  // the themes,
  | "create_theme"
  | "merge_theme"
  | "delete_theme"
  // the needs (BES-n),
  | "edit_need"
  | "split_need"
  | "merge_needs"
  | "add_need"
  | "delete_need"
  /** The PO's verdict on a need over grounding's (the two-step analysis, ADR-127). */
  | "judge_need"
  // and the bugs.
  | "bug_status"
  | "bug_severity"
  | "reclassify";
/** What the PO runs from a request's or a theme's page besides rename (ADR-065). */
export type PageOperation = "merge" | "move" | "delete" | "place";
export type UndoRefusal =
  "not_undoable" | "already_undone" | "target_gone" | "changed_since";
/** Why an operation cannot apply (`domain/changes.Refusal`). */
export type Refusal =
  | "same_request"
  | "same_theme"
  | "last_need"
  | "has_story"
  | "has_po_priority"
  | "is_bug"
  | "same_priority"
  /** create: a need it would hold was placed or set aside meanwhile. */
  | "not_open"
  /** delete_theme: the theme still holds requests (merge it instead). */
  | "not_empty"
  /** merge_needs: the two needs come from two feedback items. */
  | "other_feedback"
  /** split_need, add_need: a quote copies nothing of the customer's words. */
  | "not_verbatim"
  /** release: the need is in no request. */
  | "not_placed"
  | "unchanged"
  | "same_need"
  /** bug_status, bug_severity: the request is a feature. */
  | "not_bug"
  /** judge_need: the need is in a request, and the verdict asks for none (take it out first). */
  | "placed";
/** Where a need goes when it leaves a request: « Plus tard » or « Sans suite » (the PO's choice). */
export type NeedAside = "later" | "excluded";
export type NeedKind = "feature" | "bug";
export type BugStatus = "to_triage" | "to_fix" | "wont_fix";
export type Severity = "S1" | "S2" | "S3";
type NeedPart = { statement: string; quotes: string[] };
/**
 * `done` (rev 2, ADR-117 (5)): the PO made that very change on a page meanwhile, « déjà fait par vous ». `replaced`
 * (rev 2 layer 4a, ADR-113): René's own card for that need took its place, « remplacée », never applied.
 */
export type ProposalStatus = "waiting" | "applied" | "rejected" | "stale" | "done" | "replaced";
export type DecisionAction = "apply" | "edit" | "reject";
/**
 * The PO's decision on a proposal (`changes.service.Decision`): `title` with `edit` only; `choice` with `apply` only,
 * on a card that takes a need out of its request (« Plus tard » / « Sans suite », the owner's decision 4).
 */
export type Decision = { action: DecisionAction; title?: string; choice?: NeedAside };

/** A request or a theme as a change names it then: its key and its title. */
export type Named = { key: string; title: string };
/** A need a change moved: its id, the feedback it was read in (FB-382), René's words. */
/** A need as a change names it; `kind` (rev 2 layer 4a): a feature or a bug, absent from an entry logged before it was kept. */
export type NeedNamed = { id: number; feedback_key: string; statement: string; kind?: NeedKind | null };

/** One change as a line shows it; the UI words it per operation. A rename: `before` / `after` are the titles. */
export type ChangeDetail = {
  before: string;
  after: string;
  /** merge: the request removed; move, delete: the request. */
  subject: Named | null;
  /** move: the theme it left; place: the request the need left. */
  source: Named | null;
  /** merge: the request kept; move: the theme; place: the request. */
  destination: Named | null;
  need: NeedNamed | null;
  /** merge: the needs moved; delete: the needs set aside. */
  needs: number | null;
  // Rev 2 (ADR-117): `before` / `after` carry the value that changed (a need's sentence, a bug's status…).
  /** exclude, include: the feedback (FB-382); the need operations: the need's feedback. */
  feedback?: string | null;
  /** release, delete: « plus tard » or « sans suite », the PO's choice. */
  choice?: NeedAside | null;
  /** create_theme: the requests it holds; merge_theme: the requests moved. */
  requests?: number | null;
  /** bug_status, bug_severity: the PO's reason or note. */
  note?: string | null;
  /** split_need: the new need; merge_needs: the need absorbed. */
  other?: NeedNamed | null;
  // Rev 2 layer 4b (LT.2, LT.4): what the « C'est fait » lines say (`lib/organise-lines.ts`).
  /** merge: the needs the kept request holds now; merge_theme: the requests the kept theme holds now. */
  total?: number | null;
  /** create_theme: the requests it holds, by key (« REQ-34 »). */
  members?: string[] | null;
  /** reprioritize: the request's override before and after, as codes (the PO's note apart). */
  override_before?: Priority | null;
  override_after?: Priority | null;
};

/** An operation's arguments, as `POST /changes/preview` and `POST /changes` read them. */
export type OperationArgs =
  | { operation: "rename"; target: string; title: string }
  | { operation: "merge"; absorbed: number; into: number }
  | { operation: "move"; request: number; theme: number }
  | { operation: "delete"; request: number; choice?: NeedAside }
  | { operation: "place"; need: number; request: number }
  | { operation: "release"; need: number; choice: NeedAside }
  /** A new request from needs held anywhere (L2.3): the PO's kind and title; René's description absent (empty). */
  | { operation: "create"; kind: NeedKind; title: string; description: string; needs: number[]; theme?: number }
  | { operation: "exclude"; feedback: number }
  | { operation: "include"; feedback: number }
  | { operation: "create_theme"; label: string; summary?: string; requests: number[] }
  | { operation: "merge_theme"; absorbed: number; into: number }
  | { operation: "delete_theme"; theme: number }
  | { operation: "edit_need"; need: number; statement?: string; kind?: NeedKind }
  | { operation: "split_need"; need: number; parts: [NeedPart, NeedPart] }
  | { operation: "merge_needs"; absorbed: number; into: number; statement: string }
  | { operation: "add_need"; feedback: number; kind: NeedKind; statement: string; quotes: string[] }
  | { operation: "delete_need"; need: number }
  | { operation: "judge_need"; need: number; resolution: Resolution | null }
  | { operation: "bug_status"; request: number; status: BugStatus; note?: string }
  | { operation: "bug_severity"; request: number; severity: Severity | null; note?: string }
  | { operation: "reclassify"; request: number; kind: NeedKind }
  /** The PO's override of one request (TV.1): its whole override after the change (every field null clears it). */
  | { operation: "reprioritize"; request: number; override: OverrideInput };

/** What an operation would do now, computed by the API; or why it cannot (`refused`). Nothing is written. */
export type Preview = {
  operation: ChangeOperation;
  detail: ChangeDetail | null;
  refused: Refusal | null;
  reason: string | null;
};

type UndoState = { possible: boolean; refused: UndoRefusal | null };

/** What became of a request that no longer exists: merged (`into` holds its needs now) or set aside. */
export type Fate = {
  target: TargetRef;
  operation: "merge" | "delete";
  entry_id: number;
  into: TargetRef | null;
  detail: ChangeDetail;
  undo: UndoState;
};

/** One entry of the change log: who, through what, when, what changed (`before` / `after`: a rename's titles). */
export type ChangeView = {
  id: number;
  at: string;
  actor: ChangeActor;
  via: ChangeVia;
  operation: ChangeOperation;
  target: TargetRef;
  before: string;
  after: string;
  detail: ChangeDetail;
  proposal_id: number | null;
  thread_id: string | null;
  undoes_id: number | null;
  undone_by: number | null;
  undo: UndoState;
};

/** A change René proposed in the chat, as its card shows it. */
export type ProposalView = {
  id: number;
  status: ProposalStatus;
  operation: ChangeOperation;
  target: TargetRef;
  before: string;
  after: string;
  generated: string;
  /** The title applied (René's, or the PO's edit); null until applied. */
  applied: string | null;
  /** The operation's diff, as a history line shows it: the card words it per operation. */
  detail: ChangeDetail;
  /** What the proposer computed beside the diff (a new request: `CreateAnnex`); null for the other operations. */
  annex: Record<string, unknown> | null;
  entry_id: number | null;
  thread_id: string | null;
  created_at: string;
  decided_at: string | null;
  /** A card closed « remplacée » (rev 2 layer 4a): René's card that replaced it; null otherwise, or not found. */
  replaced_by?: number | null;
};

/**
 * What a new request's card shows beside its title (`api/app/analysis/guided/drafts.py`): René's description, the
 * needs it would hold (René's words of each), whether code completed it after the model failed twice, who wrote it.
 */
export type CreateAnnex = {
  description: string;
  needs: NeedNamed[];
  recovered: boolean;
  generated_by: GeneratedBy | null;
};

/** A `create` proposal's annex; null for any other proposal. */
export function createAnnex(view: ProposalView): CreateAnnex | null {
  return view.operation === "create" && view.annex ? (view.annex as CreateAnnex) : null;
}

/** The columns' lengths (`request.po_title`, `theme.po_label`). */
export const MAX_TITLE: Record<TargetType, number> = {
  request: 300,
  theme: 200,
};
const PREFIX: Record<TargetType, string> = { request: "REQ", theme: "TH" };

export function targetKey(type: TargetType, id: number): string {
  return `${PREFIX[type]}-${id}`;
}

/** A new title as the API stores it: trimmed, its runs of blanks collapsed. */
export function cleanTitle(text: string): string {
  return text.split(/\s+/).filter(Boolean).join(" ");
}

export type TitleProblem = "empty" | "too_long" | "unchanged";

/** What the API would refuse (422), checked before sending: empty, too long, or what is shown now. */
export function titleProblem(
  text: string,
  type: TargetType,
  shown: string,
): TitleProblem | null {
  const title = cleanTitle(text);
  if (!title) return "empty";
  if (title.length > MAX_TITLE[type]) return "too_long";
  if (title === shown) return "unchanged";
  return null;
}

// Every screen that shows a request's title or a theme's label (first element of its query key).
const TITLE_KEYS = new Set([
  "request",
  "requests",
  "theme",
  "themes",
  "plan",
  "plan-preview",
  "triage",
  "insights-summary",
  "feedback",
  "feedback-list",
  "backlog",
  "home-since",
  "overview",
  "stories",
  "changes",
  "proposal",
]);

export function invalidateTitles(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({
    predicate: (q) => TITLE_KEYS.has(String(q.queryKey[0])),
  });
}

// Besides the titles, what an operation changes: a request's evidence, what became of a request, where Flux's rows
// show each need (placed, « plus tard », « sans suite »: the need chips), and a bug's triage (its severity, its
// status, its kind: the bug lane and the bug sheet's facts).
const ANALYSIS_KEYS = new Set([
  ...TITLE_KEYS,
  "request-evidence",
  "fate",
  "change-preview",
  "feed",
  "feed-counts",
  "triage",
  "bug-sheet",
]);

/** A merge, a move, « Pas une demande », a placement or their undo: every screen of the analysis goes stale. */
export function invalidateAnalysis(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({
    predicate: (q) => ANALYSIS_KEYS.has(String(q.queryKey[0])),
  });
}

// A priority change moves requests in the plan; the chat's focus cards carry titles and ranks too.
const PLAN_KEYS = ["ranking", "plan", "priorities", "assistant-focus"];
// A story drafted in the chat: the stories screens, its request (its story list, its effort), the plan.
const STORY_KEYS = new Set(["stories", "story", "request", "requests", "home-since", "overview", ...PLAN_KEYS]);
const RENAME_KEYS = new Set([...TITLE_KEYS, ...PLAN_KEYS]);
const OPERATION_KEYS = new Set([...ANALYSIS_KEYS, ...PLAN_KEYS]);

/** What a write in the chat touched: a drafted story, a decided proposal of one operation, or one not known yet. */
export type WriteKind = "story" | ChangeOperation | "proposal";

/**
 * After a write from the chat (René v2.3): a story drafted, a proposal applied with its card or with a typed « oui »
 * (`decide_proposal`, whose operation the event does not say: `proposal`, every analysis screen). The screens that
 * show the touched objects go stale, so the page behind René's window shows the change without a reload.
 */
export function invalidateAfterWrite(queryClient: QueryClient, kind: WriteKind): Promise<void> {
  const keys = kind === "story" ? STORY_KEYS : kind === "rename" ? RENAME_KEYS : OPERATION_KEYS;
  return queryClient.invalidateQueries({ predicate: (q) => keys.has(String(q.queryKey[0])) });
}

export const historyKey = (target: string) => ["changes", target] as const;

/** A target's change log, newest first. */
export function useHistory(target: string) {
  return useQuery({
    queryKey: historyKey(target),
    queryFn: () => api.changes(target),
  });
}

/**
 * Several targets' logs as one, newest first (a feedback's and its needs': R5): each its own query, so an edit that
 * marks one stale refreshes it. `error`: the first that failed.
 */
export function useHistories(targets: readonly string[]) {
  return useQueries({
    queries: targets.map((target) => ({ queryKey: historyKey(target), queryFn: () => api.changes(target) })),
    combine: (results) => ({
      isPending: results.some((r) => r.isPending),
      error: results.find((r) => r.error)?.error ?? null,
      data: mergeEntries(results.map((r) => r.data ?? [])),
    }),
  });
}

/** The PO renames on the page (actor `po`, via `screen`). */
export function useRename(type: TargetType, id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (title: string) => api.rename(type, id, title),
    onSuccess: (view: ChangeView) => {
      rememberChange(view); // before the refetch: the title that changes finds its change (lib/live-changes.ts)
      return invalidateTitles(queryClient);
    },
  });
}

/** « Annuler » on an entry (a merge undone brings a request back: the whole analysis goes stale). */
export function useUndo(via: ChangeVia = "screen") {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: number) => api.undoChange(entryId, via),
    onSuccess: (view: ChangeView) => {
      rememberChange(view);
      return invalidateAnalysis(queryClient);
    },
  });
}

/** What the operation would do now, or why it cannot; `args` null: nothing chosen yet. Never cached. */
export function usePreview(args: OperationArgs | null) {
  return useQuery({
    queryKey: ["change-preview", args],
    queryFn: () => api.previewChange(args as OperationArgs),
    enabled: args !== null,
    staleTime: 0,
    gcTime: 0,
    retry: false,
  });
}

/** The PO confirms the operation she previewed (actor `po`, via `screen`). 409: it no longer applies. */
export function useApply() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (args: OperationArgs | { args: OperationArgs; threadId: string }) =>
      "args" in args ? api.applyChange(args.args, args.threadId) : api.applyChange(args),
    onSuccess: (view: ChangeView) => {
      rememberChange(view);
      return invalidateAnalysis(queryClient);
    },
  });
}

/** What became of a request that no longer exists; 404 (an error here): the log says nothing of it. */
export function useFate(target: string, enabled: boolean) {
  return useQuery({
    queryKey: ["fate", target],
    queryFn: () => api.changeFate(target),
    enabled,
    retry: false,
  });
}

/** One proposal, for its chat card. */
export function useProposal(id: number) {
  return useQuery({
    queryKey: ["proposal", id],
    queryFn: () => api.proposal(id),
    retry: false,
  });
}
