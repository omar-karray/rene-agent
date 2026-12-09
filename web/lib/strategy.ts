/**
 * The strategy lenses as the canon defines them (`GET /strategy`, app/prioritization/strategy.py, TT.5): their segment
 * weights, the only thing a lens changes in the ranking, and the key results they serve. Names and KR texts are the
 * canon's own (French).
 */
import { request } from "./api";
import type { Segment } from "./product";

export type KeyResult = { id: string; text: string };
export type Okr = { id: string; objective: string; key_results: KeyResult[] };
export type Lens = { id: string; name: string; segment_weights: Record<Segment, number>; okrs: Okr[] };
export type Strategy = { lenses: Lens[]; okrs: Okr[]; wiki_url: string };

export const strategyApi = {
  get: () => request<Strategy>("/strategy"),
};
