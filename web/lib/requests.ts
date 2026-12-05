/**
 * The Demandes catalogue's filter and order (TU.7), pure: every request of `GET /requests`, both kinds, as the API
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

/**
 * The requests of a kind whose title, or its theme's name (`themeLabel`), holds every word of `query`, in the
 * default order.
 */
export function filterRequests(
  requests: readonly CustomerRequest[],
  kind: KindFilter,
  query: string,
  themeLabel: (themeId: number) => string | undefined,
): CustomerRequest[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  return requests
    .filter((f) => kind === "all" || f.kind === kind)
    .filter((f) => {
      if (words.length === 0) return true;
      const text = fold(`${f.title} ${f.theme_id === null ? "" : (themeLabel(f.theme_id) ?? "")}`);
      return words.every((w) => text.includes(w));
    })
    .sort(byReach);
}

/** How many requests of each kind (the filter's counts). */
export function countByKind(requests: readonly CustomerRequest[]): Record<KindFilter, number> {
  const of = (kind: RequestKind) => requests.filter((f) => f.kind === kind).length;
  return { all: requests.length, feature: of("feature"), bug: of("bug") };
}
