/**
 * The product screens (ARCHITECTURE §7), in nav order. One list feeds the nav, the home page and the "À venir" pages;
 * labels and summaries come from the dictionaries (lib/i18n, key `screens`). A screen's URL is fixed now: the task that
 * builds it replaces its page.tsx and flips `ready`.
 */
import type { Dictionary } from "@/lib/i18n/fr";

export type ScreenId = keyof Dictionary["screens"];
export type Screen = { id: ScreenId; href: string; ready: boolean };

export const SCREENS: readonly Screen[] = [
  { id: "insights", href: "/insights", ready: false },
  { id: "priorisation", href: "/priorisation", ready: false },
  { id: "stories", href: "/stories", ready: false },
  { id: "reglages", href: "/reglages", ready: false },
  { id: "etat", href: "/etat", ready: true },
];
