/**
 * The bench's words (ADR-120): every string its pages show, in English (the console is English only, ADR-025). The
 * product's dictionaries (`lib/i18n/`) are French and English for René's app; the console had none, so the bench
 * keeps its own, one section per page (`words/`), read as `BENCH.sessions.title`. A string that needs a value is a
 * function of it, so the wording stays here and the components only pass the value.
 */
import { common } from "./words/common";
import { results } from "./words/results";
import { session } from "./words/session";
import { sessions } from "./words/sessions";
import { sets } from "./words/sets";

export const BENCH = { common, sets, sessions, session, results } as const;
export type BenchWords = typeof BENCH;
