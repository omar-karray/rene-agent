// The colour theme (lib/theme.ts): dark until the PO picks otherwise, and the boot script agrees with parseTheme.
// `node --test` strips the types; the boot script runs against a fake <html>, storage and media query.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DARK_CLASS, DEFAULT_THEME, parseTheme, readStoredTheme, resolveTheme, themeBootScript } from "./theme.ts";

test("no choice, or one it cannot read, means dark", () => {
  assert.equal(DEFAULT_THEME, "dark");
  assert.equal(parseTheme(null), "dark");
  assert.equal(parseTheme("sepia"), "dark");
  assert.equal(readStoredTheme(undefined), "dark");
  const broken = { getItem: () => { throw new Error("disabled"); }, setItem: () => {} };
  assert.equal(readStoredTheme(broken), "dark");
});

test("a choice is kept, and « Système » follows the computer", () => {
  assert.equal(parseTheme("light"), "light");
  assert.equal(resolveTheme("system", true), "dark");
  assert.equal(resolveTheme("system", false), "light");
  assert.equal(resolveTheme("light", true), "light");
});

/** Runs the boot script on a page whose server shell is dark, as the root layout renders it. */
function boot(stored: string | null, systemDark: boolean): boolean {
  const classes = new Set([DARK_CLASS]);
  const classList = { toggle: (name: string, on: boolean) => void (on ? classes.add(name) : classes.delete(name)) };
  const page = {
    localStorage: { getItem: () => stored },
    matchMedia: () => ({ matches: systemDark }),
    document: { documentElement: { classList } },
  };
  new Function("localStorage", "matchMedia", "document", themeBootScript())(
    page.localStorage,
    page.matchMedia,
    page.document,
  );
  return classes.has(DARK_CLASS);
}

test("the boot script resolves the same theme as the store, before first paint", () => {
  for (const stored of [null, "dark", "light", "system", "sepia"]) {
    for (const systemDark of [true, false]) {
      const expected = resolveTheme(parseTheme(stored), systemDark) === "dark";
      assert.equal(boot(stored, systemDark), expected, `stored=${stored} systemDark=${systemDark}`);
    }
  }
});
