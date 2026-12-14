/**
 * The Flux page's endpoints (T7.6), as copilot-api answers them: `GET /feed`, `GET /feed/counts` (app/screens/feed.py),
 * `PUT /feed/seen` (app/screens/seen.py), `GET /backlog` (app/backlog/routes.py) and `GET /system/links`
 * (app/platform/system.py, TU.10). Kept apart from lib/api.ts and lib/product.ts so the page stays one self-contained
 * addition; `request` is the shared client. The inbox's pure rules are in lib/flux-inbox.ts.
 */
import { ApiError, request } from "./api";
import type { AnalysisState, FeedView, KindFilter } from "./flux-inbox";
import type { Channel, RequestKind, Resolution, Segment, SentimentView } from "./product";
import type { FeedbackKind } from "./product";
import type { WrittenBy } from "./written-by";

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

/** A request as a row links it: its id, its title as shown (the PO's if theirs), its kind. */
export type RequestLink = { id: number; title: string; kind: RequestKind };

/**
 * A need's state, by code (`analysis/guided/states.py`'s `need_status`): `placed` in a request, `later` (« plus tard »),
 * `excluded` (« sans suite »), else `open`.
 */
export type NeedStatus = "open" | "placed" | "later" | "excluded";

/** One need of a row and where it stands (`FeedNeed`): which need went where. */
export type FeedNeed = {
  /** Its place in the reading, from 0: the panel's need cards carry it too. */
  position: number;
  /** René's sentence (AI-written), or the PO's when they corrected it. */
  statement: string;
  /** Who wrote it (lib/written-by.ts); null: the analysis's own. */
  statement_by?: WrittenBy | null;
  state: NeedStatus;
  /** Grounding's verdict; `exists` or `shipped`: the documentation answers it, it waits on no one. */
  resolution: Resolution | null;
  /** The request it is in: set exactly when `state` is `placed`. */
  request: RequestLink | null;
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
  /** In reading order. Empty for a flagged feedback (its needs were kept out of naming and scoring), and for a
   * reading from before analysis v2. */
  needs: FeedNeed[];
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
  /** Analysis v2: one feedback can back several requests (a bug need and a feature need). Empty: none yet. Each
   * placed need names its own (`reading.needs`). */
  requests: RequestLink[];
  backlog_refs: BacklogRef[];
  /** Where it stands in the analysis, by code (`analysis/guided/states.py`). */
  status: FeedbackStatus;
  /** Another person's analysis session holds it now; never the reader themself. */
  claimed_by: string | null;
  /** The acting person opened it (the « ouvert » mark): absent from an older API, read as not opened. */
  seen?: boolean;
};

/** `new`: never read, or a need undecided; `partial`: a need « plus tard »; `excluded`: « hors analyse ». */
export type FeedbackStatus = "new" | "partial" | "analysed" | "excluded";

export type FeedPage = {
  items: FeedItem[];
  next_cursor: string | null;
  total: number;
  /** "unavailable": Plane did not answer, links through comments and intake tickets are missing. */
  backlog: "ok" | "unavailable";
  /** The demo clock (`DEMO_NOW`): what the rows' relative times count from. Absent from an older API. */
  now?: string;
};

/** `GET /feed/counts`: each view and each value of the « Filtres » menu, under the filters (the view left out). */
export type FeedCounts = {
  views: Record<FeedView, number>;
  facets: {
    channel: Record<Channel, number>;
    kind: Record<KindFilter, number>;
    segment: Record<Segment, number>;
    analysis: Record<AnalysisState, number>;
    linked: { true: number; false: number };
    in_plane: { true: number; false: number };
    s1: number;
  };
};

export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export type FeedFilters = {
  /** The quick view (« À lire », « Tous »…): its own condition, combined with the rest. */
  view: FeedView;
  q: string;
  channels: Channel[];
  /** Any of them (a feedback counts under every kind it carries; « mixed »: both kinds at once). */
  kinds: KindFilter[];
  /** René's state, any of them. */
  analysis: AnalysisState[];
  segments: Segment[];
  days: Period | null;
  /** Backs a request (true) or none (false); null: either. */
  linked: boolean | null;
  /** Leads to a work item in Plane (true) or not (false); null: either. */
  inPlane: boolean | null;
  /** Behind a bug request code triages S1. */
  s1: boolean;
  /** A Plane work item: only the feedback behind it. */
  backlogItem: { id: string; ref: string } | null;
};

export const NO_FILTERS: FeedFilters = {
  view: "all",
  q: "",
  channels: [],
  kinds: [],
  analysis: [],
  segments: [],
  days: null,
  linked: null,
  inPlane: null,
  s1: false,
  backlogItem: null,
};

export const FEED_PAGE_SIZE = 30;

/** The filters as the query string both `/feed` and `/feed/counts` read (the view: `/feed` only). */
function filterParams(filters: FeedFilters, params: URLSearchParams): URLSearchParams {
  const q = filters.q.trim();
  if (q) params.set("q", q);
  filters.channels.forEach((c) => params.append("channel", c));
  filters.kinds.forEach((k) => params.append("kind", k));
  filters.analysis.forEach((s) => params.append("analysis", s));
  filters.segments.forEach((s) => params.append("segment", s));
  if (filters.days) params.set("days", String(filters.days));
  if (filters.linked !== null) params.set("linked", String(filters.linked));
  if (filters.inPlane !== null) params.set("in_plane", String(filters.inPlane));
  if (filters.s1) params.set("s1", "true");
  if (filters.backlogItem) params.set("backlog_item", filters.backlogItem.id);
  return params;
}

function feedQuery(filters: FeedFilters, cursor: string | null): string {
  const params = filterParams(filters, new URLSearchParams({ limit: String(FEED_PAGE_SIZE) }));
  if (filters.view !== "all") params.set("view", filters.view);
  if (cursor) params.set("cursor", cursor);
  return params.toString();
}

/** The counts' key: the filters without the view (one call per filter change, not per view). */
export function countsKey(filters: FeedFilters): Partial<FeedFilters> {
  const key: Partial<FeedFilters> = { ...filters };
  delete key.view;
  return key;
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
  /** Each view and each value of the « Filtres » menu, counted under the filters (the view left out). */
  counts: (filters: FeedFilters) => request<FeedCounts>(`/feed/counts?${filterParams(filters, new URLSearchParams())}`),
  /** Marks feedback opened (`seen`) or not for the person acting (« Marquer comme non lu »); 100 ids at most. */
  markSeen: async (ids: number[], seen: boolean): Promise<void> => {
    const response = await fetch("/api/feed/seen", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids, seen }),
      cache: "no-store",
    });
    if (!response.ok) throw new ApiError(response.status, `HTTP ${response.status}`);
  },
  /** The Plane project's work items, most backed first; `refresh` reads Plane again instead of the cache. */
  backlog: async (refresh = false): Promise<BacklogView> => {
    const body = await request<BacklogView | BacklogError>(refresh ? "/backlog?refresh=true" : "/backlog", {
      dataStatuses: [503],
    });
    if ("reason" in body) throw new PlaneUnavailableError(body.reason, body.detail);
    return body;
  },
};
