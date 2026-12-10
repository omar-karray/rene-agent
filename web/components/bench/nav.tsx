"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { BENCH } from "./dictionary";

const W = BENCH.common;
const TABS = [
  { href: "/console/bench", label: W.nav.sessions },
  { href: "/console/bench/sets", label: W.nav.sets },
  { href: "/console/bench/results", label: W.nav.results },
] as const;

/** The tab a path is under: Sets and Results by their prefix, everything else (the list, a session) Sessions. */
export function activeTab(pathname: string | null): string {
  const found = TABS.find((t) => t.href !== "/console/bench" && pathname?.startsWith(t.href));
  return found?.href ?? "/console/bench";
}

/** The bench's three pages, as tabs under its title; `active` null: none marked (while the path is read). */
export function BenchNavFrame({ active }: { active: string | null }) {
  return (
    <nav className="flex items-center gap-4 border-b">
      <span className="pb-2 text-sm font-semibold">{W.bench}</span>
      {TABS.map((t) => (
        <Link
          key={t.href}
          href={t.href}
          className={cn(
            "-mb-px border-b-2 pb-2 text-sm",
            t.href === active ? "border-foreground font-medium" : "border-transparent text-muted-foreground hover:text-foreground",
          )}
        >
          {t.label}
        </Link>
      ))}
    </nav>
  );
}

export function BenchNav() {
  return <BenchNavFrame active={activeTab(usePathname())} />;
}
