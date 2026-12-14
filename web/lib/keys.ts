/**
 * Typed keys (René v2 P0, ADR-060): one name per object, the same for the PO, René and the links. The twin of
 * `api/app/domain/keys.py`: FB-382 (feedback), REQ-34 (request), TH-12 (theme), US-5 (story), CAD-17 (a backlog item
 * in Plane: its project's identifier), ACC-05 (account), RUN-281 (run). The same prefixes in French and English.
 * Written in upper case with a hyphen; read in any case, with a hyphen, a space or nothing between (« fb382 »).
 *
 * A key is what every chip and number of the product shows: never a bare « #34 », which named a request on screen
 * while René read it as a feedback.
 */

export type KeyType = "feedback" | "request" | "theme" | "story" | "backlog" | "account" | "run";
export const KEY_TYPES = ["feedback", "request", "theme", "story", "backlog", "account", "run"] as const satisfies readonly KeyType[];
export type Key = { type: KeyType; id: number };

/** The Plane project René reads (api: `keys.PLANE_PROJECT`). A backlog chip shows Plane's own reference when it has one. */
export const PLANE_PROJECT = "CAD";
const PREFIXES: Readonly<Record<Exclude<KeyType, "backlog">, string>> = {
  feedback: "FB",
  request: "REQ",
  theme: "TH",
  story: "US",
  account: "ACC",
  run: "RUN",
};
const PADDING: Partial<Record<KeyType, number>> = { account: 2 }; // ACC-05

export function keyPrefix(type: KeyType): string {
  return type === "backlog" ? PLANE_PROJECT : PREFIXES[type];
}

/** `("request", 34)` → « REQ-34 ». */
export function formatKey(type: KeyType, id: number): string {
  return `${keyPrefix(type)}-${String(id).padStart(PADDING[type] ?? 1, "0")}`;
}

/** An object being written, before it has its number: « REQ-… », « TH-… », « US-… ». */
export function draftKey(type: KeyType): string {
  return `${keyPrefix(type)}-…`;
}

const BY_PREFIX: Readonly<Record<string, KeyType>> = Object.fromEntries(KEY_TYPES.map((t) => [keyPrefix(t), t]));
const KEY = new RegExp(`^(${Object.keys(BY_PREFIX).join("|")})[-\\s]?(\\d{1,9})$`, "i");

/** One whole key (« REQ-34 », « fb382 ») → the key; anything else → null. */
export function parseKey(text: string | undefined): Key | null {
  const match = KEY.exec((text ?? "").trim());
  return match ? { type: BY_PREFIX[match[1].toUpperCase()], id: Number(match[2]) } : null;
}
