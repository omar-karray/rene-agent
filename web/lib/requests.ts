/**
 * The Demandes catalogue's filters and sorts, pure: every request of `GET /requests`, both kinds, as the API
 * counted them. Code orders them, never a model (hard rule 1).
 */
import type { CustomerRequest, RequestKind } from "./product";

export const KIND_FILTERS = ["all", "feature", "bug"] as const;
export type KindFilter = (typeof KIND_FILTERS)[number];

/** `?kind=` → the filter; anything else is « all ». */
export function kindFilterOf(value: string | null): KindFilter {
  return value === "feature" || value === "bug" ? value : "all";
}

/** Lower case, accents dropped: « Écran » matches « ecran ». */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

/**
 * The catalogue's default order: the most accounts behind a request first, then the most evidence, then the oldest
 * id, so two loads of the same data always list it the same way.
 */
export function byReach(a: CustomerRequest, b: CustomerRequest): number {
  return b.accounts - a.accounts || b.evidence_count - a.evidence_count || a.id - b.id;
}

/** The catalogue's filters beyond the kind and the search (Demandes). « all » everywhere: no filter. */
export type ThemeFilter = "all" | "none" | number; // « none »: no theme (« signal isolé »)
export const BACKLOG_FILTERS = ["all", "in", "out"] as const;
export type BacklogFilter = (typeof BACKLOG_FILTERS)[number];
export const STORY_FILTERS = ["all", "with", "without", "review"] as const;
export type StoryFilter = (typeof STORY_FILTERS)[number];
export const SEVERITY_FILTERS = ["all", "S1", "S2", "S3", "untriaged"] as const;
export type SeverityFilter = (typeof SEVERITY_FILTERS)[number];

export type RequestFilters = {
  kind: KindFilter;
  query: string;
  theme: ThemeFilter;
  backlog: BacklogFilter;
  stories: StoryFilter;
  /** Bugs only: their severity from the triage; a feature never passes a severity other than « all ». */
  severity: SeverityFilter;
};

export const NO_REQUEST_FILTERS: RequestFilters = {
  kind: "all",
  query: "",
  theme: "all",
  backlog: "all",
  stories: "all",
  severity: "all",
};

/** Whether any filter other than the kind is set (the kind has its own tabs). */
export function narrowed(filters: RequestFilters): boolean {
  return (
    filters.query.trim() !== "" ||
    filters.theme !== "all" ||
    filters.backlog !== "all" ||
    filters.stories !== "all" ||
    filters.severity !== "all"
  );
}

/** The columns a PO can sort on; the default is « Comptes », largest first (the order of `byReach`). */
export const SORT_KEYS = ["title", "accounts", "evidence", "rank"] as const;
export type SortKey = (typeof SORT_KEYS)[number];
export type SortDir = "asc" | "desc";
export type RequestSort = { key: SortKey; dir: SortDir };
export const DEFAULT_SORT: RequestSort = { key: "accounts", dir: "desc" };

/** A column's first direction: titles A → Z and ranks n° 1 first; counts the largest first. */
export function firstDir(key: SortKey): SortDir {
  return key === "title" || key === "rank" ? "asc" : "desc";
}

/** What the filters and the sort read about a request beyond its own row, each from the endpoint that owns it. */
export type RequestFacts = {
  themeLabel: (themeId: number) => string | undefined;
  /** Its stories' states: whether it has any, any waiting for the PO, any pushed to Plane. */
  stories: (requestId: number) => { count: number; waiting: boolean; pushed: boolean };
  severity: (requestId: number) => "S1" | "S2" | "S3" | undefined;
  rank: (requestId: number) => number | undefined;
};

function passes(r: CustomerRequest, f: RequestFilters, facts: RequestFacts, words: readonly string[]): boolean {
  if (f.kind !== "all" && r.kind !== f.kind) return false;
  if (f.theme === "none" ? r.theme_id !== null : f.theme !== "all" && r.theme_id !== f.theme) return false;
  const stories = facts.stories(r.id);
  if (f.backlog !== "all" && (r.matched_ref !== null || stories.pushed) !== (f.backlog === "in")) return false;
  if (f.stories === "with" && stories.count === 0) return false;
  if (f.stories === "without" && stories.count > 0) return false;
  if (f.stories === "review" && !stories.waiting) return false;
  if (f.severity !== "all") {
    if (r.kind !== "bug") return false;
    const severity = facts.severity(r.id);
    if (f.severity === "untriaged" ? severity !== undefined : severity !== f.severity) return false;
  }
  if (words.length === 0) return true;
  const text = fold(`${r.title} ${r.theme_id === null ? "" : (facts.themeLabel(r.theme_id) ?? "")}`);
  return words.every((w) => text.includes(w));
}

/** The comparator of a sort. Unranked requests (bugs, a request the ranking has not seen) stay last either way. */
function comparator(sort: RequestSort, facts: RequestFacts): (a: CustomerRequest, b: CustomerRequest) => number {
  const sign = sort.dir === "asc" ? 1 : -1;
  switch (sort.key) {
    case "title":
      return (a, b) => sign * fold(a.title).localeCompare(fold(b.title), "fr") || a.id - b.id;
    case "accounts":
      return (a, b) => sign * (a.accounts - b.accounts || a.evidence_count - b.evidence_count) || a.id - b.id;
    case "evidence":
      return (a, b) => sign * (a.evidence_count - b.evidence_count || a.accounts - b.accounts) || a.id - b.id;
    case "rank":
      return (a, b) => {
        const ra = facts.rank(a.id);
        const rb = facts.rank(b.id);
        if (ra === undefined || rb === undefined)
          return (ra === undefined ? 1 : 0) - (rb === undefined ? 1 : 0) || byReach(a, b);
        return sign * (ra - rb) || a.id - b.id;
      };
  }
}

/** The requests that pass every filter (the search: every word in the title or the theme's name), in the sort. */
export function selectRequests(
  requests: readonly CustomerRequest[],
  filters: RequestFilters,
  sort: RequestSort,
  facts: RequestFacts,
): CustomerRequest[] {
  const words = fold(filters.query).split(/\s+/).filter(Boolean);
  return requests.filter((r) => passes(r, filters, facts, words)).sort(comparator(sort, facts));
}

/** How many requests of each kind (the filter's counts). */
export function countByKind(requests: readonly CustomerRequest[]): Record<KindFilter, number> {
  const of = (kind: RequestKind) => requests.filter((f) => f.kind === kind).length;
  return { all: requests.length, feature: of("feature"), bug: of("bug") };
}
