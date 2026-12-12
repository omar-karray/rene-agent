/**
 * The signed-in person (`GET /api/me`, api/app/activity/me.py) and how the account menu shows them.
 *
 * Pure functions only (no React, no fetch, no path aliases), checked by `account.test.ts`. René's sign-in
 * (ADR-122) names the person; without it (`AUTH_GATE=off`, the stack's loopback entry) the person is `local`.
 * Words come from the dictionaries in ./i18n; the sign-in's calls live in ./auth.
 */

export type Role = "admin" | "reviewer" | "member";

export type Account = {
  username: string;
  name: string | null;
  email: string | null;
  groups: string[];
  /** Signed in through René's sign-in; false for the local session. */
  gated: boolean;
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
  return {
    username: str(body.username) ?? "local",
    name: str(body.name),
    email: str(body.email),
    groups: Array.isArray(body.groups) ? body.groups.flatMap((g) => str(g) ?? []) : [],
    gated,
    // the API's own rule; an answer without it: the local session acts, a gated person reads
    canAct: typeof body.can_act === "boolean" ? body.can_act : !gated,
  };
}

/**
 * What « Se déconnecter » does: a signed-in person, `end` (`POST /api/auth/sign-out`, then the sign-in's signed-out
 * view, ./auth); the local session, `show` (the signed-out view only: there is no session to end); an account not
 * known yet, nothing.
 */
export function signOutKind(account: Pick<Account, "gated"> | undefined): "end" | "show" | null {
  if (!account) return null;
  return account.gated ? "end" : "show";
}

/** The users file's groups as one role, the widest first; any other group is a plain member. */
export function roleOf(groups: readonly string[]): Role {
  if (groups.includes("admins")) return "admin";
  if (groups.includes("reviewers")) return "reviewer";
  return "member";
}

/**
 * Whether the person is an admin, as the API's `roles.is_admin` says: in the `admins` group, or the local session of
 * an ungated stack (`AUTH_GATE=off`: no sign-in, every right). The developer's tools in the product (the activity
 * window) show for an admin alone; a reviewer, a member or an anonymous request behind the gate never sees them.
 */
export function isAdmin(account: Pick<Account, "groups" | "gated" | "canAct">): boolean {
  return roleOf(account.groups) === "admin" || (!account.gated && account.canAct);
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
