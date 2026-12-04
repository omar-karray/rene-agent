"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Check, Menu } from "lucide-react";
import { HEADER_CONTROL } from "@/components/header-control";
import { useT } from "@/components/locale";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { SCREENS } from "../_lib/screens";

/*
 * The screens, from one list (_lib/screens.ts). From 1024 px a row of links in the top bar; narrower, the same links
 * in a menu. Screens not built yet stay clickable (they open an "À venir" page) and carry a "bientôt" tag.
 */

function useActive() {
  const pathname = usePathname();
  return (href: string) => pathname.startsWith(href);
}

/**
 * The row of links. The active one is in full ink with a 2 px rule sitting on the bar's bottom hairline (no filled
 * pill: it reads the same in both themes); the others are grey and take a light tint under the pointer.
 */
export function ProductNav({ className }: { className?: string }) {
  const isActive = useActive();
  const t = useT();
  return (
    <nav className={cn("h-full items-stretch", className)} aria-label={t.shell.nav}>
      {SCREENS.map((s) => {
        const active = isActive(s.href);
        return (
          <Link
            key={s.href}
            href={s.href}
            aria-current={active ? "page" : undefined}
            className="group relative flex items-center px-0.5 text-sm font-medium whitespace-nowrap outline-none"
          >
            <span
              className={cn(
                "flex items-center gap-1.5 rounded-md px-2.5 py-1.5 transition-colors",
                "group-hover:bg-muted group-hover:text-foreground group-focus-visible:ring-2 group-focus-visible:ring-ring",
                active ? "text-foreground" : "text-muted-foreground",
              )}
            >
              {t.screens[s.id].label}
              {!s.ready && <span className="text-[0.65rem] font-normal text-muted-foreground">{t.shell.soon}</span>}
            </span>
            <span
              aria-hidden
              className={cn(
                "absolute inset-x-3 -bottom-px h-0.5 rounded-full bg-foreground transition-opacity",
                active ? "opacity-100" : "opacity-0",
              )}
            />
          </Link>
        );
      })}
    </nav>
  );
}

/** Below 1024 px: the same screens in a menu behind one button, the current one checked. */
export function ScreensMenu({ className }: { className?: string }) {
  const isActive = useActive();
  const t = useT();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger aria-label={t.shell.menu} title={t.shell.menu} className={cn(HEADER_CONTROL, "w-8 px-0", className)}>
        <Menu className="size-4" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent className="min-w-52">
        <DropdownMenuLabel>{t.shell.nav}</DropdownMenuLabel>
        {SCREENS.map((s) => {
          const active = isActive(s.href);
          return (
            <DropdownMenuItem key={s.href} asChild>
              <Link href={s.href} aria-current={active ? "page" : undefined} className={cn(active && "font-medium")}>
                {t.screens[s.id].label}
                {!s.ready && <span className="text-[0.65rem] text-muted-foreground">{t.shell.soon}</span>}
                {active && <Check className="ml-auto" aria-hidden />}
              </Link>
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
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
