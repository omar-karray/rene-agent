/**
 * The product screens (ARCHITECTURE §7) and their fixed URLs, from one list. The main nav follows the PO's chain, as
 * the pipeline runs it (TU.7): the Tableau de bord first (what needs the PO today), then the feedback, what René
 * understood of it (Analyse: the themes), the requests born from it (Demandes), the order they are built in
 * (Priorisation), the stories drafted from them. Each page answers one question.
 * Settings and system status are not part of the chain: they sit in the header (the gear, the model chip).
 * Names, titles and subtitles come from the dictionaries (lib/i18n, key `screens`).
 * Old addresses (/insights, /themes, /demandes?tab=) redirect for good to the new ones (next.config.ts), query kept.
 */
import type { Dictionary } from "@/lib/i18n/fr";

export type ScreenId = keyof Dictionary["screens"];
export type Screen = { id: ScreenId; href: string };

/** The main nav, in the chain's order. */
export const NAV = [
  { id: "accueil", href: "/" },
  { id: "flux", href: "/flux" },
  { id: "analyse", href: "/analyse" },
  { id: "demandes", href: "/demandes" },
  { id: "priorisation", href: "/priorisation" },
  { id: "stories", href: "/stories" },
] as const satisfies readonly Screen[];

/** The header's two system pages. */
export const SYSTEM = {
  reglages: { id: "reglages", href: "/reglages" },
  etat: { id: "etat", href: "/etat" },
} as const satisfies Record<string, Screen>;

/** Whether `href` is the page shown: the Tableau de bord only on « / », the others on their path and below it. */
export function isCurrent(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
