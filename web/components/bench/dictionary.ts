/**
 * The bench's words (ADR-120): every string its pages show, in English (the console is English only, ADR-025). The
 * product's dictionaries (`lib/i18n/`) are French and English for René's app; the console had none, so the bench
 * keeps its own, one section per page (`words/`), read as `BENCH.workbench.page.title`. A string that needs a value is a
 * function of it, so the wording stays here and the components only pass the value.
 */
import { common } from "./words/common";
import { grading } from "./words/grading";
import { results } from "./words/results";
import { sets } from "./words/sets";
import { workbench } from "./words/workbench";

export const BENCH = { common, sets, results, workbench, grading } as const;
export type BenchWords = typeof BENCH;
