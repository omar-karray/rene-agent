import type { Metadata } from "next";
import { localeBootScript } from "@/lib/i18n/locale";
import "./globals.css";

export const metadata: Metadata = {
  title: "PO Copilot",
  description: "L'assistant IA du Product Owner : comprendre, arbitrer, formaliser.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  // The server renders the default locale (French); the boot script switches <html lang> to the stored one before
  // first paint, hence suppressHydrationWarning on <html> only (lib/i18n/locale.ts).
  return (
    <html lang="fr" className="h-full antialiased" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: localeBootScript() }} />
      </head>
      <body className="flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}
