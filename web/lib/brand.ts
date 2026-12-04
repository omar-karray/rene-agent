/**
 * The product's display name and its two lines (ADR-048), in one place: the dictionaries (lib/i18n), the header, page
 * titles and the developer console build their strings from it. Technical identifiers (service names, hostnames,
 * the `po-copilot` storage key and Plane `external_source`) are not branding and stay as they are.
 */
type Line = { readonly fr: string; readonly en: string };

const NAME = "René";

/** Typed as plain strings (not `as const`), so a dictionary built from it keeps `string` values in both locales. */
export const BRAND: { readonly name: string; readonly tagline: Line; readonly short: Line } = {
  name: NAME,
  /** Full line: home, page descriptions. */
  tagline: {
    fr: `${NAME}, le copilote des Product Owners de Cadenza`,
    en: `${NAME}, the Product Owners' copilot at Cadenza`,
  },
  /** Short line: the header subtitle under the name. */
  short: {
    fr: "Le copilote des PO",
    en: "The POs' copilot",
  },
};

/** A page <title>: "Insights · René". */
export function pageTitle(screen: string): string {
  return `${screen} · ${BRAND.name}`;
}
