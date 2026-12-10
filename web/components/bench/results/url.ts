/**
 * The page's state in its URL, so a selection can be linked and the Sessions table can send one: `?sessions=7,9`
 * (the sessions read; none: the default pass) and `?a=7&b=9` (two runs compared). Read and written here only.
 */
import { parseSessionIds } from "./pass";
import { parseSide, type Sides } from "./versus";

export type ResultsUrl = { given: number[] | null; sides: Sides | null };

type Params = { get(name: string): string | null };

/** What the URL asks; a malformed value reads as absent (the default pass, no comparison of runs). */
export function readUrl(params: Params): ResultsUrl {
  const ids = parseSessionIds(params.get("sessions"));
  const a = parseSide(params.get("a"));
  const b = parseSide(params.get("b"));
  return { given: ids?.length ? ids : null, sides: a !== null && b !== null ? { a, b } : null };
}

/** The query string for a state: « ?sessions=7,9&a=7&b=9 », « » for the default pass alone. */
export function urlQuery({ given, sides }: ResultsUrl): string {
  const params = new URLSearchParams();
  if (given?.length) params.set("sessions", given.join(","));
  if (sides) {
    params.set("a", String(sides.a));
    params.set("b", String(sides.b));
  }
  const text = params.toString().replace(/%2C/g, ",");
  return text ? `?${text}` : "";
}
