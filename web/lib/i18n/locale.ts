/**
 * Product locale: which one is active, where the choice is kept, and per-locale formatting. Pure functions only.
 *
 * The choice lives in localStorage, not in a cookie: with `cacheComponents`, reading `cookies()` outside <Suspense>
 * fails the static-shell validation, and `<html lang>` cannot sit inside a Suspense boundary. The server therefore
 * always renders French; a tiny inline script (`localeBootScript`) fixes `<html lang>` before first paint and hides
 * the product shell until React has rendered the stored locale, so an English reader never sees French flash by.
 */
import { en } from "./en";
import { fr, type Dictionary } from "./fr";

export const LOCALES = ["fr", "en"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "fr";
export const STORAGE_KEY = "po-copilot.locale";
/** Set on <html> by the boot script while the stored locale differs from the server-rendered one. */
export const PENDING_ATTRIBUTE = "data-locale-pending";

export const DICTIONARIES: Record<Locale, Dictionary> = { fr, en };

export function parseLocale(value: unknown): Locale {
  return LOCALES.includes(value as Locale) ? (value as Locale) : DEFAULT_LOCALE;
}

type KeyValueStore = Pick<Storage, "getItem" | "setItem">;

/** The stored choice, or French. Never throws: storage can be disabled (private mode, strict settings). */
export function readStoredLocale(storage: KeyValueStore | undefined): Locale {
  try {
    return parseLocale(storage?.getItem(STORAGE_KEY));
  } catch {
    return DEFAULT_LOCALE;
  }
}

/** Returns false when the choice could not be kept (it then lasts for the page only). */
export function writeStoredLocale(storage: KeyValueStore | undefined, locale: Locale): boolean {
  try {
    storage?.setItem(STORAGE_KEY, locale);
    return storage !== undefined;
  } catch {
    return false;
  }
}

/**
 * Inline <head> script. Runs before the body is parsed: sets <html lang> to the stored locale and, when it is not the
 * server-rendered default, marks <html> pending (CSS hides the product shell). LocaleSync clears the mark once React
 * shows the right language; a timeout clears it anyway, so a JS failure never leaves the page blank.
 */
export function localeBootScript(): string {
  const key = JSON.stringify(STORAGE_KEY);
  const locales = JSON.stringify(LOCALES);
  const fallback = JSON.stringify(DEFAULT_LOCALE);
  const attribute = JSON.stringify(PENDING_ATTRIBUTE);
  return `(function(){try{var d=document.documentElement,l=localStorage.getItem(${key});if(${locales}.indexOf(l)<0||l===${fallback})return;d.lang=l;d.setAttribute(${attribute},"");setTimeout(function(){d.removeAttribute(${attribute})},1500)}catch(e){}})()`;
}

// ── Formatting ──────────────────────────────────────────────────────────────────────────────────────────────────────

/** en-GB rather than en-US: 24-hour clock and day-month order, like the French UI. */
const INTL_LOCALE: Record<Locale, string> = { fr: "fr-FR", en: "en-GB" };

/** 42 → "42 ms"; 1234 → "1,2 s" (fr) or "1.2 s" (en); null → "—". */
export function formatLatency(ms: number | null, locale: Locale): string {
  if (ms === null) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  const seconds = new Intl.NumberFormat(INTL_LOCALE[locale], { maximumFractionDigits: 1 }).format(ms / 1000);
  return `${seconds} s`;
}

/** ISO 8601 → "3 déc. 2026, 14:03:22" (fr) or "3 Dec 2026, 14:03:22" (en), browser time zone; null when unreadable. */
export function formatDateTime(iso: string | null, locale: Locale, timeZone?: string): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString(INTL_LOCALE[locale], { dateStyle: "medium", timeStyle: "medium", timeZone });
}

/** ISO 8601 → "14:03", browser time zone; null when unreadable. A chat message's time (its date in the title). */
export function formatTime(iso: string | null, locale: Locale): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleTimeString(INTL_LOCALE[locale], { hour: "2-digit", minute: "2-digit" });
}

/**
 * How long ago, from `now`: « à l'instant » under a minute, then minutes, hours, « hier », days up to a week, then
 * the date. Computed here from two instants, never by a model.
 */
export function formatAgo(iso: string, now: Date, locale: Locale): string {
  const at = new Date(iso);
  const seconds = Math.round((now.getTime() - at.getTime()) / 1000);
  const rtf = new Intl.RelativeTimeFormat(INTL_LOCALE[locale], { numeric: "auto" });
  if (seconds < 60) return rtf.format(0, "second");
  if (seconds < 3600) return rtf.format(-Math.floor(seconds / 60), "minute");
  const days = calendarDaysBetween(at, now);
  if (days === 0) return rtf.format(-Math.floor(seconds / 3600), "hour");
  if (days < 7) return rtf.format(-days, "day");
  return formatDate(iso, locale) ?? "";
}

/** Whole calendar days from `from` to `to` in the browser's time zone (yesterday 23:59 → today 00:01 is 1). */
export function calendarDaysBetween(from: Date, to: Date): number {
  const day = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate());
  return Math.round((day(to) - day(from)) / 86_400_000);
}

/** ISO 8601 → "9 déc. 2026, 14:03" (fr) or "9 Dec 2026, 14:03" (en), browser time zone; null when unreadable. */
export function formatDateMinute(iso: string | null, locale: Locale): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString(INTL_LOCALE[locale], { dateStyle: "medium", timeStyle: "short" });
}

/** ISO 8601 → "9 déc." (fr) or "9 Dec" (en): a row's date once it is older than yesterday; browser time zone. */
export function formatDayMonth(iso: string, locale: Locale): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString(INTL_LOCALE[locale], { day: "numeric", month: "short" });
}

/** ISO 8601 → "12 nov. 2026" (fr) or "12 Nov 2026" (en), browser time zone; null when unreadable. */
export function formatDate(iso: string | null, locale: Locale): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString(INTL_LOCALE[locale], { dateStyle: "medium" });
}

/** 12.345 → "12,3" (fr) or "12.3" (en), at most `digits` decimals; whole numbers stay whole. */
export function formatNumber(value: number, locale: Locale, digits = 1): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], { maximumFractionDigits: digits }).format(value);
}

/** A score with a fixed number of decimals (« 1,80 », not « 1,8 »), so a column of scores lines up. */
export function formatFixed(value: number, locale: Locale, digits = 2): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(
    value,
  );
}

/** A token count, short: 842 → "842"; 1834 → "1,8 k" (fr) or "1.8k" (en); 2 400 000 → "2,4 M" or "2.4M". */
export function formatTokens(count: number, locale: Locale): string {
  const [value, unit] = count >= 1e6 ? [count / 1e6, "M"] : count >= 1e3 ? [count / 1e3, "k"] : [count, ""];
  const digits = formatNumber(value, locale, unit ? 1 : 0);
  if (!unit) return digits;
  return locale === "fr" ? `${digits} ${unit}` : `${digits}${unit}`; // French puts a thin space before a unit
}

/** A share, whole: 0.194 → "19 %" (fr) or "19%" (en). */
export function formatPercent(share: number, locale: Locale): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], { style: "percent", maximumFractionDigits: 0 }).format(share);
}

/** Whole euros, as the API computed them: 28800 → "28 800 €" (fr) or "€28,800" (en). */
export function formatEuros(value: number, locale: Locale): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);
}

/** A run's duration: 0.4 → "400 ms"; 12.3 → "12,3 s" (fr) or "12.3 s" (en); 135 → "2 min 15 s". */
export function formatDuration(seconds: number, locale: Locale): string {
  if (seconds < 60) return formatLatency(seconds * 1000, locale);
  const whole = Math.round(seconds);
  return `${Math.floor(whole / 60)} min ${String(whole % 60).padStart(2, "0")} s`;
}
