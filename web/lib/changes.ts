/**
 * The PO's changes to the analysis (René v2 P3, ADR-063, `api/app/changes_routes.py`): her own title for a request
 * or a theme, René's proposals in the chat, the change log and its undo.
 *
 * Keys: `["changes", target]` (a target's history), `["proposal", id]` (a chat card). A rename, a decision or an
 * undo changes a title every screen shows: `invalidateTitles` marks those screens' queries stale.
 */
import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { api } from "./api";

export type TargetType = "request" | "theme";
/** A request or a theme as a change names it: its typed key (REQ-34, TH-12). */
export type TargetRef = { key: string; type: TargetType; id: number };
export type ChangeActor = "po" | "rene" | "pipeline";
export type ChangeVia = "chat" | "screen" | "run";
export type ChangeOperation = "rename" | "merge" | "move" | "delete" | "place" | "reanalyse";
export type UndoRefusal = "not_undoable" | "already_undone" | "target_gone" | "changed_since";
export type ProposalStatus = "waiting" | "applied" | "rejected" | "stale";
export type DecisionAction = "apply" | "edit" | "reject";

/** One entry of the change log: who, through what, when, the title shown before and after. */
export type ChangeView = {
  id: number;
  at: string;
  actor: ChangeActor;
  via: ChangeVia;
  operation: ChangeOperation;
  target: TargetRef;
  before: string;
  after: string;
  proposal_id: number | null;
  thread_id: string | null;
  undoes_id: number | null;
  undone_by: number | null;
  undo: { possible: boolean; refused: UndoRefusal | null };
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
  entry_id: number | null;
  thread_id: string | null;
  created_at: string;
  decided_at: string | null;
};

/** The columns' lengths (`request.po_title`, `theme.po_label`). */
export const MAX_TITLE: Record<TargetType, number> = { request: 300, theme: 200 };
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
export function titleProblem(text: string, type: TargetType, shown: string): TitleProblem | null {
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
  "ranking",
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
  return queryClient.invalidateQueries({ predicate: (q) => TITLE_KEYS.has(String(q.queryKey[0])) });
}

export const historyKey = (target: string) => ["changes", target] as const;

/** A target's change log, newest first. */
export function useHistory(target: string) {
  return useQuery({ queryKey: historyKey(target), queryFn: () => api.changes(target) });
}

/** The PO renames on the page (actor `po`, via `screen`). */
export function useRename(type: TargetType, id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (title: string) => api.rename(type, id, title),
    onSuccess: () => invalidateTitles(queryClient),
  });
}

/** « Annuler » on an entry. */
export function useUndo(via: ChangeVia = "screen") {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entryId: number) => api.undoChange(entryId, via),
    onSuccess: () => invalidateTitles(queryClient),
  });
}

/** One proposal, for its chat card. */
export function useProposal(id: number) {
  return useQuery({ queryKey: ["proposal", id], queryFn: () => api.proposal(id), retry: false });
}
