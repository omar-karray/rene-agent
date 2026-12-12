/**
 * A stand-in for the gate while the sign-in is UI only (the auth kit): it waits like a network call, accepts a try
 * when the host's `accepts` says so (none by default: every try is refused), refuses the others as wrong
 * credentials, and after `limit` refusals answers « too many tries » to every try, even a right one, as a gate's
 * regulation would. No credential is checked against anything or kept; nothing leaves the page. A reload starts
 * over. The host swaps it for its real sign-in.
 */
import type { Credentials, SignInResult } from "./states";

export function mockSignIn({
  delay = 900,
  limit = 3,
  accepts = () => false,
}: { delay?: number; limit?: number; accepts?: (credentials: Credentials) => boolean } = {}) {
  let refused = 0;
  return async (credentials: Credentials): Promise<SignInResult> => {
    await new Promise((done) => setTimeout(done, delay));
    if (refused >= limit) return { ok: false, reason: "locked" };
    if (accepts(credentials)) return { ok: true };
    refused += 1;
    return { ok: false, reason: refused >= limit ? "locked" : "invalid" };
  };
}
