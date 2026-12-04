"use client";

import { useEffect, useSyncExternalStore } from "react";
import { ChevronDown } from "lucide-react";
import { HEADER_CONTROL } from "@/components/header-control";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  DEFAULT_LOCALE,
  DICTIONARIES,
  LOCALES,
  PENDING_ATTRIBUTE,
  parseLocale,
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

/** Language menu: a compact « FR ⌄ » trigger, then « Français » and « English », each named in itself, a check on the current one. */
export function LocaleMenu({ className }: { className?: string }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const current = t.shell.languageCurrent(t.shell.languages[locale]);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={current} title={current} className={cn(HEADER_CONTROL, "pr-1.5", className)}>
        <span className="uppercase">{locale}</span>
        <ChevronDown className="size-3.5 opacity-70" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-40">
        <DropdownMenuLabel>{t.shell.language}</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={locale} onValueChange={(value) => setLocale(parseLocale(value))}>
          {LOCALES.map((l) => (
            <DropdownMenuRadioItem key={l} value={l} lang={l}>
              {t.shell.languages[l]}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
