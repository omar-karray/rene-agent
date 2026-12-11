/**
 * A stand-in for the gate while the sign-in is UI only (the auth kit): it waits like a network call, refuses every try
 * as wrong credentials, and after `limit` refusals answers « too many tries », as a gate's regulation would. No
 * credential is checked or kept; nothing leaves the page. The host swaps it for its real sign-in.
 */
import type { SignInResult } from "./states";

export function mockSignIn({ delay = 900, limit = 3 }: { delay?: number; limit?: number } = {}) {
  let tries = 0;
  return async (): Promise<SignInResult> => {
    await new Promise((done) => setTimeout(done, delay));
    tries += 1;
    return { ok: false, reason: tries >= limit ? "locked" : "invalid" };
  };
}
