"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const TABS = [
  { href: "/console", label: "Architecture" },
  { href: "/console/graphs", label: "Graphs & runs" },
  { href: "/console/review", label: "Dataset review" },
  { href: "/console/tasks", label: "Tasks" },
  { href: "/console/journal", label: "Journal" },
  { href: "/console/docs", label: "Plan & docs" },
  { href: "/console/playground", label: "Playground" },
  { href: "/console/assistant", label: "Assistant" },
] as const;

export function ConsoleNav() {
  const pathname = usePathname();
  return (
    <nav className="flex gap-1 overflow-x-auto" aria-label="Console sections">
      {TABS.map((tab) => {
        const active = tab.href === "/console" ? pathname === tab.href : pathname.startsWith(tab.href);
        return (
          <Link
            key={tab.href}
            href={tab.href}
            className={cn(
              "rounded-md px-3 py-1.5 text-sm font-medium whitespace-nowrap transition-colors",
              active ? "bg-foreground text-background" : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
