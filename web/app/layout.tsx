import type { Metadata } from "next";
import localFont from "next/font/local";
import { BRAND } from "@/lib/brand";
import { ThemeSync } from "@/components/theme";
import { localeBootScript } from "@/lib/i18n/locale";
import { DARK_CLASS, themeBootScript } from "@/lib/theme";
import { cn } from "@/lib/utils";
import "./globals.css";

export const metadata: Metadata = {
  title: BRAND.name,
  description: `${BRAND.tagline.fr} : comprendre, arbitrer, formaliser.`,
};

// IBM Plex, vendored (latin subset, app/fonts/OFL.txt): served from our own origin, never fetched at build time.
// Sans for the interface, Mono for ids and numbers (with tabular figures, see `Num`).
const plexSans = localFont({
  src: [
    { path: "./fonts/ibm-plex-sans-latin-400-normal.woff2", weight: "400", style: "normal" },
    { path: "./fonts/ibm-plex-sans-latin-500-normal.woff2", weight: "500", style: "normal" },
    { path: "./fonts/ibm-plex-sans-latin-600-normal.woff2", weight: "600", style: "normal" },
  ],
  variable: "--font-plex-sans",
  display: "swap",
});
const plexMono = localFont({
  src: [
    { path: "./fonts/ibm-plex-mono-latin-400-normal.woff2", weight: "400", style: "normal" },
    { path: "./fonts/ibm-plex-mono-latin-500-normal.woff2", weight: "500", style: "normal" },
  ],
  variable: "--font-plex-mono",
  display: "swap",
});

export default function RootLayout({ children }: LayoutProps<"/">) {
  // The server renders the default locale (French) in the default theme (dark); two boot scripts switch <html lang>
  // and the `.dark` class to the stored choices before first paint, hence suppressHydrationWarning on <html> only
  // (lib/i18n/locale.ts, lib/theme.ts).
  return (
    <html lang="fr" className={cn("h-full antialiased", DARK_CLASS, plexSans.variable, plexMono.variable)} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootScript() }} />
        <script dangerouslySetInnerHTML={{ __html: localeBootScript() }} />
      </head>
      <body className="flex min-h-full flex-col font-sans">
        <ThemeSync />
        {children}
      </body>
    </html>
  );
}
