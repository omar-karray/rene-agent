"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useT } from "@/components/locale";
import { cn } from "@/lib/utils";
import { SCREENS } from "../_lib/screens";

/** Product nav. Screens not built yet stay clickable (they open an "À venir" page) and carry a "bientôt" tag. */
export function ProductNav() {
  const pathname = usePathname();
  const t = useT();
  return (
    <nav className="flex gap-1 overflow-x-auto" aria-label={t.shell.nav}>
      {SCREENS.map((s) => {
        const active = pathname.startsWith(s.href);
        return (
          <Link
            key={s.href}
            href={s.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm font-medium whitespace-nowrap transition-colors",
              active ? "bg-foreground text-background" : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            {t.screens[s.id].label}
            {!s.ready && (
              <span className={cn("text-[0.65rem] font-normal", active ? "text-background/70" : "text-muted-foreground/70")}>
                {t.shell.soon}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

/** Discreet link to the developer console (English, outside the product shell). */
export function ConsoleLink() {
  const t = useT();
  return (
    <Link href="/console" className="hover:text-foreground hover:underline">
      {t.shell.console}
    </Link>
  );
}
