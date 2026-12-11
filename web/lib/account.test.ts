// The account menu's person (lib/account.ts): the gate's answer read defensively, the role, the avatar's letters.
import assert from "node:assert/strict";
import { test } from "node:test";
import { actionTitle, initials, parseAccount, READ_ONLY_TITLE, roleOf, SIGNED_OUT_HREF, signOutHref } from "./account.ts";

test("without a gate the person is the local session, with no gate sign-out link", () => {
  const local = { username: "local", name: null, email: null, groups: [], gated: false, logout_url: null, can_act: true };
  assert.deepEqual(parseAccount(local), {
    username: "local",
    name: null,
    email: null,
    groups: [],
    gated: false,
    logoutUrl: null,
    canAct: true,
  });
  assert.equal(parseAccount(undefined).username, "local");
});

test("a gated person keeps their sign-out link, only when it is a web address", () => {
  const body = {
    username: "reviewer-1",
    name: "Reviewer One",
    email: "reviewer-1@example.invalid",
    groups: ["reviewers"],
    gated: true,
    logout_url: "https://auth.example.invalid/logout?rd=https%3A%2F%2Fapp.example.invalid%2F",
  };
  assert.equal(parseAccount(body).logoutUrl, body.logout_url);
  assert.equal(parseAccount({ ...body, logout_url: "javascript:alert(1)" }).logoutUrl, null);
  assert.equal(parseAccount({ ...body, gated: false }).logoutUrl, null);
});

test("the console's actions follow the API's can_act; without it a gated person only reads", () => {
  const reviewer = { username: "rev", groups: ["reviewers"], gated: true };
  assert.equal(parseAccount({ ...reviewer, can_act: false }).canAct, false);
  assert.equal(parseAccount({ ...reviewer, groups: ["admins"], can_act: true }).canAct, true);
  assert.equal(parseAccount(reviewer).canAct, false);
  assert.equal(parseAccount({ username: "local", gated: false }).canAct, true);
  assert.equal(parseAccount(undefined).canAct, true);
});

test("a greyed action says why on hover; an allowed one keeps its own title", () => {
  assert.equal(actionTitle(false, "Run the analysis"), READ_ONLY_TITLE);
  assert.equal(actionTitle(false), "Admins only: this account is read-only");
  assert.equal(actionTitle(true, "Run the analysis"), "Run the analysis");
  assert.equal(actionTitle(true), undefined);
});

test("the widest group names the role; any other is a plain member", () => {
  assert.equal(roleOf(["reviewers", "admins"]), "admin");
  assert.equal(roleOf(["reviewers"]), "reviewer");
  assert.equal(roleOf(["guests"]), "member");
  assert.equal(roleOf([]), "member");
});

test("the avatar shows the name's first two words, else the username's", () => {
  assert.equal(initials({ name: "Reviewer One", username: "reviewer-1" }), "RO");
  assert.equal(initials({ name: "élodie", username: "e" }), "ÉL");
  assert.equal(initials({ name: null, username: "reviewer-1" }), "R1");
  assert.equal(initials({ name: null, username: "admin" }), "AD");
});

test("« Se déconnecter »: the gate's sign-out for a gated person, the sign-in's signed-out view locally, nowhere before the answer", () => {
  assert.equal(signOutHref(undefined), null);
  assert.equal(signOutHref(parseAccount({ gated: false })), SIGNED_OUT_HREF);
  assert.equal(SIGNED_OUT_HREF, "/connexion?state=signed-out");
  const gated = parseAccount({ gated: true, username: "lou", logout_url: "https://auth.example/logout?rd=https://rene.example/" });
  assert.equal(signOutHref(gated), "https://auth.example/logout?rd=https://rene.example/");
  assert.equal(signOutHref(parseAccount({ gated: true, username: "lou" })), null, "gated without a portal: no sign-out");
});
