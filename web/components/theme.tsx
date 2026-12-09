"use client";

import { useEffect, useSyncExternalStore } from "react";
import {
  DARK_CLASS,
  DARK_QUERY,
  DEFAULT_THEME,
  readStoredTheme,
  resolveTheme,
  writeStoredTheme,
  type ResolvedTheme,
  type ThemeChoice,
} from "@/lib/theme";

/*
 * The colour theme as a tiny external store, like the locale (components/locale.tsx): localStorage holds the choice,
 * `prefers-color-scheme` answers « Système ». The server snapshot is the default (dark), which is what the static HTML
 * says; the boot script in the root layout has already set `.dark` on <html> to the real choice, so nothing flashes.
 */

const listeners = new Set<() => void>();
let pageOnlyTheme: ThemeChoice | null = null; // when storage is unavailable, the choice lasts for the page

function subscribe(onChange: () => void) {
  listeners.add(onChange);
  const media = window.matchMedia(DARK_QUERY);
  window.addEventListener("storage", onChange); // another tab switched
  media.addEventListener("change", onChange); // the OS switched (matters under « Système »)
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
    media.removeEventListener("change", onChange);
  };
}

const getChoice = (): ThemeChoice => pageOnlyTheme ?? readStoredTheme(window.localStorage);
const getResolved = (): ResolvedTheme => resolveTheme(getChoice(), window.matchMedia(DARK_QUERY).matches);

/** The PO's choice: light, dark or system. */
export function useThemeChoice(): ThemeChoice {
  return useSyncExternalStore(subscribe, getChoice, () => DEFAULT_THEME);
}

/** What is shown right now (« Système » resolved), for code that cannot read CSS (a Mermaid diagram's theme). */
export function useResolvedTheme(): ResolvedTheme {
  return useSyncExternalStore(subscribe, getResolved, () => resolveTheme(DEFAULT_THEME, false));
}

export function setThemeChoice(theme: ThemeChoice) {
  pageOnlyTheme = writeStoredTheme(window.localStorage, theme) ? null : theme;
  applyTheme(getResolved());
  listeners.forEach((notify) => notify());
}

/** Puts `.dark` on <html> or takes it off, without animating every `transition-colors` on the page. */
function applyTheme(resolved: ResolvedTheme) {
  const root = document.documentElement;
  const dark = resolved === "dark";
  if (root.classList.contains(DARK_CLASS) === dark) return;
  const freeze = document.createElement("style");
  freeze.textContent = "*,*::before,*::after{transition:none!important}";
  document.head.appendChild(freeze);
  root.classList.toggle(DARK_CLASS, dark);
  void window.getComputedStyle(document.body).color; // flush styles with transitions off
  window.setTimeout(() => freeze.remove(), 0);
}

/** Keeps <html class> on the resolved theme: an OS switch under « Système », a choice made in another tab. */
export function ThemeSync() {
  const resolved = useResolvedTheme();
  useEffect(() => {
    // The hydration pass renders the server snapshot (the default); wait for the real one before touching <html>.
    if (resolved !== getResolved()) return;
    applyTheme(resolved);
  }, [resolved]);
  return null;
}
