// René's sign-in as the browser speaks to it (lib/auth.ts): the try's answers, the sign-out, a 401 from any call.
import assert from "node:assert/strict";
import { test } from "node:test";
import { expiredHref, leaveOnUnauthorized, sessionAccount, signIn, SIGNED_OUT_HREF, signOut, type Post } from "./auth.ts";

type Sent = { url: string; init: RequestInit };

/** A network that answers `status` with `body` and remembers what was sent. */
function network(status: number, body?: unknown): { post: Post; sent: Sent[] } {
  const sent: Sent[] = [];
  const post: Post = async (url, init) => {
    sent.push({ url, init });
    return { status, json: async () => (body === undefined ? Promise.reject(new SyntaxError("no body")) : body) };
  };
  return { post, sent };
}

const TRY = { username: "admin", password: "an-invented-password", returnTo: "/stories?story=3" };

test("a try posts the credentials and the way back as it came, in JSON, to the API's sign-in", async () => {
  const { post, sent } = network(200, { redirect: "/stories?story=3" });
  await signIn(TRY, post);
  assert.equal(sent.length, 1);
  assert.equal(sent[0].url, "/api/auth/sign-in");
  assert.equal(sent[0].init.method, "POST");
  assert.equal(sent[0].init.credentials, "same-origin");
  assert.deepEqual(JSON.parse(String(sent[0].init.body)), { ...TRY, remember: false });
});

test("let in: the API's redirect is where the page goes (it kept the way back only if it was ours)", async () => {
  assert.deepEqual(await signIn(TRY, network(200, { redirect: "/stories?story=3" }).post), {
    result: { ok: true },
    redirect: "/stories?story=3",
  });
  assert.equal((await signIn(TRY, network(200, {}).post)).redirect, "/", "no redirect in the answer: home");
  assert.deepEqual(await signIn(TRY, network(409, { code: "gate_off" }).post), { result: { ok: true }, redirect: "/" });
});

test("refused: wrong credentials, too many tries (account locked or address throttled), anything else", async () => {
  const reason = async (status: number, body?: unknown) => (await signIn(TRY, network(status, body).post)).result;
  assert.deepEqual(await reason(401, { code: "invalid" }), { ok: false, reason: "invalid" });
  assert.deepEqual(await reason(429, { code: "locked", retry_after: 900 }), { ok: false, reason: "locked" });
  assert.deepEqual(await reason(429, { code: "throttled", retry_after: 60 }), { ok: false, reason: "locked" });
  assert.deepEqual(await reason(403, { code: "origin" }), { ok: false, reason: "invalid" });
  assert.deepEqual(await reason(502), { ok: false, reason: "invalid" }, "an unreadable answer leaves the form usable");
});

test("« Se déconnecter » posts the sign-out, then opens the signed-out view, even when the call fails", async () => {
  const { post, sent } = network(200, { signed_out: true });
  const went: string[] = [];
  await signOut(post, (href) => went.push(href));
  assert.equal(sent[0].url, "/api/auth/sign-out");
  assert.equal(sent[0].init.method, "POST");
  assert.deepEqual(went, [SIGNED_OUT_HREF]);
  assert.equal(SIGNED_OUT_HREF, "/connexion?state=signed-out");

  const down: Post = async () => Promise.reject(new TypeError("network down"));
  const after: string[] = [];
  await assert.rejects(signOut(down, (href) => after.push(href)));
  assert.deepEqual(after, [SIGNED_OUT_HREF]);
});

test("a 401 from any call opens the expired view with the way back; other statuses and the sign-in stay put", () => {
  const went: string[] = [];
  const go = (href: string) => went.push(href);
  assert.equal(leaveOnUnauthorized(401, { pathname: "/stories", search: "?story=3" }, go), true);
  assert.deepEqual(went, ["/connexion?state=expired&rd=%2Fstories%3Fstory%3D3"]);
  assert.equal(leaveOnUnauthorized(403, { pathname: "/console", search: "" }, go), false);
  assert.equal(leaveOnUnauthorized(500, { pathname: "/", search: "" }, go), false);
  assert.equal(leaveOnUnauthorized(401, { pathname: "/connexion", search: "?state=expired" }, go), false);
  assert.equal(went.length, 1);
  assert.equal(expiredHref("/"), "/connexion?state=expired&rd=%2F");
});

test("the « access denied » view shows who the session says is signed in, nobody otherwise", () => {
  const body = { gate: true, signed_in: true, username: "reviewer", name: "Reviewer (local)", group: "reviewers" };
  assert.deepEqual(sessionAccount(body), { name: "Reviewer (local)", id: "reviewer" });
  assert.deepEqual(sessionAccount({ ...body, name: null }), { name: null, id: "reviewer" });
  assert.equal(sessionAccount({ gate: true, signed_in: false, username: null }), null);
  assert.equal(sessionAccount(undefined), null);
});
