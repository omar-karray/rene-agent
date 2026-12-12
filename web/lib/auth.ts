/**
 * René's sign-in, as the browser speaks to it (ADR-122): `POST /api/auth/sign-in`, `POST /api/auth/sign-out`, and
 * what a 401 from any API call means (the session ended: René's sign-in in its « expired » view, with the way back).
 *
 * Pure functions with the network and the address bar passed in (no React, no path aliases at run time), checked by
 * `auth.test.ts`. The API words nothing: it answers codes (`invalid`, `locked`, `throttled`, `gate_off`, `origin`),
 * and the screen words them from the dictionaries. The browser sends `Origin` on a POST by itself; the API checks it.
 */
import type { Credentials, SignInResult } from "../components/kit/auth/states";

/** The sign-in's address; `?state=` opens a view, `?rd=` is the way back (the kit reads that name). */
export const SIGN_IN_PATH = "/connexion";
/** Where a sign-out lands: René's sign-in in its « signed out » view. */
export const SIGNED_OUT_HREF = `${SIGN_IN_PATH}?state=signed-out`;

export type Post = (url: string, init: RequestInit) => Promise<Pick<Response, "status" | "json">>;

/** The sign-in's answer for the screen: the kit's result, and where the API says to go when it let the person in. */
export type SignInAnswer = { result: SignInResult; redirect: string };

type Json = Record<string, unknown>;
const isObject = (value: unknown): value is Json => typeof value === "object" && value !== null && !Array.isArray(value);

/**
 * One try. `returnTo` is the `?rd=` the gate gave, as it came: the API keeps it only when it names one of our own
 * addresses, else sends home. In: 200, or 409 when the stack runs without the sign-in (`AUTH_GATE=off`, home).
 * Refused: 401 wrong credentials; 429 the account is locked or the address throttled (one word on the screen,
 * « too many tries »). Any other answer (the API down, an Origin refused) is a refusal too: the form stays usable.
 */
export async function signIn(
  { username, password, returnTo }: Credentials,
  post: Post,
  remember = false,
): Promise<SignInAnswer> {
  const response = await post("/api/auth/sign-in", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, remember, returnTo }),
    credentials: "same-origin",
    cache: "no-store",
  });
  const body: unknown = await response.json().catch(() => undefined);
  if (response.status === 200) {
    const redirect = isObject(body) && typeof body.redirect === "string" ? body.redirect : "/";
    return { result: { ok: true }, redirect };
  }
  if (response.status === 409) return { result: { ok: true }, redirect: "/" };
  return { result: { ok: false, reason: response.status === 429 ? "locked" : "invalid" }, redirect: "/" };
}

/**
 * « Se déconnecter »: ends the session on the API (its row and its cookie), then René's sign-in in its signed-out
 * view, whatever the answer (a session already gone is signed out too). `go` is a full page load: nothing of the
 * person stays in the page's memory.
 */
export async function signOut(post: Post, go: (href: string) => void): Promise<void> {
  try {
    await post("/api/auth/sign-out", { method: "POST", credentials: "same-origin", cache: "no-store" });
  } finally {
    go(SIGNED_OUT_HREF);
  }
}

/** René's sign-in in its « expired » view, with the way back to `here` (a path of this site). */
export function expiredHref(here: string): string {
  return `${SIGN_IN_PATH}?state=expired&rd=${encodeURIComponent(here)}`;
}

/**
 * A 401 from the API: the session ended (expired, idle too long, signed out elsewhere). Sends the browser to the
 * expired view with the way back, unless it is on the sign-in already. Returns whether it did.
 */
export function leaveOnUnauthorized(
  status: number,
  where: Pick<Location, "pathname" | "search">,
  go: (href: string) => void,
): boolean {
  if (status !== 401 || where.pathname === SIGN_IN_PATH) return false;
  go(expiredHref(where.pathname + where.search));
  return true;
}

/** Who `GET /api/auth/session` says is signed in, as the « access denied » view shows them; nobody: null. */
export function sessionAccount(raw: unknown): { name: string | null; id: string } | null {
  if (!isObject(raw) || raw.signed_in !== true || typeof raw.username !== "string" || raw.username === "") return null;
  return { name: typeof raw.name === "string" && raw.name !== "" ? raw.name : null, id: raw.username };
}
