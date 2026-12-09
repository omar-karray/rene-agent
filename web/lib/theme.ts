/**
 * Colour theme: the PO's choice (light, dark, or whatever the system says), where it is kept, and the boot script
 * that applies it before first paint. Pure functions only; the store and the menu live in components/theme.tsx.
 *
 * Same storage model as the locale (lib/i18n/locale.ts): localStorage, not a cookie, so the server renders one static
 * shell in the default theme (dark) and a tiny inline <head> script corrects `.dark` on <html> before the body is
 * painted. No dependency: next-themes would do the same in more code than this file.
 */

export const THEMES = ["light", "dark", "system"] as const;
export type ThemeChoice = (typeof THEMES)[number];
export type ResolvedTheme = "light" | "dark";
/** Dark until the PO picks otherwise: René opens in dark, whatever the computer says (the owner's call). */
export const DEFAULT_THEME: ThemeChoice = "dark";
/** Versioned like the other UI preferences (`po-copilot.flux-layout.v1`): a future shape gets a new key. */
export const THEME_STORAGE_KEY = "po-copilot.theme.v1";
/** The class Tailwind's `dark:` variant and the `.dark` tokens in globals.css key on. */
export const DARK_CLASS = "dark";
export const DARK_QUERY = "(prefers-color-scheme: dark)";

export function parseTheme(value: unknown): ThemeChoice {
  return THEMES.includes(value as ThemeChoice) ? (value as ThemeChoice) : DEFAULT_THEME;
}

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

/** The stored choice, or the default (dark). Never throws: storage can be disabled (private mode, strict settings). */
export function readStoredTheme(storage: KeyValueStore | undefined): ThemeChoice {
  try {
    return parseTheme(storage?.getItem(THEME_STORAGE_KEY));
  } catch {
    return DEFAULT_THEME;
  }
}

/** Returns false when the choice could not be kept (it then lasts for the page only). */
export function writeStoredTheme(storage: KeyValueStore | undefined, theme: ThemeChoice): boolean {
  try {
    storage?.setItem(THEME_STORAGE_KEY, theme);
    return storage !== undefined;
  } catch {
    return false;
  }
}

/** « Système » follows the OS; the other two are what they say. */
export function resolveTheme(choice: ThemeChoice, systemDark: boolean): ResolvedTheme {
  if (choice === "system") return systemDark ? "dark" : "light";
  return choice;
}

/**
 * Inline <head> script, run before the body is parsed: reads the stored choice, resolves « Système » against
 * `prefers-color-scheme`, and sets or clears `.dark` on <html> (globals.css sets `color-scheme` from that class, so
 * native controls and scrollbars follow). No choice, or one it cannot read, means the default (dark), like
 * parseTheme. Any failure leaves the server's dark shell: never a blank page.
 */
export function themeBootScript(): string {
  const key = JSON.stringify(THEME_STORAGE_KEY);
  const query = JSON.stringify(DARK_QUERY);
  const dark = JSON.stringify(DARK_CLASS);
  return `(function(){try{var t=localStorage.getItem(${key});var d=t!=="light"&&(t!=="system"||matchMedia(${query}).matches);document.documentElement.classList.toggle(${dark},d)}catch(e){}})()`;
}
