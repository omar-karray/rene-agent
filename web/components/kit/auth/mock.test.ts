/** The auth kit's mock gate: refused tries, the lock after the limit, and an accepted try when the host allows it. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { mockSignIn } from "./mock";

const as = (password: string) => ({ username: "sam.rivera", password, returnTo: null });

test("by default every try is refused, and the third refusal locks", async () => {
  const submit = mockSignIn({ delay: 0 });
  assert.deepEqual(await submit(as("a")), { ok: false, reason: "invalid" });
  assert.deepEqual(await submit(as("b")), { ok: false, reason: "invalid" });
  assert.deepEqual(await submit(as("c")), { ok: false, reason: "locked" });
});

test("the host's rule accepts a try; once locked, even a right one is refused", async () => {
  const accepts = (c: { password: string }) => c.password === "right";
  assert.deepEqual(await mockSignIn({ delay: 0, accepts })(as("right")), { ok: true });
  const submit = mockSignIn({ delay: 0, limit: 2, accepts });
  assert.deepEqual(await submit(as("wrong")), { ok: false, reason: "invalid" });
  assert.deepEqual(await submit(as("wrong")), { ok: false, reason: "locked" });
  assert.deepEqual(await submit(as("right")), { ok: false, reason: "locked" });
});
