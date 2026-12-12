// The account menu's person (lib/account.ts): the gate's answer read defensively, the role, the avatar's letters.
import assert from "node:assert/strict";
import { test } from "node:test";
import { actionTitle, initials, isAdmin, parseAccount, READ_ONLY_TITLE, roleOf, signOutKind } from "./account.ts";

test("without the sign-in the person is the local session", () => {
  const local = { username: "local", name: null, email: null, groups: [], gated: false, can_act: true };
  assert.deepEqual(parseAccount(local), { username: "local", name: null, email: null, groups: [], gated: false, canAct: true });
  assert.equal(parseAccount(undefined).username, "local");
});

test("a signed-in person is read as the API names them; a field the API no longer sends is not kept", () => {
  const body = {
    username: "reviewer-1",
    name: "Reviewer One",
    email: "reviewer-1@example.invalid",
    groups: ["reviewers"],
    gated: true,
    can_act: false,
    logout_url: "https://auth.example.invalid/logout",
  };
  assert.deepEqual(parseAccount(body), {
    username: "reviewer-1",
    name: "Reviewer One",
    email: "reviewer-1@example.invalid",
    groups: ["reviewers"],
    gated: true,
    canAct: false,
  });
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

test("« Se déconnecter »: ends a signed-in person's session, only shows the view locally, nothing before the answer", () => {
  assert.equal(signOutKind(undefined), null);
  assert.equal(signOutKind(parseAccount({ gated: false })), "show");
  assert.equal(signOutKind(parseAccount({ gated: true, username: "lou" })), "end");
});

test("an admin is in the admins group, or the local session of an ungated stack; nobody else", () => {
  const person = (groups: string[], gated = true, can_act = false) =>
    parseAccount({ username: "x", groups, gated, can_act });
  assert.equal(isAdmin(person(["admins"], true, true)), true);
  assert.equal(isAdmin(person(["reviewers", "admins"], true, true)), true);
  assert.equal(isAdmin(person(["reviewers"])), false);
  assert.equal(isAdmin(person([])), false); // a member
  assert.equal(isAdmin(parseAccount({ username: "local", groups: [], gated: false, can_act: true })), true); // AUTH_GATE=off
  assert.equal(isAdmin(parseAccount({ username: "local", groups: [], gated: false, can_act: false })), false); // anonymous behind the gate
  assert.equal(isAdmin(parseAccount({ username: "ops", groups: ["admins"], gated: false, can_act: true })), true);
});
