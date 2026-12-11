"use client";

import { useEffect } from "react";
import { DARK_CLASS, DARK_QUERY, readStoredTheme, resolveTheme, THEME_STORAGE_KEY } from "@/lib/theme";

/*
 * The sign-in's theme is the system's until the person has chosen one (the brief: « the theme as the system's »): a
 * visitor who is not signed in has picked nothing, so the computer's setting is the best guess. A stored choice (the
 * product's theme menu) still wins. The product's own default (dark, lib/theme.ts) is untouched: leaving the sign-in
 * puts the product's resolution back.
 */

/** Keeps the system's theme while the sign-in is open and no choice is stored; gives the product's back on leaving. */
export function FollowSystemTheme() {
  useEffect(() => {
    const root = document.documentElement;
    const media = window.matchMedia(DARK_QUERY);
    const stored = () => {
      try {
        return window.localStorage.getItem(THEME_STORAGE_KEY) !== null;
      } catch {
        return true; // storage unreadable: leave the product's theme as it is
      }
    };
    const follow = () => {
      if (!stored()) root.classList.toggle(DARK_CLASS, media.matches);
    };
    follow();
    media.addEventListener("change", follow);
    return () => {
      media.removeEventListener("change", follow);
      root.classList.toggle(DARK_CLASS, resolveTheme(readStoredTheme(window.localStorage), media.matches) === "dark");
    };
  }, []);
  return null;
}
