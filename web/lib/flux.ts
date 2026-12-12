/**
 * The Flux page's endpoints (T7.6), as copilot-api answers them: `GET /feed` (app/screens/feed.py),
 * `GET /backlog` (app/backlog/routes.py) and `GET /system/links` (app/platform/system.py, TU.10). Kept apart from lib/api.ts
 * and lib/product.ts so the page stays one self-contained addition; `request` is the shared client.
 */
import { request } from "./api";
import type { Channel, FeedbackKind, RequestKind, Segment, SentimentView } from "./product";

// ── GET /feed ───────────────────────────────────────────────────────────────────────────────────────

/** Why a feedback leads to a work item (app/backlog/links.py); `bug`: its bug's sheet René sent (ADR-123). */
export type Via = "request" | "story" | "bug" | "comment" | "intake";

export type BacklogRef = {
  id: string;
  /** CAD-12; null when Plane could not be read and nothing stored it. */
  ref: string | null;
  title: string | null;
  via: Via[];
};

/** What René read in the feedback at extraction, as stored: AI-produced. */
export type Reading = {
  analysed: boolean;
  kind: FeedbackKind | null;
  /** Every kind it counts under: its own, then its open needs' (the kind filter matches any). */
  kinds: FeedbackKind[];
  /** Open needs of both kinds: a feature asked and a defect reported at once. */
  mixed: boolean;
  urgency: number | null;
  sentiment: SentimentView | null;
  /** Empty for a flagged feedback: its needs were kept out of naming and scoring. */
  needs: string[];
  key_quote: string | null;
  suspicious_instruction: boolean;
};

export type FeedItem = {
  id: number;
  channel: Channel;
  received_at: string;
  /** The customer company, never a person. */
  account: { id: string; name: string; segment: Segment } | null;
  internal_author: boolean;
  /** Customer text: shown as plain text, never as HTML or Markdown. */
  excerpt: string;
  reading: Reading;
  themes: { id: number; label: string }[];
  /** Analysis v2: one feedback can back several requests (a bug need and a feature need). Empty: none yet. */
  requests: { id: number; title: string; kind: RequestKind }[];
  backlog_refs: BacklogRef[];
  /** Where it stands in the analysis, by code (`analysis/guided/states.py`). */
  status: FeedbackStatus;
  /** Another person's analysis session holds it now; never the reader themself. */
  claimed_by: string | null;
};

/** `new`: never read, or a need undecided; `partial`: a need « plus tard »; `excluded`: « hors analyse ». */
export type FeedbackStatus = "new" | "partial" | "analysed" | "excluded";

export type FeedPage = {
  items: FeedItem[];
  next_cursor: string | null;
  total: number;
  /** "unavailable": Plane did not answer, links through comments and intake tickets are missing. */
  backlog: "ok" | "unavailable";
};

export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export type FeedFilters = {
  q: string;
  channels: Channel[];
  kind: FeedbackKind | null;
  days: Period | null;
  /** A Plane work item: only the feedback behind it. */
  backlogItem: { id: string; ref: string } | null;
};

export const NO_FILTERS: FeedFilters = { q: "", channels: [], kind: null, days: null, backlogItem: null };

export const FEED_PAGE_SIZE = 30;

function feedQuery(filters: FeedFilters, cursor: string | null): string {
  const params = new URLSearchParams({ limit: String(FEED_PAGE_SIZE) });
  const q = filters.q.trim();
  if (q) params.set("q", q);
  filters.channels.forEach((c) => params.append("channel", c));
  if (filters.kind) params.set("kind", filters.kind);
  if (filters.days) params.set("days", String(filters.days));
  if (filters.backlogItem) params.set("backlog_item", filters.backlogItem.id);
  if (cursor) params.set("cursor", cursor);
  return params.toString();
}

// ── GET /backlog ────────────────────────────────────────────────────────────────────────────────────

/** The backlog check's judgement of a work item against a request (prompts/match_to_backlog.md v2). */
export type MatchRelation = "meme_besoin" | "couvre" | "partiel" | "voisin" | "different";
export type StateGroup = "backlog" | "unstarted" | "started" | "completed" | "cancelled";

export type RequestOnItem = {
  id: number;
  title: string;
  kind: RequestKind;
  matched: boolean;
  verdict: MatchRelation | null;
  story_id: number | null;
  /** Its bug's sheet sent as this item (ADR-123); absent from an older API. */
  sheet_id?: number | null;
};

export type BacklogItem = {
  id: string;
  ref: string;
  sequence_id: number;
  /** Written in Plane by anyone with access: shown as plain text. */
  title: string;
  state: { name: string; group: StateGroup | "" };
  by_rene: boolean;
  story_id: number | null;
  requests: RequestOnItem[];
  feedback_count: number;
  url: string;
};

export type BacklogView = { project: string; items: BacklogItem[] };

/** `/backlog` answered 503: Plane is down (`unreachable`) or the project is missing (`no_project`). */
export class PlaneUnavailableError extends Error {
  constructor(
    readonly reason: "unreachable" | "no_project",
    message: string,
  ) {
    super(message);
    this.name = "PlaneUnavailableError";
  }
}

type BacklogError = { reason: "unreachable" | "no_project"; detail: string };

// ── GET /system/links ───────────────────────────────────────────────────────────────────────────────

/** The tools Flux opens in a new tab, on their public hosts (app/core/links.py); null: not set, no button. */
export type ToolLinks = { mailpit: string | null; plane: string | null };

export const flux = {
  /** Mailpit's inbox (the customers' e-mails) and Plane's workspace (the backlog), from the API's settings. */
  toolLinks: () => request<ToolLinks>("/system/links"),
  /** One page of the feed, newest first; `cursor` is the previous page's `next_cursor`. */
  feed: (filters: FeedFilters, cursor: string | null) => request<FeedPage>(`/feed?${feedQuery(filters, cursor)}`),
  /** The Plane project's work items, most backed first; `refresh` reads Plane again instead of the cache. */
  backlog: async (refresh = false): Promise<BacklogView> => {
    const body = await request<BacklogView | BacklogError>(refresh ? "/backlog?refresh=true" : "/backlog", {
      dataStatuses: [503],
    });
    if ("reason" in body) throw new PlaneUnavailableError(body.reason, body.detail);
    return body;
  },
};
