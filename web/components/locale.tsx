"use client";

import { useEffect, useSyncExternalStore } from "react";
import {
  DEFAULT_LOCALE,
  DICTIONARIES,
  LOCALES,
  PENDING_ATTRIBUTE,
  readStoredLocale,
  writeStoredLocale,
  type Locale,
} from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/*
 * The product locale as a tiny external store over localStorage (see lib/i18n/locale.ts for why not a cookie).
 * The server snapshot is the default locale, so hydration always matches the prerendered French HTML; React then
 * re-renders with the stored locale. No provider needed: every component reads the same store.
 */

const listeners = new Set<() => void>();
let pageOnlyLocale: Locale | null = null; // when storage is unavailable, the choice lasts for the page

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  window.addEventListener("storage", onChange); // another tab switched
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

const getSnapshot = (): Locale => pageOnlyLocale ?? readStoredLocale(window.localStorage);
const getServerSnapshot = (): Locale => DEFAULT_LOCALE;

export function setLocale(locale: Locale) {
  pageOnlyLocale = writeStoredLocale(window.localStorage, locale) ? null : locale;
  listeners.forEach((notify) => notify());
}

export function useLocale(): Locale {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}

/** The active dictionary. */
export function useT() {
  return DICTIONARIES[useLocale()];
}

/** Keeps <html lang> on the active locale and lifts the boot script's "pending" mark once the right text is shown. */
export function LocaleSync() {
  const locale = useLocale();
  useEffect(() => {
    // The hydration pass renders the server snapshot; wait for the stored locale before touching <html>.
    if (locale !== getSnapshot()) return;
    document.documentElement.lang = locale;
    document.documentElement.removeAttribute(PENDING_ATTRIBUTE);
  }, [locale]);
  return null;
}

/** FR | EN switch. */
export function LocaleSwitch() {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  return (
    <div role="group" aria-label={t.shell.language} className="flex rounded-md border bg-background p-0.5 text-xs">
      {LOCALES.map((l) => (
        <button
          key={l}
          type="button"
          lang={l}
          aria-pressed={l === locale}
          onClick={() => setLocale(l)}
          className={cn(
            "rounded px-2 py-0.5 font-medium uppercase transition-colors",
            l === locale ? "bg-foreground text-background" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {l}
        </button>
      ))}
    </div>
  );
}
