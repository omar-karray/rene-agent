// The account menu's person (lib/account.ts): the gate's answer read defensively, the role, the avatar's letters.
import assert from "node:assert/strict";
import { test } from "node:test";
import { initials, parseAccount, roleOf } from "./account.ts";

test("without a gate the person is the local session, with no sign-out", () => {
  assert.deepEqual(parseAccount({ username: "local", name: null, email: null, groups: [], gated: false, logout_url: null }), {
    username: "local",
    name: null,
    email: null,
    groups: [],
    gated: false,
    logoutUrl: null,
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
