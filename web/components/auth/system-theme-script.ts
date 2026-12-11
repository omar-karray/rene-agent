import { DARK_CLASS, DARK_QUERY, THEME_STORAGE_KEY } from "@/lib/theme";

/*
 * The sign-in's boot script (a server module: the layout inlines it), the twin of `FollowSystemTheme`
 * (system-theme.tsx): before the sign-in paints, no stored theme choice means the system's theme.
 */

/** Inline script for the sign-in's layout, run before its body paints: no stored choice → the system's theme. */
export function systemThemeScript(): string {
  const key = JSON.stringify(THEME_STORAGE_KEY);
  const query = JSON.stringify(DARK_QUERY);
  const dark = JSON.stringify(DARK_CLASS);
  return `(function(){try{if(localStorage.getItem(${key})===null)document.documentElement.classList.toggle(${dark},matchMedia(${query}).matches)}catch(e){}})()`;
}
