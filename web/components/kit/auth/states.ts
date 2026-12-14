/**
 * The sign-in's states, as pure functions (the auth kit, project-neutral; checked by `states.test.ts`).
 *
 * A screen opens in a view: ready, or one a gate sent the person to (`?state=` in the address: a session expired,
 * signed out, access denied; the form's own states, error, locked and loading, can be opened the same way so each is
 * seen and shot). The form then moves on its own: a try is loading, its result is ready again, an error or locked.
 * Where the person was going (`?rd=`, the name the gates use for it) is kept only as a path of this site.
 */

export const SIGN_IN_VIEWS = ["ready", "loading", "error", "locked", "expired", "signed-out", "denied"] as const;
export type SignInView = (typeof SIGN_IN_VIEWS)[number];

/** How the person arrived, shown as a notice above the form until they leave. */
export type Arrival = "expired" | "signed-out" | null;
/** The last try's outcome, shown in the line above the button. */
export type Outcome = "error" | "locked" | null;

export type FormState = { arrival: Arrival; outcome: Outcome; loading: boolean };

/** What the host's sign-in answers: in, or refused (wrong credentials, or too many tries). */
export type SignInResult = { ok: true } | { ok: false; reason: "invalid" | "locked" };

export type Credentials = { username: string; password: string; returnTo: string | null };

/** `?state=` as a view; anything else (absent, unknown) is the plain form. */
export function parseView(value: unknown): SignInView {
  return SIGN_IN_VIEWS.includes(value as SignInView) ? (value as SignInView) : "ready";
}

/** The form a view opens on. `denied` has no form: the screen shows the account instead. */
export function formStateOf(view: SignInView): FormState {
  return {
    arrival: view === "expired" || view === "signed-out" ? view : null,
    outcome: view === "error" || view === "locked" ? view : null,
    loading: view === "loading",
  };
}

/** A try was sent: the outcome line clears, the button waits. */
export function submitted(state: FormState): FormState {
  return { ...state, outcome: null, loading: true };
}

/** A try came back: refused, its line; accepted, the button keeps waiting while the host leaves the page. */
export function answered(state: FormState, result: SignInResult): FormState {
  if (result.ok) return { ...state, loading: true };
  return { ...state, outcome: result.reason === "locked" ? "locked" : "error", loading: false };
}

/** What the line above the button says: the last try's outcome first, else, once « forgot » was asked, the way back. */
export function lineOf(outcome: Outcome, forgotAsked: boolean): Outcome | "forgot" {
  return outcome ?? (forgotAsked ? "forgot" : null);
}

/**
 * Where to go after signing in, when it is a path of this site: `/stories?story=3` yes; another site, a protocol-
 * relative `//host`, a backslash trick or anything that is not a path, no (an open redirect otherwise).
 */
export function safeReturnPath(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 512) return null;
  if (!value.startsWith("/") || value.startsWith("//") || value.includes("\\")) return null;
  if (/[\u0000-\u001f\u007f]/.test(value)) return null;
  return value;
}
