import type { Metadata } from "next";
import Link from "next/link";
import { ConsoleNav } from "./_components/nav";
import { Providers } from "@/components/providers";
import { BRAND, pageTitle } from "@/lib/brand";

export const metadata: Metadata = {
  title: pageTitle("Console"),
  description: "Developer console: architecture, dataset review, tasks, journal and plan.",
};

/** Developer console (owner's tool, in English; product screens stay in French, AGENTS.md rule 10). */
export default function ConsoleLayout({ children }: LayoutProps<"/console">) {
  return (
    <div lang="en" className="flex min-h-full flex-1 flex-col bg-canvas">
      <header className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-3 px-6 py-3 md:flex-row md:items-center md:justify-between">
          <div className="flex items-baseline gap-3">
            <Link href="/console" className="text-base font-semibold tracking-tight">
              {BRAND.name} · Console
            </Link>
            <span className="text-xs text-muted-foreground">local only · 127.0.0.1</span>
          </div>
          <ConsoleNav />
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-6">
        <Providers>{children}</Providers>
      </main>
    </div>
  );
}
