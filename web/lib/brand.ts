/**
 * The product's display name and its lines (ADR-048), in one place: the dictionaries (lib/i18n), the header, page
 * titles and the developer console build their strings from it. Technical identifiers (service names, hostnames,
 * the `po-copilot` storage key and Plane `external_source`) are not branding and stay as they are.
 */
type Line = { readonly fr: string; readonly en: string };

const NAME = "René";
/** What René is, without its name: the line under the name where the name is already shown (the sign-in, the hero). */
const ROLE: Line = {
  fr: "le copilote des Product Owners de Cadenza",
  en: "the Product Owners' copilot at Cadenza",
};

/** Typed as plain strings (not `as const`), so a dictionary built from it keeps `string` values in both locales. */
export const BRAND: {
  readonly name: string;
  readonly role: Line;
  readonly line: Line;
  readonly tagline: Line;
  readonly short: Line;
} = {
  name: NAME,
  role: ROLE,
  /** What he is, after his name: the hero's violet line (the sign-in, the empty conversation). Same words as `role`. */
  line: ROLE,
  /** Full line: home, page descriptions. */
  tagline: {
    fr: `${NAME}, ${ROLE.fr}`,
    en: `${NAME}, ${ROLE.en}`,
  },
  /** Short line: the header subtitle under the name. */
  short: {
    fr: "Le copilote des PO",
    en: "The POs' copilot",
  },
};

/** A page <title>: "Analyse · René". */
/** René's public documentation (the docs site, ADR-036): English at the root, French under `/fr/`. */
export const DOCS_URL = "https://rene-docs.ok-demo.workers.dev";

/** The docs in the reader's language: the French twin under `/fr/`, English at the root. */
export function docsHref(locale: "fr" | "en"): string {
  return locale === "fr" ? `${DOCS_URL}/fr/` : `${DOCS_URL}/`;
}

export function pageTitle(screen: string): string {
  return `${screen} · ${BRAND.name}`;
}
