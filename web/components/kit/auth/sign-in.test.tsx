/**
 * The auth kit's sign-in, rendered on the server with a placeholder brand: each view (ready, error, locked, loading,
 * expired, signed out, denied), the form's accessibility (labels tied to inputs, autocomplete, the live line, the
 * password's toggle, Enter submits through a real submit button), the outcome's line kept at its height in every
 * view, and the kit naming no product.
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { LanguageSwitch } from "./language-switch";
import { PLACEHOLDER_BRAND, SAMPLE_ACCOUNT, SAMPLE_FIELDS } from "./preview";
import { SignInScreen } from "./sign-in";
import type { SignInView } from "./states";
import { SIGN_IN_WORDS_EN as W } from "./words";

const never = async () => ({ ok: false as const, reason: "invalid" as const });

function render(view: SignInView = "ready", extra: Partial<Parameters<typeof SignInScreen>[0]> = {}) {
  const tried = view === "error" || view === "locked" || view === "loading";
  return renderToStaticMarkup(
    <SignInScreen
      brand={PLACEHOLDER_BRAND}
      words={W}
      view={view}
      account={view === "denied" ? SAMPLE_ACCOUNT : null}
      initial={tried ? SAMPLE_FIELDS : undefined}
      onSubmit={never}
      signOutHref="/sign-out"
      {...extra}
    />,
  );
}

/** The opening tag of the element carrying `marker`. */
function tag(html: string, marker: string): string {
  const at = html.indexOf(marker);
  assert.ok(at >= 0, `no ${marker}`);
  return html.slice(html.lastIndexOf("<", at), html.indexOf(">", at) + 1);
}
const input = (html: string, name: string) => tag(html, `name="${name}"`);
const attr = (opening: string, name: string) => opening.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1] ?? null;
const line = (html: string) => {
  const open = tag(html, "aria-live=");
  const start = html.indexOf(open) + open.length;
  return { open, text: html.slice(start, html.indexOf("</p>", start)) };
};

test("ready: the brand, two labelled fields with their autocomplete, a quiet « forgot », one submit, an empty live line", () => {
  const html = render();
  assert.match(html, /<h1[^>]*>Product name<\/h1>/);
  assert.match(html, /One line on what the product does, for whom/);
  assert.match(html, /data-notice[^>]*>A small notice/);
  assert.match(tag(html, "<form"), new RegExp(`aria-label="${W.form}"`));
  for (const [name, auto, label] of [
    ["username", "username", W.username],
    ["password", "current-password", W.password],
  ]) {
    const opening = input(html, name);
    const id = attr(opening, "id");
    assert.ok(id, `${name} has an id`);
    assert.match(html, new RegExp(`<label for="${id}"[^>]*>${label}</label>`), `${name}'s label is tied to it`);
    assert.equal(attr(opening, "autoComplete") ?? attr(opening, "autocomplete"), auto);
    assert.match(opening, /required=""/);
    assert.doesNotMatch(opening, /\saria-invalid="/);
  }
  assert.equal(attr(input(html, "password"), "type"), "password");
  assert.match(html, new RegExp(`data-forgot[^>]*>${W.forgot.replace("?", "\\?")}<`));
  const submits = html.match(/type="submit"/g) ?? [];
  assert.equal(submits.length, 1, "one submit: Enter in either field submits the form");
  assert.match(tag(html, "data-submit"), /type="submit"/);
  assert.match(html, new RegExp(`data-submit[^>]*>${W.submit}<`));
  assert.equal(line(html).text, "");
  assert.doesNotMatch(html, /data-arrival|data-denied/);
});

test("« forgot » without a link: a button that never submits and says its line in the live line, no flow", () => {
  const html = render();
  const forgot = tag(html, "data-forgot");
  assert.match(forgot, /^<button/);
  assert.equal(attr(forgot, "type"), "button");
  assert.equal(attr(forgot, "aria-controls"), attr(tag(html, "aria-live="), "id"));
  assert.ok(W.forgotLine.length > 0);
  assert.doesNotMatch(line(html).text, new RegExp(W.forgotLine), "the line waits for the click");
  const linked = tag(render("ready", { forgotHref: "/reset" }), "data-forgot");
  assert.match(linked, /^<a href="\/reset"/);
});

test("the password's toggle: an eye icon, a button named by what it does that never submits, tied to its input", () => {
  const html = render();
  const toggle = tag(html, "data-password-toggle");
  assert.equal(attr(toggle, "type"), "button");
  assert.equal(attr(toggle, "aria-controls"), attr(input(html, "password"), "id"));
  assert.equal(attr(toggle, "aria-label"), W.showLabel);
  assert.equal(attr(toggle, "aria-pressed"), "false");
  assert.equal(attr(toggle, "title"), W.showLabel);
  const inner = html.slice(html.indexOf(toggle) + toggle.length, html.indexOf("</button>", html.indexOf(toggle)));
  assert.match(inner, /^<svg[^>]*lucide-eye[^>]*aria-hidden="true"/, "the icon only, hidden from screen readers");
  assert.doesNotMatch(inner.replace(/<[^>]*>/g, ""), /\S/, "no visible word");
});

test("error: a calm line in the error ink, both fields marked and described by it, what was typed kept", () => {
  const html = render("error");
  const { open, text } = line(html);
  assert.equal(text, W.invalid);
  assert.match(open, /text-bad/);
  const lineId = attr(open, "id");
  for (const name of ["username", "password"]) {
    assert.equal(attr(input(html, name), "aria-invalid"), "true");
    assert.equal(attr(input(html, name), "aria-describedby"), lineId);
  }
  assert.equal(attr(input(html, "username"), "value"), SAMPLE_FIELDS.username);
  assert.equal(attr(input(html, "password"), "value"), SAMPLE_FIELDS.password);
});

test("locked: the wait in the warning ink; the fields are not wrong", () => {
  const html = render("locked");
  const { open, text } = line(html);
  assert.equal(text, W.locked);
  assert.match(open, /text-warn/);
  assert.doesNotMatch(input(html, "username"), /\saria-invalid="/);
});

test("loading: the button says it waits (busy, not disabled, so it keeps the focus), the fields read only", () => {
  const html = render("loading");
  const submit = tag(html, "data-submit");
  assert.match(html, new RegExp(`data-submit[^>]*>${W.submitting}<`));
  assert.equal(attr(submit, "aria-busy"), "true");
  assert.equal(attr(submit, "aria-disabled"), "true");
  assert.doesNotMatch(submit, /\sdisabled=""/);
  for (const name of ["username", "password"]) assert.match(input(html, name), /readOnly=""|readonly=""/);
});

test("the outcome's line keeps its height in every view with a form: nothing moves when it fills", () => {
  const classes = (["ready", "error", "locked", "loading", "expired", "signed-out"] as const).map((v) =>
    (attr(line(render(v)).open, "class") ?? "").replace(/\s*text-(bad|warn)/, ""),
  );
  assert.ok(classes.every((c) => c === classes[0] && /min-h-12/.test(c)), classes.join(" | "));
});

test("expired: a notice above the form, with where the person was going in mono when it is known", () => {
  const html = render("expired", { returnTo: "/reports?week=3" });
  assert.match(html, /data-arrival="expired"/);
  assert.match(html, new RegExp(W.expired.title.replace(".", "\\.")));
  assert.match(html, /Sign in again to go back to <code[^>]*>\/reports\?week=3<\/code>\./);
  assert.ok(html.indexOf("data-arrival") < html.indexOf('name="username"'), "the notice sits above the fields");
  const plain = render("expired");
  assert.match(plain, new RegExp(W.expired.line));
  assert.doesNotMatch(plain, /<code/);
});

test("signed out: its notice, then the form to sign in again", () => {
  const html = render("signed-out");
  assert.match(html, /data-arrival="signed-out"/);
  assert.match(html, new RegExp(W.signedOut.title.replace(".", "\\.")));
  assert.match(html, /name="username"/);
});

test("denied: no form; who is signed in, why, and the sign-out", () => {
  const html = render("denied");
  assert.doesNotMatch(html, /<form|name="password"/);
  assert.match(html, new RegExp(`<h2[^>]*>${W.denied.title}</h2>`));
  assert.match(html, /data-account[^>]*>.*Sam Rivera.*sam\.rivera@example\.com/);
  assert.match(html, new RegExp(W.denied.line.slice(0, 30)));
  assert.equal(attr(tag(html, "data-sign-out"), "href"), "/sign-out");
  assert.match(html, new RegExp(`data-sign-out[^>]*>${W.denied.signOut}<`));
});

test("the line under the name: the muted ink by default, the host's class when it gives one", () => {
  assert.match(tag(render(), "<p class=\"text-base"), /text-muted-foreground/);
  const html = render("ready", { brand: { ...PLACEHOLDER_BRAND, taglineClassName: "text-accent-ink" } });
  const opening = tag(html, "<p class=\"text-base");
  assert.match(opening, /text-accent-ink/);
  assert.doesNotMatch(opening, /text-muted-foreground/, "the host's ink replaces the muted one");
});

test("the brand's slots: a mark beside the name (before it, same row), no foot line without a notice, the aside top right", () => {
  const html = render("ready", {
    brand: { name: "Acme", tagline: "Line", mark: <span data-mark>logo</span> },
    aside: <span data-aside>aside</span>,
  });
  assert.ok(html.indexOf("data-mark") < html.indexOf("<h1"));
  assert.doesNotMatch(html, /data-notice/);
  assert.ok(html.indexOf("data-aside") < html.indexOf("<main"), "the aside is in the top bar");
});

test("the language switch: each language named in itself, the current one pressed", () => {
  const html = renderToStaticMarkup(
    <LanguageSwitch
      options={[
        { code: "en", short: "EN", name: "English" },
        { code: "fr", short: "FR", name: "Français" },
      ]}
      current="fr"
      onChange={() => {}}
      label="Language"
    />,
  );
  assert.match(html, /role="group" aria-label="Language"/);
  assert.match(html, /lang="fr" aria-label="Français" aria-pressed="true"/);
  assert.match(html, /lang="en" aria-label="English" aria-pressed="false"/);
});

test("the auth kit names no product and imports nothing of one (it moves to the template as it is)", () => {
  const dir = import.meta.dirname;
  for (const file of readdirSync(dir).filter((f) => /\.tsx?$/.test(f) && !f.endsWith(".test.tsx"))) {
    const text = readFileSync(join(dir, file), "utf8");
    assert.doesNotMatch(text, /René|Rene|Cadenza|copilot/i, `${file} names a product`);
    assert.doesNotMatch(text, /@\/lib\/(brand|i18n)|@\/components\/(auth|locale)|app\//, `${file} imports a product module`);
  }
});
