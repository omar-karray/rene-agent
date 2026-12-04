import type { Metadata } from "next";
import localFont from "next/font/local";
import { localeBootScript } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";
import "./globals.css";

export const metadata: Metadata = {
  title: "PO Copilot",
  description: "L'assistant IA du Product Owner : comprendre, arbitrer, formaliser.",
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
  // The server renders the default locale (French); the boot script switches <html lang> to the stored one before
  // first paint, hence suppressHydrationWarning on <html> only (lib/i18n/locale.ts).
  return (
    <html lang="fr" className={cn("h-full antialiased", plexSans.variable, plexMono.variable)} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: localeBootScript() }} />
      </head>
      <body className="flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}
