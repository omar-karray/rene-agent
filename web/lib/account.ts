/**
 * The signed-in person (`GET /api/me`, api/app/activity/me.py) and how the account menu shows them.
 *
 * Pure functions only (no React, no fetch, no path aliases), checked by `account.test.ts`. In production the gate
 * (Authelia) names the person; locally there is no gate: the person is `local`, whose sign-out is the sign-in's
 * « signed out » view (UI only). Words come from the dictionaries in ./i18n.
 */

export type Role = "admin" | "reviewer" | "member";

export type Account = {
  username: string;
  name: string | null;
  email: string | null;
  groups: string[];
  /** Signed in through the gate; false locally. */
  gated: boolean;
  /** Authelia's sign-out, back to René after; null without a gate or a configured portal. */
  logoutUrl: string | null;
  /** May launch and change things from the console (an admin, or the local session); the API enforces it (ADR-107). */
  canAct: boolean;
};

/** The console's word on an action a read-only account cannot take (English: the console is, ADR-025). */
export const READ_ONLY_TITLE = "Admins only: this account is read-only";

type Json = Record<string, unknown>;
const isObject = (value: unknown): value is Json => typeof value === "object" && value !== null && !Array.isArray(value);
const str = (value: unknown): string | null => (typeof value === "string" && value.trim() !== "" ? value.trim() : null);

/** Any `/api/me` body, defensively: anything unreadable is the local session. */
export function parseAccount(raw: unknown): Account {
  const body = isObject(raw) ? raw : {};
  const gated = body.gated === true;
  const logoutUrl = str(body.logout_url);
  return {
    username: str(body.username) ?? "local",
    name: str(body.name),
    email: str(body.email),
    groups: Array.isArray(body.groups) ? body.groups.flatMap((g) => str(g) ?? []) : [],
    gated,
    // only a web address is a sign-out link (never `javascript:`)
    logoutUrl: gated && logoutUrl && /^https?:\/\//i.test(logoutUrl) ? logoutUrl : null,
    // the API's own rule; an answer without it: the local session acts, a gated person reads
    canAct: typeof body.can_act === "boolean" ? body.can_act : !gated,
  };
}

/** René's sign-in in its « signed out » view (app/(auth)/connexion): where a sign-out lands while the sign-in is UI only. */
export const SIGNED_OUT_HREF = "/connexion?state=signed-out";

/**
 * Where « Se déconnecter » leads: a person the gate named, the gate's sign-out (none without a configured portal);
 * the local session, René's sign-in in its signed-out view (UI only: it ends nothing, there is no session to end);
 * an account not known yet, nowhere.
 */
export function signOutHref(account: Pick<Account, "gated" | "logoutUrl"> | undefined): string | null {
  if (!account) return null;
  return account.gated ? account.logoutUrl : SIGNED_OUT_HREF;
}

/** The users file's groups as one role, the widest first; any other group is a plain member. */
export function roleOf(groups: readonly string[]): Role {
  if (groups.includes("admins")) return "admin";
  if (groups.includes("reviewers")) return "reviewer";
  return "member";
}

/** A console action's hover text: its own title when the account may act, else why it is greyed. */
export function actionTitle(canAct: boolean, title?: string): string | undefined {
  return canAct ? title : READ_ONLY_TITLE;
}

/** Up to two letters for the avatar: the name's first two words, else the username's. */
export function initials(account: Pick<Account, "name" | "username">): string {
  const words = (account.name ?? account.username).split(/[\s._@-]+/u).filter(Boolean);
  const letters = words.length > 1 ? [words[0], words[1]].map((w) => [...w][0]) : [...(words[0] ?? "")].slice(0, 2);
  return letters.join("").toLocaleUpperCase();
}
